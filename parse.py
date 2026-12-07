#!/usr/bin/env python3
"""Extrai as receitas do vault chlima123/010_RECEITAS para um JSON (data.js)."""
import json, os, re
from pathlib import Path

VAULT = Path(os.path.expanduser("~/Documents/chlima123/010_RECEITAS"))
OUT = Path(__file__).parent / "data.js"

CATS = {
    "Frango": ("Frango", "🍗"),
    "Carne": ("Carnes", "🥩"),
    "Porco": ("Porco", "🥓"),
    "Peixes_&_Mariscos": ("Peixes & Mariscos", "🐟"),
    "Massas_&_Noodles": ("Massas & Noodles", "🍜"),
    "Vegetais_&_Legumes": ("Vegetais & Legumes", "🥦"),
    "Ovos": ("Ovos", "🍳"),
    "Paes_&_Lanches": ("Pães & Lanches", "🥪"),
    "Cafe_da_Manha": ("Café da Manhã", "☕"),
    "Molhos_&_Sopas": ("Molhos & Sopas", "🥣"),
    "Sobremesas_&_Doces": ("Sobremesas & Doces", "🍰"),
}

EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\U0000FE0F\U00002B00-\U00002BFF]",
    flags=re.UNICODE,
)


def strip_emoji(s):
    return re.sub(r"\s{2,}", " ", EMOJI_RE.sub("", s)).strip(" -–—|·")


def split_frontmatter(text):
    if text.startswith("---"):
        m = re.match(r"^---\n(.*?)\n---\n?", text, re.S)
        if m:
            return m.group(1), text[m.end():]
    return "", text


def parse_fm(fm):
    data, key = {}, None
    for line in fm.splitlines():
        if not line.strip():
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m:
            key, val = m.group(1), m.group(2).strip()
            if val.startswith("[") and val.endswith("]"):
                data[key] = [v.strip().strip('"\'') for v in val[1:-1].split(",") if v.strip()]
            elif val:
                data[key] = val.strip('"\'')
            else:
                data[key] = []
        elif line.lstrip().startswith("- ") and key:
            if not isinstance(data.get(key), list):
                data[key] = []
            data[key].append(line.lstrip()[2:].strip().strip('"\''))
    return data


def first(seq, default=""):
    return seq[0] if seq and seq[0] is not None else default


NUM = re.compile(r"-?\d+(?:[.,]\d+)?")


def num(s):
    m = NUM.search(s.replace(".", "").replace(",", ".")) if re.search(r"\d\.\d{3}", s) else NUM.search(s.replace(",", "."))
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def sections(body):
    """Divide o corpo em seções (heading -> texto) preservando o texto bruto."""
    parts, cur, buf = [], "", []
    for line in body.splitlines():
        h = re.match(r"^(#{1,6})\s+(.*)$", line)
        if h:
            parts.append((cur, "\n".join(buf)))
            cur, buf = h.group(2).strip(), []
        else:
            buf.append(line)
    parts.append((cur, "\n".join(buf)))
    return parts


def declared_macros(body):
    """Ficha por porção dentro de seção de macros/nutrição: '~425 kcal · 30 g proteína · 64 g carb · 2,5 g gord por porção'."""
    def pick(text):
        for line in text.splitlines():
            if "kcal" not in line.lower() or line.lstrip().startswith("|"):
                continue
            m = re.search(
                r"(\d{2,4})\s*kcal\s*[·•|]\s*(?:~)?(\d{1,3}(?:[.,]\d)?)\s*g\s*(?:de\s*)?prot"
                r"(?:[^·•|\n]{0,25}?(\d{1,3}(?:[.,]\d)?)\s*g\s*(?:de\s*)?carb)?"
                r"(?:[^·•|\n]{0,25}?(\d{1,3}(?:[.,]\d)?)\s*g\s*(?:de\s*)?gord)?",
                line, re.I)
            if not m:
                continue
            ctx = line + " " + text[text.find(line):][:250]
            if not re.search(r"por[çc]|serving", ctx, re.I):
                continue
            k, p = int(m.group(1)), float(m.group(2).replace(",", "."))
            if not (40 <= k <= 1500 and 1 <= p <= 120):
                continue
            g = lambda x: float(x.replace(",", ".")) if x else None
            return (k, p, g(m.group(3)), g(m.group(4)))
        return None

    for heading, text in sections(body):
        if re.search(r"macro|nutric|informa[çc]", heading, re.I):
            got = pick(text)
            if got:
                return got
    # fallback: qualquer ficha por porção fora de tabela
    plain = "\n".join(ln for ln in body.splitlines() if not ln.lstrip().startswith("|"))
    return pick(plain)


def macros(body):
    """Extrai kcal/proteína/carbo/gordura: ficha declarada > tabela por porção > soma/servings."""
    declared = declared_macros(body)
    if declared:
        return tuple((round(v) if v is not None and v >= 10 else v) for v in declared)
    # tabela com linha rotulada "porção" (ex.: | Porção (½ receita) | ~300 | 12 g | 32 g | 13 g |)
    for block in re.findall(r"(?:^\|.*\|\s*$(?:\n|$))+", body, re.M):
        rows = [[c.strip().replace("**", "").replace("~", "") for c in ln.strip().strip("|").split("|")]
                for ln in block.strip().splitlines()]
        rows = [r for r in rows if r and not all(re.fullmatch(r":?-{2,}:?", c or "-") for c in r)]
        if len(rows) < 2:
            continue
        head = [c.lower() for c in rows[0]]
        k_idx = next((i for i, c in enumerate(head) if "calor" in c or "kcal" in c or "energ" in c), None)
        if k_idx is None:
            continue
        p_idx = next((i for i, c in enumerate(head) if "prot" in c), None)
        c_idx = next((i for i, c in enumerate(head) if "carb" in c), None)
        f_idx = next((i for i, c in enumerate(head) if "gord" in c or "fat" in c), None)
        label_idx = 0 if k_idx != 0 else None
        for row in rows[1:]:
            label = row[label_idx].lower() if label_idx is not None and label_idx < len(row) else ""
            if not re.search(r"por[çc]|serve|prato|unidade", label):
                continue
            vals = [num(row[i]) if i is not None and i < len(row) else None for i in (k_idx, p_idx, c_idx, f_idx)]
            if vals[0] and 30 <= vals[0] <= 1500 and (vals[1] is None or vals[1] <= 120):
                return tuple(round(v) if v is not None and v >= 10 else v for v in vals)
    # tabela explicitamente "por porção": usa a primeira linha de dados
    for block in re.findall(r"(?:^\|.*\|\s*$(?:\n|$))+", body, re.M):
        rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in block.strip().splitlines()]
        rows = [r for r in rows if r and not all(re.fullmatch(r":?-{2,}:?", c or "-") for c in r)]
        if len(rows) < 2:
            continue
        head = [c.lower() for c in rows[0]]
        if not re.search(r"por[çc]|serving", " ".join(head)):
            continue
        k_idx = next((i for i, c in enumerate(head) if "calor" in c or "kcal" in c or "energ" in c), None)
        p_idx = next((i for i, c in enumerate(head) if "prot" in c), None)
        c_idx = next((i for i, c in enumerate(head) if "carb" in c), None)
        f_idx = next((i for i, c in enumerate(head) if "gord" in c or "fat" in c), None)
        if k_idx is None:
            continue
        row = rows[-1]
        vals = [num(row[i]) if i is not None and i < len(row) else None for i in (k_idx, p_idx, c_idx, f_idx)]
        if vals[0] and 20 <= vals[0] <= 2000:
            return tuple(round(v) if v is not None and v >= 10 else v for v in vals)
    return (None, None, None, None)


def snippet(body, limit=180):
    for line in body.splitlines():
        s = line.strip()
        if not s or s.startswith(("#", ">", "|", "---", "![")):
            continue
        if re.match(r"^\*\*(Fonte|URL|Canonical|Coletado|Obs|Transcri|Stats|Série|Tags|Nota)", s):
            continue
        s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
        s = re.sub(r"[*_`]", "", s)
        s = re.sub(r"^[-*+]\s+", "", s)
        if len(s) > 40:
            return (s[:limit].rsplit(" ", 1)[0] + "…") if len(s) > limit else s
    return ""


def collect():
    idx_desc = {}
    idx_path = VAULT / "_INDEX.md"
    if idx_path.exists():
        for line in idx_path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^- \[\[([^\]|]+)(?:\|[^\]]*)?\]\]\s*(?:—|-)?\s*(.*)$", line.strip())
            if m and m.group(2).strip():
                idx_desc[m.group(1).strip()] = m.group(2).strip()

    out = []
    for path in sorted(VAULT.rglob("*.md")):
        if path.name.startswith("_INDEX"):
            continue
        rel = path.relative_to(VAULT)
        if len(rel.parts) != 2:
            continue
        folder = rel.parts[0]
        relkey = f"{folder}/{path.stem}"
        raw = path.read_text(encoding="utf-8", errors="replace")
        fm, body = split_frontmatter(raw)
        meta = parse_fm(fm)

        h1 = re.search(r"^#\s+(.+)$", body, re.M)
        title = first(meta.get("title") if isinstance(meta.get("title"), list) else [meta.get("title", "")])
        if not title:
            title = strip_emoji(h1.group(1)) if h1 else path.stem
        title = strip_emoji(str(title)).strip()
        # nomes de arquivo vindos de sites trazem sufixo tipo "Recipe • 5★ • 10 min"
        if "•" in title:
            title = re.split(r"\s*•\s*", title)[0]
        title = re.sub(r"\s+Recipe\s*$", "", title, flags=re.I).strip()

        dm = re.match(r"^(\d{4}-\d{2}-\d{2})", path.stem)
        date = dm.group(1) if dm else ""
        if not date:
            for k in ("date_collected", "date", "date_posted", "publicado_em", "data"):
                v = meta.get(k)
                if isinstance(v, str):
                    m2 = re.search(r"(\d{4})-(\d{2})-(\d{2})", v) or re.search(r"(\d{2})/(\d{2})/(\d{4})", v)
                    if m2:
                        g = m2.groups()
                        date = f"{g[0]}-{g[1]}-{g[2]}" if len(g[0]) == 4 else f"{g[2]}-{g[1]}-{g[0]}"
                        break
        date = date or "2026-01-01"

        author = str(first(meta.get("author") if isinstance(meta.get("author"), list) else [meta.get("author", "")]))
        if not author:
            am = re.search(r"\*\*(?:Fonte|Autor):\*\*\s*(.+)", body)
            if am:
                author = re.sub(r"[*\[\]]", "", am.group(1)).split(" — ")[0].strip()[:80]

        url = str(first(meta.get("url") if isinstance(meta.get("url"), list) else [meta.get("url", "")]))
        if not url.startswith("http"):
            um = re.search(r"\*\*(?:URL|Canonical|url):\*\*.*?(https?://[^\s\])]+)", body)
            if um:
                url = um.group(1)

        tags = [t.split("/", 1)[1].replace("-", " ") for t in (meta.get("tags") or [])
                if isinstance(t, str) and t.startswith("tema/")]

        kcal, prot, carb, fat = macros(body)
        serv = ""
        sm = re.search(r"(?:Serve|Rende|Rendimento:?)\s*([0-9]+(?:\s*a\s*[0-9]+)?)", body, re.I) or \
             re.search(r"\((\d+)\s*porç", body, re.I)
        if sm:
            serv = sm.group(1)
        label, emoji = CATS.get(folder, (folder.replace("_", " "), "🍽️"))

        clean_body = body.replace(h1.group(0), "", 1).lstrip("\n") if h1 else body

        out.append({
            "id": relkey,
            "t": title,
            "cat": label,
            "emoji": emoji,
            "folder": folder,
            "date": date,
            "author": author,
            "url": url,
            "tags": tags[:5],
            "kcal": kcal,
            "prot": prot,
            "carb": carb,
            "fat": fat,
            "serv": serv,
            "d": idx_desc.get(relkey) or snippet(clean_body),
            "b": clean_body.strip(),
        })
    return out


recipes = collect()
recipes.sort(key=lambda r: (r["date"], r["t"]), reverse=True)
OUT.write_text(
    "window.RECIPES=" + json.dumps(recipes, ensure_ascii=False, separators=(",", ":")) + ";\n"
    "window.BUILD=" + json.dumps({
        "total": len(recipes),
        "generated": __import__("datetime").date.today().isoformat(),
        "cats": [{"label": v[0], "emoji": v[1], "n": sum(1 for r in recipes if r["cat"] == v[0])} for v in CATS.values()],
    }, ensure_ascii=False) + ";\n",
    encoding="utf-8",
)
print("receitas:", len(recipes), "| KB:", round(OUT.stat().st_size / 1024))
print("sem kcal:", sum(1 for r in recipes if not r["kcal"]), "| sem proteína:", sum(1 for r in recipes if not r["prot"]))
print("sem descrição:", sum(1 for r in recipes if not r["d"]))
for r in recipes[:6]:
    print(f"  {r['emoji']} {r['t'][:55]:57} {r['kcal']} kcal · {r['prot']} g prot · {r['date']}")
