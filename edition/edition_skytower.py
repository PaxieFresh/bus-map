"""Sky Tower Transit edition: turns a built Alahele page into the Sky Tower page.

Usage:
    python3 edition_skytower.py <alahele site folder or index.html> <sky tower v10.1 index.html> <out dir> [--check <ohbus index.html>]

Given the Alahele site folder (the published repo), it also writes the offline worker and copies
the street address list, so the whole Sky Tower site follows each Alahele release.
The version follows Alahele's: Alahele X.Y makes Sky Tower Transit 1X.Y.

The v10.1 page is read only for Sky Tower's own pieces: its colours (to map Alahele teal back
to Sky Tower blue), its emblem, the resident manager contact line and the Sky Tower phrases in
its translations. Everything else (engine, features, data) is Alahele's.
Writes <out dir>/index.html and <out dir>/version.json (plus offline-worker.js, addresses.json and addr-*.json from a site folder).
"""
import collections
import hashlib
import json
import re
import sys

import teal_blue as TB

SKY = {'lat': 21.307997, 'lon': -157.847504}   # 1515 Ward Avenue


def styles(html):
    return re.findall(r'<style[^>]*>(.*?)</style>', html, re.S)


def reverse_colour_map(v10):
    """teal -> blue for day and night rules, from every colour the v10.1 stylesheets use."""
    pick = {False: collections.defaultdict(collections.Counter), True: collections.defaultdict(collections.Counter)}
    for css in styles(v10):
        for m in re.finditer(r'([^{}]*)\{([^{}]*)\}', css):
            night = 'body.night' in m.group(1)
            for x in re.findall(r'#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b', m.group(2)):
                full = (''.join(c * 2 for c in x) if len(x) == 3 else x).lower()
                t = TB._turn(full, night)
                if t:
                    pick[night][t.lower()]['#' + full] += 1
            for r, g, b in re.findall(r'rgba\(\s*(\d+),\s*(\d+),\s*(\d+),', m.group(2)):
                full = '%02x%02x%02x' % (int(r), int(g), int(b))
                t = TB._turn(full, night)
                if t:
                    pick[night][t.lower()]['#' + full] += 1
    # the pinned brand colours map back to Sky Tower's main blue first
    pin = {False: {TB.ALA_TEAL: '#3168b2', TB.ALA_TEAL_HOVER: '#28579a', TB.ALA_TEAL_DARK: '#24508a', TB.ALA_TEAL_NIGHT: '#3a6fba'},
           True: {TB.ALA_TEAL: '#3168b2', TB.ALA_TEAL_NIGHT: '#3168b2', TB.ALA_TEAL_HOVER: '#28579a', TB.ALA_TEAL_DARK: '#24508a'}}
    out = {}
    for night in (False, True):
        out[night] = {k: c.most_common(1)[0][0] for k, c in pick[night].items()}
        out[night].update(pin[night])
    return out


def recolour_css(css, back):
    def fix_block(m):
        sel, body = m.group(1), m.group(2)
        table = back['body.night' in sel]
        def hx(mm):
            x = mm.group(1)
            full = ('#' + (''.join(c * 2 for c in x) if len(x) == 3 else x)).lower()
            return table.get(full, mm.group(0))
        def rg(mm):
            full = '#%02x%02x%02x' % tuple(int(v) for v in mm.group(1, 2, 3))
            b = table.get(full)
            if not b:
                return mm.group(0)
            return 'rgba(%d, %d, %d, %s)' % (int(b[1:3], 16), int(b[3:5], 16), int(b[5:7], 16), mm.group(4))
        body = re.sub(r'#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b', hx, body)
        body = re.sub(r'rgba\(\s*(\d+),\s*(\d+),\s*(\d+),\s*([.\d]+)\s*\)', rg, body)
        return sel + '{' + body + '}'
    return re.sub(r'([^{}]*)\{([^{}]*)\}', fix_block, css)


def write_site_files(site, o, version):
    """The offline worker (Alahele's, with Sky Tower's names and caches) and the street address list."""
    import shutil
    w = (site / 'offline-worker.js').read_text(encoding='utf-8')
    w, n1 = re.subn(r"^// Alahele:", "// Sky Tower Transit:", w, flags=re.M)
    w, n2 = re.subn(r"const CACHE = 'alahele-[^']+';", "const CACHE = 'skytower-%s';" % version.split()[-1].split('.')[0], w)
    w, n3 = re.subn(r"const ADDR = 'alahele-addr';", "const ADDR = 'skytower-addr';", w)
    if (n1, n2, n3) != (1, 1, 1) or 'alahele' in w.lower():
        sys.exit('edition: worker names: %r' % ((n1, n2, n3),))
    (o / 'offline-worker.js').write_text(w, encoding='utf-8')
    meta = json.loads((site / 'addresses.json').read_text(encoding='utf-8'))
    files = sorted(p.name for p in site.glob('addr-*.json'))
    if meta.get('file') not in files:
        sys.exit('edition: address list %r missing' % meta.get('file'))
    for old in o.glob('addr-*.json'):
        if old.name not in files:
            old.unlink()
    for f in files:
        shutil.copyfile(site / f, o / f)
    shutil.copyfile(site / 'addresses.json', o / 'addresses.json')


def main():
    check = None
    if '--check' in sys.argv:
        k = sys.argv.index('--check')
        check = sys.argv[k + 1]
        del sys.argv[k:k + 2]
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    import pathlib
    src = pathlib.Path(sys.argv[1])
    site = src if src.is_dir() else None
    h = open(site / 'index.html' if site else src, encoding='utf-8').read()
    mv = re.search(r'<p class="info-data" translate="no">Alahele (\d+)\.(\d+)</p>', h)
    if not mv:
        sys.exit('edition: Alahele version line not found')
    VERSION = 'Sky Tower Transit %d.%s' % (10 + int(mv.group(1)), mv.group(2))
    v10 = open(sys.argv[2], encoding='utf-8').read()
    out = sys.argv[3]

    def rep(old, new, count=1):
        # visible page text (everything before the embedded data and code), or code when not found there
        nonlocal h
        cut = h.index('<script id="schedule-data"')
        page, rest = h[:cut], h[cut:]
        n = page.count(old)
        if n == 0:
            n = rest.count(old)
            if n != count:
                sys.exit('edition: expected %d of %r, found %d' % (count, old[:70], n))
            h = page + rest.replace(old, new)
            return
        if n != count:
            sys.exit('edition: expected %d of %r, found %d' % (count, old[:70], n))
        h = page.replace(old, new) + rest

    # ---- Sky Tower's own pieces from v10.1
    emblem = re.search(r'<link rel="icon" type="image/png" href="(data:image/png;base64,[^"]+)">', v10).group(1)
    org = re.search(r'(<p class="about-org">.*?</p>)', v10, re.S).group(1).replace('class="about-org"', 'class="info-org"')
    v10_dict = json.loads(re.search(r'var DICT = (\{.*?\});\n', v10, re.S).group(1))
    back = reverse_colour_map(v10)

    # ---- page head and name
    rep('<title>Alahele · Oʻahu bus &amp; rail</title>', '<title>Sky Tower Transit · Every Oʻahu bus</title>')
    rep('content="Alahele" name="apple-mobile-web-app-title"', 'content="Sky Tower Bus" name="apple-mobile-web-app-title"')
    desc = 'Every TheBus and Skyline trip on Oʻahu, with the next buses from Sky Tower, 1515 Ward Avenue. Trip plans and step-by-step guides. Works offline, no tracking.'
    # whatever Alahele's own description says (it changes), Sky Tower's replaces it in both places
    h, n = re.subn(r'<meta content="[^"]*" (name="description"|property="og:description")>', lambda mm: '<meta content="' + desc + '" ' + mm.group(1) + '>', h)
    if n != 2:
        sys.exit('edition: description: expected 2, found %d' % n)
    rep('content="Alahele, Oahu bus, Honolulu bus, TheBus, Skyline, trip planner, next bus, HOLO fares, transit map, offline"',
        'content="Sky Tower, Oahu bus, TheBus, Skyline, Honolulu, Makiki, Ward Avenue, trip planner, HOLO fares, transit map, offline"')
    rep('content="Alahele · Oʻahu bus &amp; rail" property="og:title"', 'content="Sky Tower Transit" property="og:title"')
    rep('content="#0f5257" name="theme-color"', 'content="#3168b2" name="theme-color"')
    # logo: the Sky Tower emblem everywhere the Alahele mark was
    h = re.sub(r'href="data:image/svg\+xml;base64,[^"]+" rel="icon" type="image/svg\+xml"', 'href="' + emblem + '" rel="icon" type="image/png"', h, count=1)
    h, n = re.subn(r'(<img alt="[^"]*" class="(?:brand-mark|info-mark)"[^>]*?src=")data:image/svg\+xml;base64,[^"]+"', lambda m: m.group(1) + emblem + '"', h)
    if n != 2:
        sys.exit('edition: logo images: expected 2, found %d' % n)
    rep('alt="Alahele logo"', 'alt="Sky Tower logo"')
    rep('<span>Alahele</span></a></h1>', '<span>Sky Tower <b>Transit</b></span></a></h1>')
    rep('<span class="more-v">How to use Alahele, help line, privacy</span>', '<span class="more-v">How to use Sky Tower Transit, help line, privacy</span>')
    # home is Sky Tower
    rep('title="Board: next buses near home (H)"', 'title="Board: next buses near Sky Tower (H)"')
    rep('>Next buses near home</h2>', '>Next buses near Sky Tower</h2>')
    rep('the home button for the next buses near home,', 'the home button for the next buses near Sky Tower,')
    rep('the next buses you can still make from home, sorted by when to leave (press H).', 'the next buses you can still make from Sky Tower, sorted by when to leave (press H).')
    rep('>Back to home</button>', '>Back to Sky Tower</button>')
    # info sheet
    rep('<h2 id="aboutTitle">Alahele</h2>', '<h2 id="aboutTitle">Sky Tower Transit</h2>')
    rep('>Every Oʻahu bus and Skyline train: next buses near you, trip plans and step-by-step guides.</p>',
        '>Every Oʻahu bus and Skyline train, plus the next buses from Sky Tower.</p>')
    rep(mv.group(0), '<p class="info-data" translate="no">' + VERSION + '</p>')
    h, n = re.subn(r'<p class="info-data">Alahele is independent\.[^<]*</p>', org, h)
    if n != 1:
        sys.exit('edition: independence line not found')
    h = re.sub(r'Alahele keeps the whole timetable', 'Sky Tower Transit keeps the whole timetable', h)
    # Alahele's privacy policy page is on Alahele's site, not this one: Info keeps its privacy line, without the link
    if ' <a href="privacy">Privacy policy</a>' in h:
        rep(' <a href="privacy">Privacy policy</a>', '')

    # ---- code: Sky Tower as the saved home, its storage keys, its pin and cache
    rep("  if (saved && Number.isFinite(saved.lat) && Number.isFinite(saved.lon)) savedHome = { lat: saved.lat, lon: saved.lon };",
        "  if (saved && Number.isFinite(saved.lat) && Number.isFinite(saved.lon)) savedHome = { lat: saved.lat, lon: saved.lon };\n"
        "  savedHome = { lat: %r, lon: %r };   // this edition's home is always Sky Tower, 1515 Ward Avenue" % (SKY['lat'], SKY['lon']))
    rep("name: 'Home', sub: 'Saved on this device',", "name: 'Sky Tower', sub: '1515 Ward Ave',")
    rep("'Plan a trip from home'", "'Plan a trip from Sky Tower'")
    rep('id="homeNearMe" type="button">Near me now</button>', 'id="homeNearMe" type="button">Use my location instead</button>')
    rep(": 'Next buses near home';\n }", ": 'Next buses near Sky Tower';\n }")
    rep(": 'Lines near home';", ": 'Lines near Sky Tower';")
    # 2.2: last way home tonight means back to Sky Tower here
    for old, new in [("'Last way home tonight'", "'Last way back to Sky Tower tonight'"),
                     ("'No more buses home tonight from here. TheBus info line: (808) 848-5555.'", "'No more buses to Sky Tower tonight from here. TheBus info line: (808) 848-5555.'")]:
        if old in h:
            rep(old, new)
    rep("function homeFromText() { return home.temp ? 'here' : 'home'; }", "function homeFromText() { return home.temp ? 'here' : 'Sky Tower'; }")
    rep("const label = window.skyTr ? window.skyTr('Home') : 'Home';", "const label = 'Sky Tower';")
    h = h.replace("'alahele-addr'", "'skytower-addr'")
    h, n = re.subn(r"\balahele([A-Z]\w*)", r"skyTowerTransit\1", h)
    if n < 12:
        sys.exit('edition: storage keys: only %d renamed' % n)
    # Change home is Alahele's; Sky Tower's home stays Sky Tower (Near me now still works)
    i = h.index('</style>', h.index('<style>', h.index('<body')))
    h = h[:i] + '\n#homeChange { display: none !important; }\n' + h[i:]

    # ---- map: the Sky Tower emblem marks the building (Alahele draws a pin)
    i = h.index('function drawHomeMarker() {')
    j = h.index('\n }\n', i) + 3
    h = h[:i] + """function drawHomeMarker() {
  if (!savedHome) return;
  const p = toXY(savedHome.lat, savedHome.lon);
  if (p[0] < -90 || p[0] > VW + 30 || p[1] < -40 || p[1] > VH + 40) return;
  const x = p[0], y = p[1];
  const night = TH === THEMES.night;
  const zoomRel = view.k / fitK;
  const r = zoomRel < 1.6 ? 9 : zoomRel < 4 ? 12 : 15;
  // soft blue halo, then a white ring with the emblem inside
  const halo = ctx.createRadialGradient(x, y, r * 0.6, x, y, r * 2.6);
  halo.addColorStop(0, 'rgba(49,104,178,.28)');
  halo.addColorStop(1, 'rgba(49,104,178,0)');
  ctx.fillStyle = halo;
  ctx.beginPath();
  ctx.arc(x, y, r * 2.6, 0, TWO_PI);
  ctx.fill();
  ctx.save();
  ctx.shadowColor = 'rgba(15,30,55,.35)';
  ctx.shadowBlur = 8;
  ctx.shadowOffsetY = 2;
  disc(x, y, r + 2.5, '#ffffff');
  ctx.restore();
  if (EMBLEM.complete && EMBLEM.naturalWidth) {
   ctx.save();
   ctx.beginPath();
   ctx.arc(x, y, r, 0, TWO_PI);
   ctx.clip();
   ctx.drawImage(EMBLEM, x - r, y - r, r * 2, r * 2);
   ctx.restore();
  } else disc(x, y, r, '#3168b2');
  if (zoomRel > 2.2) {
   const label = 'Sky Tower';
   ctx.font = '800 12px ' + UI_FONT;
   ctx.textAlign = 'left';
   ctx.textBaseline = 'middle';
   const tw = ctx.measureText(label).width;
   const lx = x + r + 8, ly = y;
   ctx.fillStyle = night ? 'rgba(22,35,58,.94)' : 'rgba(255,255,255,.95)';
   ctx.beginPath();
   if (ctx.roundRect) ctx.roundRect(lx - 6, ly - 10, tw + 12, 20, 10); else ctx.rect(lx - 6, ly - 10, tw + 12, 20);
   ctx.fill();
   ctx.fillStyle = night ? '#9cc0f0' : '#3168b2';
   ctx.fillText(label, lx, ly + 0.5);
  }
 }
 const EMBLEM = new Image();
 EMBLEM.onload = draw;
 EMBLEM.src = LOGO_URL;
""" + h[j:]

    # ---- colours: Alahele teal back to Sky Tower blue
    def fix_style(m):
        return m.group(1) + recolour_css(m.group(2), back) + m.group(3)
    h = re.sub(r'(<style[^>]*>)(.*?)(</style>)', fix_style, h, flags=re.S)
    for a, b in [("'#0f5257'", "'#3168b2'"), ("'#1a7a80'", "'#3a6fba'"), ("'#0b4448'", "'#28579a'"), ("'#9fd8d2'", "'#a8c6f0'"),
                 ("rgba(15,82,87,", "rgba(49,104,178,"), ("ctx.fillStyle = '#f4b942';", "ctx.fillStyle = '#ffffff';")]:
        h = h.replace(a, b)

    # ---- the newer Alahele colours (look layer and map palette): turn teal hues to Sky Tower blue,
    # same lightness and strength, so contrast stays the same. Greens (parks), the Skyline teal,
    # the yellow stop and greys are left alone.
    shift = TB._oklch(0x31, 0x68, 0xb2)[2] - TB._oklch(0x0f, 0x52, 0x57)[2]

    def to_blue(r, g, b):
        L, C, H = TB._oklch(r, g, b)
        if C < 0.005 or not 160 <= H <= 215:
            return None
        return TB._from_oklch(L, C, H + shift)

    def turn_text(t):
        def hx(m):
            x = m.group(1)
            full = ''.join(c * 2 for c in x) if len(x) == 3 else x
            nb = to_blue(int(full[:2], 16), int(full[2:4], 16), int(full[4:], 16))
            return m.group(0) if not nb else '#%02x%02x%02x' % nb
        return re.sub(r'#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b', hx, t)

    def turn_rgba(t):
        def rg(m):
            nb = to_blue(int(m.group(2)), int(m.group(4)), int(m.group(6)))
            if not nb:
                return m.group(0)
            return '%s(%d,%s%d,%s%d,' % (m.group(1), nb[0], m.group(3), nb[1], m.group(5), nb[2])
        return re.sub(r'(rgba?)\((\d+),(\s*)(\d+),(\s*)(\d+),', rg, t)

    # every style block (the look layer, the 2.x layers and night mode): the Skyline teal lives only in THEMES
    h = re.sub(r'(<style[^>]*>)(.*?)(</style>)', lambda m: m.group(1) + turn_rgba(turn_text(m.group(2))) + m.group(3), h, flags=re.S)
    i = h.index(' const THEMES = {')
    j = h.index('\n };\n', i)
    block = h[i:j]
    keep = []   # the Skyline line colour stays Skyline teal: set those values aside while turning

    def aside(m):
        keep.append(m.group(0))
        return '@@%d@@' % (len(keep) - 1)
    block = re.sub(r"(?:stationText|sky): '[^']*'", aside, block)
    turned = turn_rgba(turn_text(block))
    turned = re.sub(r'@@(\d+)@@', lambda m: keep[int(m.group(1))], turned)
    h = h[:i] + turned + h[j:]
    # Sky Tower's longer name on narrow phones, and no Alahele yellow
    i = h.index('</style>', h.index('/* ===== Alahele look:'))
    h = h[:i] + """
:root { --price: #ffffff; --stop: #ffffff; --sun: #ffffff; }
.bd-go:not(.now) { background: rgba(255, 255, 255, .12); }
@media (max-width: 400px) { .brand b { display: none; } }
@media (max-width: 345px) { .brand span { clip-path: inset(50%); height: 1px; position: absolute; white-space: nowrap; width: 1px; } h1 { padding-right: 6px !important; } }
""" + h[i:]
    rep('<circle cx="27" cy="14" fill="#f4b942" r="4"/>', '<circle cx="27" cy="14" fill="currentColor" r="4"/>')
    h = h.replace('/* ===== Alahele look:', '/* ===== look:')

    # ---- translations: bring back the Sky Tower phrases
    m = re.search(r'var DICT = (\{.*?\});\n', h, re.S)
    D = json.loads(m.group(1))
    added = 0
    for k, v in v10_dict['exact'].items():
        if ('Sky Tower' in k or k == 'Use my location instead') and k not in D['exact']:
            D['exact'][k] = v
            added += 1
    have = {r[0] for r in D['rules']}
    for r in v10_dict['rules']:
        if 'Sky Tower' in r[0] and r[0] not in have:
            D['rules'].append(r)
            added += 1
    NEW = {
        'Board: next buses near Sky Tower (H)': ['発車案内: スカイタワー付近の次のバス (H)', '출발 안내: 스카이 타워 근처 다음 버스 (H)', '发车时刻：Sky Tower 附近的下一班车 (H)', '發車時刻：Sky Tower 附近的下一班車 (H)', 'Mga alis: susunod na bus malapit sa Sky Tower (H)', 'Panaw: sumaruno a bus iti asideg ti Sky Tower (H)'],
        'Lines near Sky Tower': ['スカイタワー付近の路線図', '스카이 타워 근처 노선도', 'Sky Tower 附近的线路图', 'Sky Tower 附近的路線圖', 'Mga linya malapit sa Sky Tower', 'Dagiti linia iti asideg ti Sky Tower'],
        'How to use Sky Tower Transit, help line, privacy': ['Sky Tower Transit の使い方、問い合わせ先、プライバシー', 'Sky Tower Transit 사용법, 문의 전화, 개인정보', 'Sky Tower Transit 使用方法、咨询电话、隐私', 'Sky Tower Transit 使用方法、諮詢電話、隱私', 'Paano gamitin ang Sky Tower Transit, help line, privacy', 'Kasano nga usaren ti Sky Tower Transit, linia ti tulong, privacy'],
        'the next buses you can still make from Sky Tower, sorted by when to leave (press H).': ['スカイタワーから間に合う次のバスを、出発すべき時刻順に表示します (H キー)。', '스카이 타워에서 아직 탈 수 있는 다음 버스를 출발해야 할 시각순으로 보여 줍니다 (H 키).', '按出发时间列出您从 Sky Tower 还赶得上的下一班车（按 H）。', '按出發時間列出您從 Sky Tower 還趕得上的下一班車（按 H）。', 'ang mga susunod na bus na maaabutan mo pa mula sa Sky Tower, ayon sa oras ng pag-alis (pindutin ang H).', 'dagiti sumaruno a bus a maabotam pay manipud iti Sky Tower, segun ti oras ti panagpanaw (pinduten ti H).'],
    }
    NEW.update({
        'Last way back to Sky Tower tonight': ['今夜スカイタワーへ戻る最後の便', '오늘 밤 스카이 타워로 돌아가는 마지막 방법', '今晚回 Sky Tower 的最后一班', '今晚回 Sky Tower 的最後一班', 'Huling paraan pabalik sa Sky Tower ngayong gabi', 'Maudi a wagas nga agsubli iti Sky Tower ita a rabii'],
        'No more buses to Sky Tower tonight from here. TheBus info line: (808) 848-5555.': ['今夜ここからスカイタワーへ行くバスはもうありません。TheBus 案内: (808) 848-5555。', '오늘 밤 여기서 스카이 타워로 가는 버스가 더 없습니다. TheBus 안내: (808) 848-5555.', '今晚从这里去 Sky Tower 的公交已经没有了。TheBus 咨询电话：(808) 848-5555。', '今晚從這裡去 Sky Tower 的公車已經沒有了。TheBus 諮詢電話：(808) 848-5555。', 'Wala nang bus papuntang Sky Tower mula rito ngayong gabi. TheBus info line: (808) 848-5555.', 'Awanen ti bus a mapan iti Sky Tower manipud ditoy ita a rabii. TheBus info line: (808) 848-5555.'],
    })
    for k, v in NEW.items():
        if k not in D['exact']:
            D['exact'][k] = v
            added += 1
    h = h[:m.start(1)] + json.dumps(D, ensure_ascii=False, separators=(',', ':')) + h[m.end(1):]

    # ---- final scan: nothing of Alahele left where a rider can see it
    seen = re.sub(r'<(script|style)[^>]*>.*?</\1>', '', h, flags=re.S)
    left = re.findall(r'.{0,40}Alahele.{0,40}', seen)
    if left:
        sys.exit('edition: "Alahele" still visible: %r' % left[:3])
    if re.search(r'(?i)#0f5257', h):
        sys.exit('edition: Alahele teal left in the page')

    # ---- build id
    h = re.sub(r"var BUILD = '[0-9a-f]{12}';", "var BUILD = 'b0000000000b';", h)
    build = hashlib.sha256(h.encode('utf-8')).hexdigest()[:12]
    h = h.replace("var BUILD = 'b0000000000b';", "var BUILD = '%s';" % build)
    o = pathlib.Path(out)
    o.mkdir(parents=True, exist_ok=True)
    (o / 'index.html').write_text(h, encoding='utf-8')
    (o / 'version.json').write_text(json.dumps({'build': build}) + '\n')
    if site:
        write_site_files(site, o, VERSION)
    print(VERSION, 'build', build, 'KB', len(h.encode()) // 1024, 'translations added', added)
    if check:   # same originality gate as build.py: over 2% of the original page's code fails the edition
        import provenance
        orig, mine, worst = provenance.blocks(open(check, encoding='utf-8').read()), provenance.blocks(h), 0.0
        for kind in ('js', 'css', 'html'):
            c, t, _ = provenance.check(orig[kind], mine[kind], kind)
            content, _ = provenance.content_share(orig[kind], mine[kind], kind)
            gate = content if kind == 'html' else 100 * c / max(1, t)
            worst = max(worst, gate)
            print('  original-code check %-4s %5.2f%%' % (kind, gate))
        if worst > 2:
            sys.exit('original-code check failed')


if __name__ == '__main__':
    main()
