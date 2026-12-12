/* Cache do app shell — receitas funcionam offline após a 1ª visita. */
const CACHE = "receitas-v10";
const ASSETS = ["./", "./index.html", "./data.js", "./manifest.webmanifest",
                "./icon-192.png", "./icon-512.png", "./icon-maskable-512.png"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", e => {
  e.waitUntil(
    caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== location.origin) return;
  // navegação: rede primeiro, cache como reserva (offline)
  if (req.mode === "navigate") {
    e.respondWith(
      fetch(req).then(res => {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put("./index.html", copy));
        return res;
      }).catch(_ => caches.match("./index.html"))
    );
    return;
  }
  // estáticos: cache primeiro
  e.respondWith(
    caches.match(req).then(hit => hit || fetch(req).then(res => {
      const copy = res.clone();
      caches.open(CACHE).then(c => c.put(req.url.includes("data.js") ? "./data.js" : req, copy));
      return res;
    }).catch(_ => caches.match("./index.html")))
  );
});
