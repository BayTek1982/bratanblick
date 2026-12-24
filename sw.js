// Bratan-Blick: holt immer zuerst die frische Seite; ohne Netz die zuletzt gesehene.
const LAGER = 'bratan-blick-2';
const BIBLIOTHEK = 'https://unpkg.com/lightweight-charts@';
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(
  caches.keys()
    .then(n => Promise.all(n.filter(x => x.startsWith('bratan-blick-') && x !== LAGER).map(x => caches.delete(x))))
    .then(() => self.clients.claim())
));
async function merken(anfrage, antwort) {
  if (antwort.ok) (await caches.open(LAGER)).put(anfrage, antwort.clone());
  return antwort;
}
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET') return;
  // Die Chart-Bibliothek hat eine feste Version: einmal laden, danach aus dem Speicher.
  if (r.url.startsWith(BIBLIOTHEK)) {
    e.respondWith(caches.match(r).then(t => t || fetch(r).then(a => merken(r, a))));
    return;
  }
  if (new URL(r.url).origin !== location.origin) return;
  e.respondWith(fetch(r, { cache: 'no-cache' }).then(a => merken(r, a)).catch(() => caches.match(r, { ignoreSearch: true })));
});
