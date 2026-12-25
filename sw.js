const CACHE = "teclado-ivan-v55";
// As gravações do professor ficam em um cache próprio e sobrevivem às atualizações.
const VOICE_CACHE = "teclado-ivan-vozes";
const ASSETS = ["./", "./index.html", "./manifest.webmanifest", "./icon.svg", "./icon-192.png", "./icon-512.png", "./apple-touch-icon.png", "./version.json", "./fontes/besley.woff2", "./fontes/besley-italico.woff2", "./fontes/hanken.woff2", "./fontes/pauta.woff2"];
self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(ASSETS)));
});
self.addEventListener("activate", event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE && k !== VOICE_CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", event => {
  if (/\/voz\/.+\.(mp3|wav)$/.test(event.request.url)) return;
  event.respondWith(fetch(event.request).then(response => {
    const copy = response.clone();
    caches.open(CACHE).then(cache => cache.put(event.request, copy));
    return response;
  }).catch(() => caches.match(event.request)));
});

self.addEventListener("message", event => { if(event.data === "SKIP_WAITING") self.skipWaiting(); });
