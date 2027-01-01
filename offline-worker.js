// Sky Tower Transit: lets the installed app open without a connection.
// The page always comes from the network first, checked with the site on every open (no browser
// caching in between), so a new version shows right away. The saved copy is used when the network is
// down, the site has a problem, or the whole page isn't here within 4 seconds (a weak signal can start
// a download and never finish it). The download goes on behind it and is saved for the next open.
// Nothing waits for the phone's storage either: on a phone in trouble it can stop answering, or be full.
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
const wait = ms => new Promise(r => setTimeout(r, ms, null));
const soon = p => Promise.race([p, wait(1500)]);   // null: the storage hasn't answered
async function savedPage() {   // undefined: nothing is saved
  try {
    const s = await (await caches.open(CACHE)).match('./');
    return s && s.redirected ? asPage(await s.blob()) : s;   // browsers refuse a redirected answer for a page
  } catch (err) { return undefined; }
}
function asPage(body) { return new Response(body, { status: 200, headers: { 'content-type': 'text/html; charset=utf-8' } }); }
// Asks the site for the page. res: the answer as it arrives. whole: all of it. kept: done once it is saved.
async function freshPage(url) {
  let res = await fetch(new Request(url.origin + url.pathname + url.search, { cache: 'no-cache', credentials: 'same-origin' }));
  if (res.redirected) res = new Response(res.body, { status: res.status, statusText: res.statusText, headers: res.headers });   // the same here
  if (!res.ok) return { ok: false, res, whole: Promise.resolve(null), kept: Promise.resolve() };
  const copy = res.clone();
  const whole = (async () => {
    const body = await copy.blob();
    if (!/<\/html>\s*$/.test(await new Response(body.slice(-200)).text())) throw new Error('cut short');   // half a page is never saved over a good one
    return body;
  })();
  const kept = whole.then(async body => (await caches.open(CACHE)).put('./', asPage(body))).catch(() => {});   // cut off halfway: nothing is saved. The phone is full: it still opens, only not saved
  return { ok: true, res, whole, kept };
}
// What a rider sees: the newest page when all of it is here in time, else the saved one.
async function openPage(got) {
  const keptCopy = savedPage(), slow = wait(4000);
  const whole = got.then(r => (r.ok ? r.whole : null)).then(body => body && asPage(body));
  whole.catch(() => {});   // no network, or cut off halfway: the saved copy is used
  const saved = await soon(keptCopy);
  if (saved === undefined) return (await got).res;   // first visit: show it as it arrives
  if (saved) {
    try { return (await Promise.race([whole, slow])) || saved; } catch (err) { return saved; }
  }
  // The storage is stuck. Whichever comes first: all of the page from the site, or the saved copy after all. Then whatever the site has sent so far
  const only = p => p.then(x => x || new Promise(() => {}), () => new Promise(() => {}));
  return (await Promise.race([only(whole), only(keptCopy), wait(6000)])) || (await got).res;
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
      const box = await soon(caches.open(ADDR).catch(() => null));
      const saved = box && await soon(box.match(url.pathname).catch(() => null));
      if (saved) return saved;
      const res = await fetch(req);
      if (res.ok && box) await soon(box.put(url.pathname, res.clone()).catch(() => {}));   // the phone is full: it's used this time, only not saved
      return res;
    })());
    return;
  }
  if (req.mode === 'navigate' && !APP_PAGES.includes(url.pathname)) return;   // the privacy policy and other pages
  if (req.mode === 'navigate') {
    const got = freshPage(url);
    e.waitUntil(got.then(r => r.kept, () => {}));   // finish saving even after an answer was given
    e.respondWith(openPage(got));
    return;
  }
  e.respondWith((async () => (await soon(caches.match(req).catch(() => null))) || fetch(req))());   // icons and the manifest: saved copy first
});
