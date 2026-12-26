// Sky Tower site check, run before every publish: the published copy updates itself on a phone,
// settings carry over, street addresses are found online and offline, no Alahele name shows,
// only Sky Tower's caches, WCAG 2.2 AA (day and night), no sideways scroll, no page errors.
// node check_site.js <current site dir> <new site dir> [chrome path]
let pw; try { pw = require('playwright'); } catch (e) { pw = require('playwright-core'); }
const { chromium } = pw;
const http = require('https'), fs = require('fs'), path = require('path');
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const WANT = (fs.readFileSync(path.join(process.argv[3], 'index.html'), 'utf8').match(/<p class="info-data" translate="no">([^<]+)<\/p>/) || [])[1];
const CACHE = (fs.readFileSync(path.join(process.argv[3], 'offline-worker.js'), 'utf8').match(/const CACHE = '([^']+)'/) || [])[1];
let root = process.argv[2];
const NEW = process.argv[3];
const types = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.webmanifest': 'application/manifest+json', '.ico': 'image/x-icon' };
const srv = http.createServer({ key: fs.readFileSync(process.env.CHECK_KEY), cert: fs.readFileSync(process.env.CHECK_CERT) }, (q, r) => {
  let p = decodeURIComponent(q.url.split('?')[0]); if (p.endsWith('/')) p += 'index.html';
  const f = path.join(root, p);
  if (!fs.existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'Content-Type': types[path.extname(f)] || 'application/octet-stream', 'Cache-Control': 'no-cache' });
  fs.createReadStream(f).pipe(r);
}).listen(8731);
const fails = []; const ok = (c, m) => { console.log((c ? 'ok   ' : 'FAIL ') + m); if (!c) fails.push(m); };

async function search(page, q) {
  const box = page.locator('#ppQuery');
  if (!(await box.isVisible())) { if (await page.locator('#whereBtn').isVisible()) await page.locator('#whereBtn').click(); else await page.locator('#ppTo').click(); }
  await box.waitFor({ state: 'visible', timeout: 15000 });
  await box.click(); await box.fill(''); await box.type(q, { delay: 10 });
  await page.waitForTimeout(900);
  return page.evaluate(() => [...document.querySelectorAll('#ppChoices li, #ppChoices button')].map(e => e.innerText.replace(/\s+/g, ' ').trim()).filter(Boolean).slice(0, 6));
}

(async () => {
  const b = await chromium.launch({ executablePath: process.argv[4] || '/usr/bin/google-chrome', args: ['--no-sandbox', '--ignore-certificate-errors'] });
  const ctx = await b.newContext({ ignoreHTTPSErrors: true, viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const page = await ctx.newPage();
  const errs = []; page.on('pageerror', e => errs.push(String(e)));
  // 1. the installed 12.0, with a saved language and text size
  await page.goto('https://localhost:8731/');
  await page.waitForFunction(() => navigator.serviceWorker && navigator.serviceWorker.controller, null, { timeout: 20000 });
  await page.evaluate(() => { localStorage.setItem('skyTowerTransitText', '1'); localStorage.setItem('skyTowerTransitFavs', '["1170"]'); });
  const oldV = await page.evaluate(() => document.querySelector('#aboutDialog .info-data[translate=no]').textContent);
  ok(/Sky Tower Transit/.test(oldV), 'before: installed copy is ' + oldV);
  // 2. the site is updated: the same phone reopens the app
  root = NEW;
  await page.reload(); await page.waitForTimeout(6000);
  const v = await page.evaluate(() => document.querySelector('#aboutDialog .info-data[translate=no]').textContent);
  ok(!!WANT && v === WANT, 'after one reload the phone runs ' + v + ' (want ' + WANT + ')');
  ok(await page.evaluate(() => localStorage.getItem('skyTowerTransitText') === '1' && localStorage.getItem('skyTowerTransitFavs') === '["1170"]'), 'saved text size and stops carried over');
  ok(/Sky Tower/.test(await page.title()), 'title: ' + await page.title());
  // 3. address search, like the test on the phone
  await page.waitForFunction(() => { try { return !!JSON.parse(localStorage.getItem('skyTowerTransitAddr') || 'null'); } catch (e) { return false; } }, null, { timeout: 30000 }).catch(() => {});
  ok(await page.evaluate(() => !!localStorage.getItem('skyTowerTransitAddr')), 'address list saved on the phone by itself');
  for (const [q, want] of [['91-516 Aikanaka Rd', /91-516 Aikanaka/i], ['1515 Ward Ave', /1515 Ward/i], ['1450 ala moana blvd', /1450 Ala Moana/i]]) {
    const r = await search(page, q);
    ok(r.some(t => want.test(t)), 'search "' + q + '" → ' + (r[0] || 'nothing'));
  }
    // 4. nothing says Alahele anywhere a rider can see or hear (every dialog included)
  const named = await page.evaluate(() => {
    const out = [];
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n; (n = w.nextNode());) { const p = n.parentElement; if (p && !/SCRIPT|STYLE/.test(p.tagName) && /alahele/i.test(n.textContent)) out.push(n.textContent.trim().slice(0, 60)); }
    for (const e of document.querySelectorAll('[aria-label],[title],[alt],[placeholder]')) for (const a of ['aria-label', 'title', 'alt', 'placeholder']) if (/alahele/i.test(e.getAttribute(a) || '')) out.push(a + ': ' + e.getAttribute(a));
    return out;
  });
  ok(named.length === 0, 'no Alahele name in page text or labels ' + JSON.stringify(named.slice(0, 3)));
  // 5. caches: only Sky Tower's
  const keys = await page.evaluate(() => caches.keys());
  ok(JSON.stringify(keys.sort()) === JSON.stringify([CACHE, 'skytower-addr'].sort()), 'caches ' + JSON.stringify(keys));
  // 6. offline: reopens and still finds addresses
  await ctx.setOffline(true);
  await page.reload(); await page.waitForTimeout(3000);
  const off = await search(page, '91-516 Aikanaka');
  ok(off.some(t => /91-516 Aikanaka/i.test(t)), 'offline: app opens and finds ' + (off[0] || 'nothing'));
  await ctx.setOffline(false);
  // 7. axe on the board, search, info (day)
  await page.reload(); await page.waitForTimeout(2500);
  for (const [name, act] of [['board', async () => {}], ['search', async () => { await search(page, '1515 Ward'); }], ['info', async () => { await page.keyboard.press('Escape'); await page.evaluate(() => document.getElementById('aboutDialog').showModal()); }]]) {
    await act(); await page.waitForTimeout(500);
    await page.addScriptTag({ content: AXE });
    const res = await page.evaluate(() => axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'] }));
    ok(res.violations.length === 0, 'axe ' + name + ': ' + res.violations.map(x => x.id + '×' + x.nodes.length).join(', '));
  }
  await page.evaluate(() => { const d = document.getElementById('aboutDialog'); if (d.open) d.close(); document.body.classList.add('night'); });
  for (const [name, act] of [['night board', async () => {}], ['night search', async () => { await search(page, '91-516 Aikanaka'); }]]) {
    await act(); await page.waitForTimeout(600);
    await page.addScriptTag({ content: AXE });
    const res = await page.evaluate(() => axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'] }));
    ok(res.violations.length === 0, 'axe ' + name + ': ' + res.violations.map(x => x.id + '×' + x.nodes.length).join(', '));
  }
  const sw = await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth);
  ok(sw, 'no sideways scroll at 390 px');
  ok(errs.length === 0, 'no page errors ' + errs.slice(0, 2).join(' | '));
  await b.close(); srv.close();
  console.log(fails.length ? fails.length + ' FAILED' : 'ALL PASSED');
  process.exit(fails.length ? 1 : 0);
})();
