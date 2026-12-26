"""Sky Tower blue <-> Alahele teal colour mapping (OKLab hue turn), as used to make Alahele from Sky Tower Transit."""
import re
ALA_TEAL, ALA_TEAL_DARK, ALA_TEAL_HOVER, ALA_TEAL_NIGHT, ALA_TINT, ALA_YELLOW = "#0f5257", "#0a3d41", "#0b4448", "#1a7a80", "#9fd8d2", "#f4b942"
# ---- 5. Colors: Sky Tower blue -> Alahele teal (logo #0F5257, stop yellow #F4B942) ----
# Hue is turned in OKLab (keeps perceived lightness, so text contrast holds); the main blues are pinned
# to the logo teal exactly; water, the blue "you are here" dot and route colors are left alone.
def _lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _unlin(c):
    c = c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
    return max(0, min(255, round(c * 255)))


def _oklch(r, g, b):
    r, g, b = _lin(r), _lin(g), _lin(b)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    A = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    import math
    return L, math.hypot(A, B), math.degrees(math.atan2(B, A)) % 360


def _from_oklch(L, C, H):
    import math
    A, B = C * math.cos(math.radians(H)), C * math.sin(math.radians(H))
    for _ in range(30):   # pull chroma in until the color fits in sRGB
        l = (L + 0.3963377774 * A + 0.2158037573 * B) ** 3
        m = (L - 0.1055613458 * A - 0.0638541728 * B) ** 3
        s = (L - 0.0894841775 * A - 1.2914855480 * B) ** 3
        rgb = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
               -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
               -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
        if all(-0.0005 <= v <= 1.0005 for v in rgb):
            return tuple(_unlin(min(1, max(0, v))) for v in rgb)
        A *= 0.94
        B *= 0.94
    return tuple(_unlin(min(1, max(0, v))) for v in rgb)


_TEAL_H = _oklch(15, 82, 87)[2]
_PIN_DAY = {"3168b2": ALA_TEAL, "2f63ab": ALA_TEAL, "2563eb": ALA_TEAL, "24508a": ALA_TEAL_DARK, "28579a": ALA_TEAL_HOVER, "1d4ed8": ALA_TEAL_HOVER,
            "3a6fba": ALA_TEAL_NIGHT, "1d4f91": ALA_TEAL_DARK, "1d3f6e": ALA_TEAL_DARK}
_PIN_NIGHT = dict(_PIN_DAY, **{"3168b2": ALA_TEAL_NIGHT, "2f63ab": ALA_TEAL_NIGHT, "2563eb": ALA_TEAL_NIGHT})
_KEEP = {"bcdcec", "c4e2f1", "acd4e9"}   # day water behind the map


def _turn(hexv, night):
    hexv = hexv.lower()
    if hexv in _KEEP:
        return None
    pin = (_PIN_NIGHT if night else _PIN_DAY).get(hexv)
    if pin:
        return pin
    r, g, b = (int(hexv[i:i + 2], 16) for i in (0, 2, 4))
    L, C, H = _oklch(r, g, b)
    if not (238 <= H <= 280) or C < 0.008:
        return None
    if L < 0.42:            # dark surfaces and ink: near-neutral with a hint of teal
        C2 = min(C, 0.022)
    else:                   # tints and light text: teal tint, same lightness
        C2 = min(C * 0.85, 0.11)
    return "#%02x%02x%02x" % _from_oklch(L, C2, _TEAL_H)


def _turn_css(css):
    out, pos = [], 0
    for m in re.finditer(r"([^{}]*)\{([^{}]*)\}", css):
        sel, body = m.group(1), m.group(2)
        night = "body.night" in sel
        def hx(mm):
            x = mm.group(1)
            full = "".join(c * 2 for c in x) if len(x) == 3 else x
            t = _turn(full, night)
            return t if t else mm.group(0)
        def rg(mm):
            full = "%02x%02x%02x" % tuple(int(v) for v in mm.group(1, 2, 3))
            t = _turn(full, night)
            if not t:
                return mm.group(0)
            return "rgba(%d, %d, %d, %s)" % (int(t[1:3], 16), int(t[3:5], 16), int(t[5:7], 16), mm.group(4))
        body = re.sub(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", hx, body)
        body = re.sub(r"rgba\(\s*(\d+),\s*(\d+),\s*(\d+),\s*([.\d]+)\s*\)", rg, body)
        out.append(css[pos:m.start()] + sel + "{" + body + "}")
        pos = m.end()
    out.append(css[pos:])
    return "".join(out)


