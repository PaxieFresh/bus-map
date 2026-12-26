"""Provenance check: how much of Alahele still matches the original ohbus page.
Compares token sequences (JS/HTML: 12 tokens, CSS: 12 tokens) against the original
index.html and lists every match. Usage: python3 provenance.py <ohbus index.html> <alahele index.html> [--max-share PCT]"""
import re, sys
def blocks(html):
    js = '\n'.join(m.group(2) for m in re.finditer(r'<script(?![^>]*\bid=)([^>]*)>(.*?)</script>', html, re.S))
    css = '\n'.join(re.findall(r'<style[^>]*>(.*?)</style>', html, re.S))
    body = re.sub(r'<(script|style)[^>]*>.*?</\1>', '', html, flags=re.S)
    body = re.sub(r'data:[^"\')]+', 'data:', body)
    return {'js': js, 'css': css, 'html': body}
def toks(s, kind):
    if kind == 'css':
        return re.findall(r'[\w#.%-]+|[^\s\w]', s)
    return re.findall(r'[A-Za-z_$][\w$]*|\d+(?:\.\d+)?|"[^"\n]*"|\'[^\'\n]*\'|\S', s)
HTML_WORDS = set("""DOCTYPE html head body meta link title script style div span p a b i em strong small
button input label select option form fieldset legend section header footer nav main aside dialog details summary ul ol li
img svg path circle rect g h1 h2 h3 h4 table tr td th noscript canvas class id type role aria hidden true false
viewBox d fill stroke width height cx cy r x y rx none currentColor linecap linejoin round charset lang en utf
content name href rel src alt tabindex for""".split())
def has_content(run, kind):
    if kind != 'html':
        return True
    words = re.findall(r'[A-Za-z\u00c0-\uffff][\w\u00c0-\uffff]*', re.sub(r'"[^"]*"', ' ', run))
    quoted = [q for q in re.findall(r'"([^"]*)"', run) if q not in ('button', 'true', 'false', 'none', 'currentColor', 'round', '0 0 24 24') and not re.fullmatch(r'[\d.]+', q)]
    return len([w for w in words if w not in HTML_WORDS]) + len(quoted) >= 3
def check(orig, new, kind, n=12):
    ot, nt = toks(orig, kind), toks(new, kind)
    seen = set(tuple(ot[i:i + n]) for i in range(len(ot) - n + 1))
    cov = [False] * len(nt)
    for i in range(len(nt) - n + 1):
        if tuple(nt[i:i + n]) in seen:
            for j in range(i, i + n):
                cov[j] = True
    runs, i = [], 0
    while i < len(nt):
        if cov[i]:
            j = i
            while j < len(nt) and cov[j]:
                j += 1
            runs.append(' '.join(nt[i:j]))
            i = j
        else:
            i += 1
    return sum(cov), len(nt), runs
def content_share(orig, new, kind):
    c, t, runs = check(orig, new, kind)
    keep = [r for r in runs if has_content(r, kind)]
    return 100 * sum(len(r.split(' ')) for r in keep) / max(1, t), keep
if __name__ == '__main__':
    o = blocks(open(sys.argv[1], encoding='utf-8').read())
    a = blocks(open(sys.argv[2], encoding='utf-8').read())
    limit = float(sys.argv[sys.argv.index('--max-share') + 1]) if '--max-share' in sys.argv else None
    worst = 0
    for kind in ('js', 'css', 'html'):
        c, t, runs = check(o[kind], a[kind], kind)
        share = 100 * c / max(1, t)
        worst = max(worst, share)
        print('%-4s %6.2f%% of %d tokens match the original in runs of 12+ tokens (%d runs)' % (kind, share, t, len(runs)))
        for r in runs:
            print('      ~ ' + r[:160])
    if limit is not None and worst > limit:
        sys.exit('provenance check failed: %.2f%% > %.2f%%' % (worst, limit))
