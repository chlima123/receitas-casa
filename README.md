# App de receitas da casa

App instalável (PWA) das receitas do vault `010_RECEITAS/`.

- No ar: **https://receitas-casa.vercel.app** (Vercel, público) — espelho em https://chlima123.github.io/receitas-casa/
- Repo: `chlima123/receitas-casa` (público). Fonte de verdade local: `~/vercel-deploys/receitas-casa/`.
- **Modo claro fixo**: não há tema escuro nem botão de tema (`data-theme="light"` + `color-scheme:light`).
- 207 receitas, busca por prato/ingrediente/corpo, filtro por 11 categorias, favoritas (localStorage), macros extraídos das notas, links entre receitas (wikilinks), modo offline via service worker.
- No detalhe da receita: **Compartilhar no WhatsApp** (`wa.me/?text=` com título + resumo + link `#r=<id>`) e
  **Imprimir**, que abre um documento próprio só com a receita (a janela de impressão abre nele: ~6 páginas,
  sem catálogo e sem botões de ação). É o caminho que funciona também no PWA do iPhone, onde `window.print()`
  no app instalado não faz nada.

## Atualização diária (cron)

O job **f3540cd28983** (`~/.hermes/scripts/receitas_casa_update.py`, todo dia às 7h) faz tudo sozinho:
regera `data.js`, copia para o clone, sobe o cache do `sw.js`, commita/pusha e publica na Vercel.
O projeto da Vercel **não tem integração com o GitHub** — push sozinho atualiza só o espelho do
Pages; o site só muda com `vercel --prod`.

## Regerar à mão depois de adicionar receitas no vault

```bash
cd ~/Documents/chlima123/015_HERMES/apps/receitas-casa
python3 parse.py                 # regrava data.js a partir de ~/Documents/chlima123/010_RECEITAS
cp data.js ~/vercel-deploys/receitas-casa/data.js
cd ~/vercel-deploys/receitas-casa
# subir o cache em sw.js (receitas-vN -> vN+1), então:
git add -A && git commit -m "atualiza receitas" && git push
vercel --prod                    # publica em receitas-casa.vercel.app
```

Ou simplesmente: `python3 ~/.hermes/scripts/receitas_casa_update.py`.

`parse.py` extrai título, categoria (pasta), data (nome do arquivo), fonte, tags, macros
(ficha "por porção" da seção Macros) e o corpo em markdown. Não edite `data.js` à mão.

Se mudar `index.html` ou `data.js`, suba a versão do cache em `sw.js` (`receitas-vN`) para
os aparelhos que já instalaram baixarem a nova versão.
