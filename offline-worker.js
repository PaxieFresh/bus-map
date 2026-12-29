// Sky Tower Transit: lets the installed app open without a connection.
// The page always comes from the network first, checked with the site on every open (no browser
// caching in between), so a new version shows right away. The saved copy is used when the network is
// down, the site has a problem, or the whole page isn't here within 4 seconds (a weak signal can start
// a download and never finish it). The download goes on behind it and is saved for the next open.
const CACHE = 'skytower-13';
const ADDR = 'skytower-addr';   // the address list: kept across app updates, replaced by the page when a newer list arrives
// The app itself: the only page the worker saves. Other pages on the site (the privacy policy,
// "not found") go straight to the network, so opening one never replaces the app's saved copy.
const APP_PAGES = (() => { const p = new URL(self.registration.scope).pathname; return [p, p + 'index.html']; })();
const FILES = ['./', 'manifest.webmanifest', 'icon-48.png', 'icon-72.png', 'icon-96.png', 'icon-128.png', 'icon-144.png', 'icon-152.png', 'icon-192.png', 'icon-256.png', 'icon-384.png', 'icon-512.png', 'icon-maskable-192.png', 'icon-maskable-512.png', 'icon-monochrome-512.png', 'apple-touch-icon.png', 'apple-touch-icon-152.png', 'apple-touch-icon-167.png', 'favicon.ico'];
async function fillCache() {
  const box = await caches.open(CACHE);
  await box.add(new Request('./', { cache: 'reload' }));   // the app itself has to be there
  await Promise.all(FILES.slice(1).map(f => box.add(new Request(f, { cache: 'reload' })).catch(() => {})));   // a missing icon never keeps the app from working offline
  await self.skipWaiting();
}
async function dropOldCaches() {
  for (const name of await caches.keys()) if (name !== CACHE && name !== ADDR) await caches.delete(name);
  await self.clients.claim();
}
async function savedPage() {
  try {
    const s = await (await caches.open(CACHE)).match('./');
    return s && s.redirected ? new Response(await s.blob(), { status: 200, headers: { 'content-type': 'text/html; charset=utf-8' } }) : s;   // browsers refuse a redirected answer for a page
  } catch (err) { return undefined; }
}
// Asks the site for the page. res: the answer as it arrives. whole: the page once all of it is here and saved.
async function freshPage(url) {
  let res = await fetch(new Request(url.origin + url.pathname + url.search, { cache: 'no-cache', credentials: 'same-origin' }));
  if (res.redirected) res = new Response(res.body, { status: res.status, statusText: res.statusText, headers: res.headers });   // the same here
  if (!res.ok) return { ok: false, res, whole: Promise.resolve(null) };
  const copy = res.clone();
  const whole = (async () => {
    const body = await copy.blob();
    if (!/<\/html>\s*$/.test(await new Response(body.slice(-200)).text())) throw new Error('cut short');   // half a page is never saved over a good one
    const page = new Response(body, { status: 200, headers: { 'content-type': 'text/html; charset=utf-8' } });
    try { await (await caches.open(CACHE)).put('./', page.clone()); } catch (err) { /* the phone is full: it still opens, only not saved */ }
    return page;
  })();
  whole.catch(() => {});   // cut off halfway: the saved copy is used
  return { ok: true, res, whole };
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
    const got = freshPage(url);
    e.waitUntil(got.then(r => r.whole, () => {}));   // finish saving even after an answer was given
    e.respondWith((async () => {
      const saved = await savedPage();
      if (!saved) return (await got).res;                    // first visit: show it as it arrives
      const slow = new Promise(r => setTimeout(r, 4000));
      try {
        const page = await Promise.race([got.then(r => (r.ok ? r.whole : null)), slow]);
        return page || saved;
      } catch (err) {
        return saved;
      }
    })());
    return;
  }
  e.respondWith((async () => (await caches.match(req)) || fetch(req))());   // icons and the manifest: saved copy first
});
