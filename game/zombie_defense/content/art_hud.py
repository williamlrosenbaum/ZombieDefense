"""Pixel art for the in-game HUD: framed plates, gauge frames, item sockets, wave pips,
the hurt vignette and the banner band. Same gunmetal-and-brass look as the menu windows,
but slimmer so it stays out of the way. Every image is built once and cached.

Sizes are in screen pixels and should be even (the art is painted at 1x and zoomed 2x)."""
from ..engine.pixels import PixelBuffer, shade, rgb
from ..engine.ui import _gradient_rows, _BAYER, _OUTLINE, _METAL, _BRASS

_cache = {}


def _cached(fn):
    def wrapper(*args):
        key = (fn.__name__,) + args
        if key not in _cache:
            _cache[key] = fn(*args)
        return _cache[key]
    wrapper.__name__ = fn.__name__
    return wrapper


@_cached
def plate(w, h, alpha=205):
    """A slim HUD window: black outline, a 1 px metal bevel, a brass hairline and brass studs."""
    W, H = w // 2, h // 2
    b = PixelBuffer(W, H)
    _gradient_rows(b, 2, 2, W - 4, H - 4, (30, 36, 72), (8, 10, 26), alpha)
    b.frame(0, 0, W, H, _OUTLINE)
    b.rect(1, 1, W - 2, 1, _METAL[0])               # lit top / left, shaded bottom / right
    b.rect(1, 1, 1, H - 2, _METAL[1])
    b.rect(1, H - 2, W - 2, 1, _METAL[2])
    b.rect(W - 2, 1, 1, H - 2, _METAL[2])
    b.rect(2, 2, W - 4, 1, _BRASS[2] + (200,))       # brass hairline inside the bevel
    b.rect(2, H - 3, W - 4, 1, _BRASS[3] + (200,))
    for cx, cy in ((0, 0), (W - 4, 0), (0, H - 4), (W - 4, H - 4)):     # corner studs
        b.rect(cx, cy, 4, 4, _OUTLINE)
        b.rect(cx + 1, cy + 1, 2, 2, _BRASS[1])
        b.set(cx + 1, cy + 1, _BRASS[0])
    return b.to_photo()


@_cached
def socket(w, h, lit=False):
    """A sunken box for an icon; `lit` adds a glowing brass rim (the selected weapon)."""
    W, H = w // 2, h // 2
    b = PixelBuffer(W, H)
    _gradient_rows(b, 1, 1, W - 2, H - 2, (6, 8, 18), (22, 26, 48), 235)
    b.rect(1, 1, W - 2, 1, (0, 0, 0, 255))           # inset: dark top / left, light bottom / right
    b.rect(1, 1, 1, H - 2, (0, 0, 0, 255))
    b.rect(1, H - 2, W - 2, 1, _METAL[2])
    b.rect(W - 2, 1, 1, H - 2, _METAL[2])
    if lit:
        b.frame(0, 0, W, H, _BRASS[0])
        b.frame(1, 1, W - 2, H - 2, _BRASS[2])
        for x in range(2, W - 2):                    # warm glow along the bottom
            for y in range(H - 5, H - 2):
                if _BAYER[((y & 3) << 2) | (x & 3)] < 6 + (y - (H - 5)) * 3:
                    b.set(x, y, (200, 140, 40, 120))
    else:
        b.frame(0, 0, W, H, _OUTLINE)
    return b.to_photo()


@_cached
def gauge_frame(w, h):
    """The housing of a gauge. The image is (w+8) x (h+8): draw it at (x-4, y-4)."""
    W, H = w // 2 + 4, h // 2 + 4
    b = PixelBuffer(W, H)
    b.frame(0, 0, W, H, _OUTLINE)
    b.rect(1, 1, W - 2, 1, _METAL[1])
    b.rect(1, 1, 1, H - 2, _METAL[1])
    b.rect(1, H - 2, W - 2, 1, _METAL[0])
    b.rect(W - 2, 1, 1, H - 2, _METAL[0])
    b.frame(2, 2, W - 4, H - 4, (0, 0, 0))
    return b.to_photo()


@_cached
def gauge_track(w, h, color):
    """The empty part of a gauge: a dark, dithered version of its colour."""
    r, g, bl, _ = rgb(color)
    top = (r // 6 + 6, g // 6 + 6, bl // 6 + 10)
    bot = (r // 4 + 10, g // 4 + 8, bl // 4 + 14)
    b = PixelBuffer(w // 2, h // 2)
    _gradient_rows(b, 0, 0, w // 2, h // 2, top, bot, 255)
    return b.to_photo()


@_cached
def gauge_glass(w, h, segments):
    """Drawn over the fill: notches that split it into `segments` parts, and a glassy shine."""
    W, H = w // 2, h // 2
    b = PixelBuffer(W, H)
    b.rect(0, 0, W, 1, (255, 255, 255, 70))
    if H > 3:
        b.rect(0, H - 1, W, 1, (0, 0, 0, 90))
    if segments and W // segments >= 3:
        for i in range(1, segments):
            x = int(round(i * W / segments))
            b.rect(x, 0, 1, H, (0, 0, 0, 150))
            b.set(x - 1, 0, (255, 255, 255, 60))
    return b.to_photo()


@_cached
def shield(on):
    """The armor icon (18 x 18): a blue shield, grey while you wear no armor."""
    b = PixelBuffer(9, 9)
    rows = ["#######", "#######", "#######", "#######", ".#####.", "..###..", "...#..."]
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == "#":
                b.set(x + 1, y + 1, "#5a9cf0" if x < 3 else "#35639c")
    b.rect(1, 1, 7, 1, "#c4dcfa")
    b.rect(4, 1, 1, 7, "#c4dcfa")
    b = b.outline(_OUTLINE)
    return (b if on else b.tinted("#30343c", 0.8)).to_photo()


@_cached
def pip(state, boss=False):
    """One wave marker (12 x 12): done (green), now (gold), next (dark). Boss waves are red
    diamonds."""
    b = PixelBuffer(6, 6)
    col = {"done": (110, 210, 90), "now": (255, 214, 90), "next": (44, 50, 80)}[state]
    if boss:
        col = {"done": (110, 210, 90), "now": (255, 110, 90), "next": (110, 36, 40)}[state]
        for y in range(6):
            half = 3 - abs(y - 2.5) + 0.5
            b.rect(int(3 - half), y, int(half * 2), 1, _OUTLINE)
        for y in range(1, 5):
            half = 2 - abs(y - 2.5) + 0.5
            b.rect(int(3 - half), y, int(half * 2), 1, col)
        b.set(2, 2, shade(col, 1.35))
        return b.to_photo()
    b.frame(0, 0, 6, 6, _OUTLINE)
    b.rect(1, 1, 4, 4, col)
    b.rect(1, 1, 3, 1, shade(col, 1.3))
    b.rect(1, 4, 4, 1, shade(col, 0.7))
    return b.to_photo()


@_cached
def vignette(strength, color=(200, 20, 20)):
    """A full-screen edge glow (the hurt flash), painted at quarter resolution with dithering."""
    W, H = 256, 192
    b = PixelBuffer(W, H)
    r, g, bl = color[:3]
    for y in range(H):
        dy = (y - H / 2) / (H / 2)
        for x in range(W):
            dx = (x - W / 2) / (W / 2)
            d = (dx * dx * 0.8 + dy * dy) ** 0.5
            t = (d - 0.8) / 0.45
            if t <= 0:
                continue
            t = min(1.0, t) ** 1.5
            t += (_BAYER[((y & 3) << 2) | (x & 3)] / 16.0 - 0.5) * 0.2
            a = int(max(0.0, min(1.0, t)) * strength)
            if a > 8:
                i = (y * W + x) * 4
                b.data[i:i + 4] = bytes((r, g, bl, a))
    return b.to_photo(4)


@_cached
def banner_band(w, h):
    """A dark band with brass rules behind the big wave banners; it fades out at both ends."""
    W, H = w // 2, h // 2
    b = PixelBuffer(W, H)
    for x in range(W):
        edge = min(x, W - 1 - x) / 40.0
        for y in range(H):
            fade = min(1.0, edge)
            if _BAYER[((y & 3) << 2) | (x & 3)] / 16.0 >= fade:
                continue
            if y in (0, H - 1):
                c = _OUTLINE + (220,)
            elif y in (1, H - 2):
                c = _BRASS[1] + (230,) if y == 1 else _BRASS[2] + (230,)
            else:
                c = (8, 10, 24, 175)
            b.set(x, y, c)
    return b.to_photo()
