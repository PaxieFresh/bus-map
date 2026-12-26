// Sky Tower Transit: lets the installed app open without a connection.
// The page always comes from the network first, checked with the site on every open (no browser
// caching in between), so a new version shows right away. The saved copy is used only when the
// network is down or slower than 4 seconds; the page then finds the newer version and reloads itself.
const CACHE = 'skytower-12';
const ADDR = 'skytower-addr';   // the address list: kept across app updates, replaced by the page when a newer list arrives
// The app itself: the only page the worker saves. Other pages on the site (the privacy policy,
// "not found") go straight to the network, so opening one never replaces the app's saved copy.
const APP_PAGES = (() => { const p = new URL(self.registration.scope).pathname; return [p, p + 'index.html']; })();
const FILES = ['./', 'manifest.webmanifest', 'icon-48.png', 'icon-72.png', 'icon-96.png', 'icon-128.png', 'icon-144.png', 'icon-152.png', 'icon-192.png', 'icon-256.png', 'icon-384.png', 'icon-512.png', 'icon-maskable-192.png', 'icon-maskable-512.png', 'icon-monochrome-512.png', 'apple-touch-icon.png', 'apple-touch-icon-152.png', 'apple-touch-icon-167.png', 'favicon.ico'];
async function fillCache() {
  const box = await caches.open(CACHE);
  await box.addAll(FILES.map(f => new Request(f, { cache: 'reload' })));
  await self.skipWaiting();
}
async function dropOldCaches() {
  for (const name of await caches.keys()) if (name !== CACHE && name !== ADDR) await caches.delete(name);
  await self.clients.claim();
}
self.addEventListener('install', event => event.waitUntil(fillCache()));
self.addEventListener('activate', event => event.waitUntil(dropOldCaches()));
self.addEventListener('fetch', e => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method.toUpperCase() !== 'GET') return;   // only reads are cached
  if (url.origin !== self.location.origin) return;   // live feed and weather go straight to the network
  if (url.pathname.endsWith('/version.json') || url.pathname.endsWith('/addresses.json')) return; // update checks always ask the site
  if (/\/addr-[0-9a-f]{12}\.json$/.test(url.pathname)) {   // an address list never changes under its name: the saved copy first
    e.respondWith((async () => {
      const box = await caches.open(ADDR);
      const saved = await box.match(url.pathname);
      if (saved) return saved;
      const res = await fetch(req);
      if (res.ok) await box.put(url.pathname, res.clone());
      return res;
    })());
    return;
  }
  if (req.mode === 'navigate' && !APP_PAGES.includes(url.pathname)) return;   // the privacy policy and other pages
  if (req.mode === 'navigate') {
    e.respondWith((async () => {
      const cache = await caches.open(CACHE);
      const net = fetch(new Request(url.origin + url.pathname + url.search, { cache: 'no-cache', credentials: 'same-origin' })).then(res => { if (res.ok) cache.put('./', res.clone()); return res; });
      const slow = new Promise(r => setTimeout(r, 4000));
      try {
        const first = await Promise.race([net, slow.then(() => null)]);
        if (first) return first;
        const saved = await cache.match('./');
        return saved || await net;
      } catch (err) {
        const saved = await cache.match('./');
        if (saved) return saved;
        throw err;
      }
    })());
    return;
  }
  e.respondWith((async () => (await caches.match(req)) || fetch(req))());   // icons and the manifest: saved copy first
});
