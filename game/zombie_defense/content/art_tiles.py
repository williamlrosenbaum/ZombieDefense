"""Map art: ground, roads, decorations, the camp and the night lighting, per theme.

MapRenderer paints a whole map into one 512 x 384 PixelBuffer (1x scale) which
becomes a single background image, so the canvas only moves the actors.

The look is built in layers, the way a 16-bit artist would paint a map:
  1. ground: smooth noise picks a shade from a small palette, and an ordered
     (Bayer) dither blends neighbouring shades, like the SNES colour ramps
  2. roads: cobblestones (Meadow), rutted dirt (Forest) or cracked asphalt
     (Wasteland), with ragged worn edges where they meet the ground
  3. details: grass blades, pebbles, puddles, leaves, cracks, road markings
  4. decorations and the camp, each with a soft shadow cast by the moon
  5. lighting: a moonlit (or dawn) ambient colour, warm pools of light around
     the camp fire, lanterns and burning barrels, drifting cloud shade and a
     dark vignette around the screen edge
"""
import math
import random

from ..engine.pixels import PixelBuffer, rgb, shade, mix

T = 16  # tile size at 1x
ART_VERSION = 2         # bump when the map art changes: cached map images are rebuilt

BAYER4 = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5]


def ramp(*colors):
    return [rgb(c)[:3] for c in colors]


def pick(palette, t, x, y, spread=1.0):
    """Choose a palette shade for brightness t (0..1) with ordered dithering."""
    n = len(palette)
    b = BAYER4[((y & 3) << 2) | (x & 3)] / 16.0
    i = int(t * (n - 1) + 0.5 + (b - 0.47) * spread)
    return palette[0 if i < 0 else (n - 1 if i >= n else i)]


def dither_in(x, y, amount):
    """True for a dithered share `amount` (0..1) of pixels: soft edges between two textures."""
    return BAYER4[((y & 3) << 2) | (x & 3)] / 16.0 < amount


def noise_field(seed, w, h, layers):
    """Fractal value noise: [(cell size, weight), ...] -> list of w*h floats in 0..1."""
    out = [0.0] * (w * h)
    rng = random.Random(seed)
    for cell, weight in layers:
        gw, gh = w // cell + 3, h // cell + 3
        grid = [[rng.random() * weight for _ in range(gw)] for _ in range(gh)]
        xs = []
        for x in range(w):
            f = x / cell
            ix = int(f)
            t = f - ix
            xs.append((ix, t * t * (3 - 2 * t)))
        for y in range(h):
            f = y / cell
            iy = int(f)
            ty = f - iy
            ty = ty * ty * (3 - 2 * ty)
            r0, r1 = grid[iy], grid[iy + 1]
            base = y * w
            for x in range(w):
                ix, tx = xs[x]
                a = r0[ix] + (r0[ix + 1] - r0[ix]) * tx
                b = r1[ix] + (r1[ix + 1] - r1[ix]) * tx
                out[base + x] += a + (b - a) * ty
    lo, hi = min(out), max(out)
    span = (hi - lo) or 1.0
    return [(v - lo) / span for v in out]


def distance_field(mask, w, h, cap=8.0):
    """Approximate distance (px) from every pixel to the nearest pixel where mask is True."""
    d = [0.0 if m else cap for m in mask]
    diag = 1.41
    for y in range(h):
        row = y * w
        for x in range(w):
            i = row + x
            v = d[i]
            if v == 0.0:
                continue
            if x > 0 and d[i - 1] + 1 < v:
                v = d[i - 1] + 1
            if y > 0:
                j = i - w
                if d[j] + 1 < v:
                    v = d[j] + 1
                if x > 0 and d[j - 1] + diag < v:
                    v = d[j - 1] + diag
                if x < w - 1 and d[j + 1] + diag < v:
                    v = d[j + 1] + diag
            d[i] = v
    for y in range(h - 1, -1, -1):
        row = y * w
        for x in range(w - 1, -1, -1):
            i = row + x
            v = d[i]
            if v == 0.0:
                continue
            if x < w - 1 and d[i + 1] + 1 < v:
                v = d[i + 1] + 1
            if y < h - 1:
                j = i + w
                if d[j] + 1 < v:
                    v = d[j] + 1
                if x < w - 1 and d[j + 1] + diag < v:
                    v = d[j + 1] + diag
                if x > 0 and d[j - 1] + diag < v:
                    v = d[j - 1] + diag
            d[i] = v
    return d


# ---------------------------------------------------------------- sprite helpers
def canopy(buf, cx, cy, r, pal, rng, blobs=9):
    """A round tree crown lit from the top left. pal = [outline, dark, mid, light, highlight]."""
    buf.circle(cx, cy, r + 1, pal[0])
    buf.circle(cx, cy, r, pal[1])
    for _ in range(blobs):
        a = rng.uniform(0, math.tau)
        d = rng.uniform(0, r * 0.55)
        buf.circle(cx + math.cos(a) * d, cy + math.sin(a) * d, rng.uniform(r * 0.3, r * 0.45), pal[1])
    for _ in range(blobs):
        a = rng.uniform(math.pi * 0.9, math.pi * 1.9)          # upper-left half
        d = rng.uniform(0, r * 0.55)
        buf.circle(cx - 1 + math.cos(a) * d, cy - 1 + math.sin(a) * d,
                   rng.uniform(r * 0.25, r * 0.4), pal[2])
    for _ in range(blobs // 2 + 2):
        a = rng.uniform(math.pi * 1.05, math.pi * 1.75)
        d = rng.uniform(r * 0.2, r * 0.6)
        buf.circle(cx - 2 + math.cos(a) * d, cy - 2 + math.sin(a) * d,
                   rng.uniform(r * 0.14, r * 0.24), pal[3])
    for _ in range(blobs):
        a = rng.uniform(math.pi * 1.05, math.pi * 1.75)
        d = rng.uniform(r * 0.25, r * 0.75)
        buf.set(cx + math.cos(a) * d, cy + math.sin(a) * d, pal[4])


def star(cx, cy, r, inner, points, rot=0.0):
    pts = []
    for k in range(points * 2):
        a = rot + k * math.pi / points
        rr = r if k % 2 == 0 else r * inner
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    return pts


def shadow_of(buf, sprite, x, y, dx, dy, alpha):
    """Darken buf where sprite would land shifted by (dx, dy): a cast shadow."""
    sw, sh, sd = sprite.w, sprite.h, sprite.data
    col = (8, 10, 24, alpha)
    for yy in range(sh):
        for xx in range(sw):
            if sd[(yy * sw + xx) * 4 + 3] > 60:
                buf.set(x + xx + dx, y + yy + dy, col)


# ---------------------------------------------------------------- themes
class Theme:
    """Base class: ground, road, decoration art and lighting for one map style."""

    decor_weights = {}
    tall = ("tree", "pine", "oak", "deadtree")
    ambient = (0.6, 0.65, 0.9)          # light colour away from any lamp
    cloud = 0.16                        # how much drifting cloud shade varies the light
    fog = 0.0
    vignette = 0.38
    grass = ramp("#2a5a2a", "#3a7a34")
    grass_blades = 0.0
    dirt = ramp("#4e3a26", "#5e472e", "#6e5536", "#7e633f", "#8c7049")
    shadow_alpha = 95

    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.trail = getattr(self, "trail", None) or self.dirt

    # ground: n = broad noise, m = patch noise, f = fine noise (all 0..1)
    def ground(self, x, y, n, m, f):
        return pick(self.grass, n * 0.8 + f * 0.2, x, y)

    def road(self, x, y, n, m, f, din):
        return pick(self.dirt, n, x, y)

    def edge(self, x, y, base, dout):
        """Ground pixel close to the road: worn, trodden earth."""
        t = 0.35 + 0.45 * (dout / 3.0)
        return tuple(int(c * t + d * (1 - t)) for c, d in zip(base, self.dirt[1]))

    def details(self, r):
        """Extra marks painted after the ground (r is the MapRenderer)."""

    def decor(self, kind, rng):
        raise NotImplementedError


class MeadowTheme(Theme):
    """Night one: an abandoned farm field under the moon, an old cobbled lane."""

    decor_weights = {"tree": 3, "bush": 4, "rock": 2, "flowers": 5, "tuft": 6, "haybale": 1,
                     "stump": 1, "fence": 2}
    ambient = (0.56, 0.63, 0.9)
    cloud = 0.2
    grass = ramp("#1f4626", "#275a2c", "#2f6a31", "#387a36", "#43893c", "#519a44", "#60aa4c")
    dry = ramp("#3e5a2a", "#4a6430", "#566c36", "#62743c")
    grass_blades = 0.07
    stone = ramp("#4a4844", "#5a5752", "#6c6862", "#7e7a72", "#908b82", "#a49e92")
    mortar = (40, 42, 36)
    moss = (50, 78, 40)

    def ground(self, x, y, n, m, f):
        if m > 0.74 and dither_in(x, y, (m - 0.74) * 6):
            return pick(self.dry, (m - 0.74) * 3 + f * 0.4 - 0.1, x, y)
        return pick(self.grass, n * 0.75 + f * 0.25 + (0.12 if m < 0.25 else 0.0), x, y)

    def road(self, x, y, n, m, f, din):
        return None             # cobbles are painted by MapRenderer.cobbles

    def decor(self, kind, rng):
        if kind == "tree":
            buf = PixelBuffer(36, 36)
            canopy(buf, 18, 18, 14, ["#0e2a14", "#1d4a22", "#2c6a2c", "#468a3a", "#7ab85a"], rng)
            return buf, True, 1
        if kind == "bush":
            buf = PixelBuffer(16, 14)
            canopy(buf, 8, 7, 5.5, ["#10301a", "#1f5226", "#2e6e2e", "#4a9040", "#80c060"], rng, 5)
            if rng.random() < 0.45:
                for _ in range(4):
                    buf.set(rng.randint(4, 11), rng.randint(3, 10), "#d03838")
            return buf, False, 0
        if kind == "rock":
            buf = PixelBuffer(16, 13)
            buf.ellipse(8, 7, 7, 5, "#2e2e34")
            buf.ellipse(8, 6.5, 6, 4.2, "#5c5c64")
            buf.ellipse(7, 5.5, 4.5, 3, "#7a7a82")
            buf.ellipse(6, 4.5, 2.2, 1.3, "#a4a4aa")
            buf.set(10, 8, "#46464c")
            buf.set(11, 7, "#46464c")
            return buf, True, 0
        if kind == "flowers":
            buf = PixelBuffer(12, 12)
            col = rng.choice(["#f0e040", "#f070b0", "#ffffff", "#b080f0", "#70c0ff"])
            for _ in range(6):
                x, y = rng.randint(1, 10), rng.randint(1, 9)
                buf.set(x, y + 1, "#1f5a22")
                buf.set(x, y, col)
                buf.set(x + 1, y, shade(col, 0.8))
            return buf, False, 0
        if kind == "haybale":
            buf = PixelBuffer(16, 16)
            buf.circle(8, 8, 7, "#5a4418")
            buf.circle(8, 8, 6, "#b08a3a")
            buf.ring(8, 8, 4.5, "#8e6c28")
            buf.ring(8, 8, 2.5, "#8e6c28")
            buf.circle(6, 6, 1.5, "#d8b860")
            return buf, True, 0
        if kind == "stump":
            buf = PixelBuffer(14, 14)
            buf.circle(7, 7, 5.5, "#3a2614")
            buf.circle(7, 7, 4.5, "#9a7448")
            buf.ring(7, 7, 3, "#7a5634")
            buf.set(7, 7, "#7a5634")
            for a in (0.4, 2.2, 4.0):
                buf.line(7 + math.cos(a) * 5, 7 + math.sin(a) * 5,
                         7 + math.cos(a) * 7, 7 + math.sin(a) * 7, "#4a3018")
            return buf, True, 0
        if kind == "fence":
            buf = PixelBuffer(24, 10)
            buf.rect(1, 3, 22, 2, "#6a4a2a")
            buf.rect(1, 3, 22, 1, "#8e6a40")
            buf.rect(1, 7, 14, 2, "#6a4a2a")             # the lower rail is broken
            for px in (2, 11, 20):
                buf.rect(px, 1, 3, 8, "#4a3018")
                buf.rect(px, 1, 3, 1, "#9a7448")
            return buf, False, 0
        buf = PixelBuffer(10, 8)                            # grass tuft
        for i in range(5):
            x = 2 + i * 1.5
            top = rng.randint(1, 4)
            buf.line(x, 7, x + rng.uniform(-1.5, 1.5), top, "#2e7a2a")
            buf.set(x, top, "#6ab850")
        return buf, False, 0


class ForestTheme(Theme):
    """Night two: deep woods, mist between the trees, a muddy logging track."""

    decor_weights = {"pine": 6, "oak": 3, "bush": 3, "log": 1, "mushroom": 3, "fern": 4,
                     "stump": 1, "rock": 1}
    ambient = (0.46, 0.56, 0.66)
    cloud = 0.12
    fog = 0.16
    vignette = 0.45
    grass = ramp("#12301c", "#183c22", "#1f4828", "#26552e", "#2e6234", "#38703a")
    litter = ramp("#20261a", "#2a2c1e", "#363222", "#423a28")
    grass_blades = 0.06
    dirt = ramp("#5a4630", "#6a5438", "#7a6242", "#8a704c", "#9a7e56", "#a88c62")
    trail = ramp("#3a2818", "#48331f", "#563d26", "#64482d", "#725335")

    def ground(self, x, y, n, m, f):
        if m > 0.72 and dither_in(x, y, (m - 0.72) * 5):
            return pick(self.litter, (m - 0.72) * 2.5 + f * 0.5 - 0.1, x, y)
        return pick(self.grass, n * 0.7 + f * 0.3 - (0.1 if m < 0.22 else 0.0), x, y)

    def road(self, x, y, n, m, f, din):
        return pick(self.dirt, n * 0.5 + f * 0.35 + 0.1 - (0.3 if din < 1.5 else 0.0), x, y)

    def details(self, r):
        rng = random.Random(r.map.d.seed + 5)
        buf = r.buf
        # wheel ruts along the logging track, and puddles in them
        for path in r.map.d.paths:
            pts = [((c + 0.5) * T, (rr + 0.5) * T) for c, rr in path]
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                horiz = abs(x1 - x0) > abs(y1 - y0)
                for off in (-4, 3):
                    ox, oy = (0, off) if horiz else (off, 0)
                    steps = int(max(abs(x1 - x0), abs(y1 - y0)))
                    for s in range(steps + 1):
                        x = int(x0 + (x1 - x0) * s / max(1, steps) + ox)
                        y = int(y0 + (y1 - y0) * s / max(1, steps) + oy)
                        if r.is_road(x, y) and r.fine[y * r.w + x] > 0.38:
                            buf.set(x, y, (50, 36, 22, 80))
                            if horiz:
                                buf.set(x, y + 1, (50, 36, 22, 45))
                            else:
                                buf.set(x + 1, y, (50, 36, 22, 45))
        for _ in range(9):
            x, y = r.random_road_pixel(rng, inset=4)
            if x is None:
                continue
            rx, ry = rng.uniform(2.5, 5), rng.uniform(1.6, 3)
            buf.ellipse(x, y, rx + 1, ry + 1, (40, 30, 20, 200))
            buf.ellipse(x, y, rx, ry, (52, 70, 86, 255))
            buf.line(x - rx + 1.5, y - ry * 0.4, x - 0.5, y - ry * 0.4, (130, 160, 180, 220))
        # fallen leaves everywhere, thicker in the leaf litter
        for _ in range(int(r.w * r.h * 0.006)):
            x, y = rng.randrange(r.w), rng.randrange(r.h)
            buf.set(x, y, rng.choice([(150, 70, 30), (170, 110, 40), (120, 50, 30), (160, 140, 60)]))

    def decor(self, kind, rng):
        if kind == "pine":
            buf = PixelBuffer(36, 36)
            rot = rng.uniform(0, 1)
            layers = ((15, "#06160c"), (14, "#0f2a16"), (11, "#17391e"), (8, "#21492a"),
                      (5, "#2c5a32"))
            for i, (rad, col) in enumerate(layers):
                off = -i * 0.6
                buf.polygon(star(18 + off, 18 + off, rad, 0.62, 9, rot + i * 0.2), col)
            for _ in range(8):
                a = rng.uniform(math.pi * 1.0, math.pi * 1.8)
                d = rng.uniform(3, 11)
                buf.set(17 + math.cos(a) * d, 17 + math.sin(a) * d, "#4a7a4a")
            buf.circle(16, 16, 1.3, "#3e2a16")
            return buf, True, 1
        if kind == "oak":
            buf = PixelBuffer(36, 36)
            canopy(buf, 18, 18, 14.5, ["#081a0c", "#173a1c", "#245024", "#356a30", "#5a8e48"], rng, 11)
            return buf, True, 1
        if kind == "bush":
            buf = PixelBuffer(16, 14)
            canopy(buf, 8, 7, 5.5, ["#081a0c", "#173c1c", "#235226", "#3a7036", "#5a9050"], rng, 5)
            return buf, False, 0
        if kind == "log":
            buf = PixelBuffer(30, 12)
            buf.rect(2, 2, 25, 8, "#24160c")
            buf.rect(3, 3, 23, 6, "#5a3c22")
            buf.rect(3, 3, 23, 2, "#7a5632")
            for x in range(5, 24, 5):
                buf.set(x, 6, "#3a2614")
            buf.ellipse(26, 6, 3, 4, "#24160c")
            buf.ellipse(26, 6, 2.2, 3.2, "#b08a5a")
            buf.ring(26, 6, 1.6, "#8a6a40")
            buf.rect(8, 2, 4, 2, "#3a6a30")                 # moss
            return buf, True, 0
        if kind == "mushroom":
            buf = PixelBuffer(12, 12)
            for _ in range(3):
                x, y = rng.randint(2, 9), rng.randint(2, 9)
                buf.circle(x, y + 1, 1.8, "#e8dcc0")
                buf.circle(x, y, 2, "#a02218")
                buf.circle(x - 0.5, y - 0.5, 1.3, "#d83a2a")
                buf.set(x - 1, y - 1, "#ffffff")
                buf.set(x + 1, y, "#ffe8d0")
            return buf, False, 0
        if kind == "stump":
            buf = PixelBuffer(14, 14)
            buf.circle(7, 7, 5.5, "#24160c")
            buf.circle(7, 7, 4.5, "#8a6a42")
            buf.ring(7, 7, 3, "#6a4c2c")
            buf.rect(3, 3, 3, 2, "#3a6a30")
            return buf, True, 0
        if kind == "rock":
            buf = PixelBuffer(16, 13)
            buf.ellipse(8, 7, 7, 5, "#1c1e22")
            buf.ellipse(8, 6.5, 6, 4.2, "#4a4e52")
            buf.ellipse(7, 5.5, 4.5, 3, "#62666a")
            buf.ellipse(8, 3.5, 4, 1.6, "#3a6a30")             # moss cap
            return buf, True, 0
        buf = PixelBuffer(16, 16)                           # fern
        for k in range(6):
            a = k * math.tau / 6 + rng.random() * 0.5
            ex, ey = 8 + math.cos(a) * 7, 8 + math.sin(a) * 7
            buf.line(8, 8, ex, ey, "#1f5226")
            for s in range(1, 6):
                px, py = 8 + math.cos(a) * s * 1.3, 8 + math.sin(a) * s * 1.3
                buf.set(px + math.cos(a + 1.4) * 1.5, py + math.sin(a + 1.4) * 1.5, "#3a7a36")
                buf.set(px + math.cos(a - 1.4) * 1.5, py + math.sin(a - 1.4) * 1.5, "#3a7a36")
        return buf, False, 0


class WastelandTheme(Theme):
    """The last day: a red dawn over a dead highway junction and burning barrels."""

    decor_weights = {"deadtree": 3, "rock": 3, "car": 1, "barrel": 2, "bones": 3, "tuft": 4,
                     "crack": 4, "firebarrel": 1, "tire": 2}
    ambient = (0.92, 0.66, 0.58)
    cloud = 0.14
    vignette = 0.42
    shadow_alpha = 110
    grass = ramp("#6a5434", "#7a623c", "#8a7046", "#987e50", "#a68c5a", "#b49a66", "#c0a872")
    baked = ramp("#6a5434", "#745c3a", "#7e6440")
    dirt = ramp("#1e1e22", "#26262a", "#2e2e33", "#36363b", "#3f3f44", "#48484e")
    trail = ramp("#4e3c28", "#5a4630", "#665038", "#725a40")

    def ground(self, x, y, n, m, f):
        if m > 0.72 and dither_in(x, y, (m - 0.72) * 5):
            return pick(self.baked, (m - 0.72) * 3 + f * 0.4 - 0.1, x, y)
        return pick(self.grass, n * 0.7 + f * 0.3, x, y)

    def road(self, x, y, n, m, f, din):
        if din < 2.2 and m > 0.62 and f > 0.55:            # sand blown over the edge
            return pick(self.grass, 0.55 + f * 0.3, x, y)
        return pick(self.dirt, n * 0.35 + f * 0.55 + 0.05 - (0.2 if din < 1.2 else 0.0), x, y)

    def edge(self, x, y, base, dout):
        t = 0.55 + 0.45 * (dout / 3.0)
        dark = (70, 58, 40)
        return tuple(int(c * t + d * (1 - t)) for c, d in zip(base, dark))

    def details(self, r):
        rng = random.Random(r.map.d.seed + 9)
        buf = r.buf
        # faded centre line along the main routes
        for path in r.map.d.paths:
            pts = [((c + 0.5) * T, (rr + 0.5) * T) for c, rr in path]
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                steps = int(max(abs(x1 - x0), abs(y1 - y0)))
                for s in range(6, steps - 5):
                    if (s // 5) % 2:
                        continue
                    x = int(x0 + (x1 - x0) * s / steps)
                    y = int(y0 + (y1 - y0) * s / steps)
                    if r.is_road(x, y) and rng.random() < 0.8:
                        buf.set(x, y, (196, 160, 52, 230))
        # cracks and potholes in the asphalt
        for _ in range(26):
            x, y = r.random_road_pixel(rng, inset=2)
            if x is None:
                continue
            for _ in range(rng.randint(5, 12)):
                nx, ny = x + rng.randint(-2, 2), y + rng.randint(-2, 2)
                if r.is_road(nx, ny):
                    buf.line(x, y, nx, ny, (16, 16, 18))
                x, y = nx, ny
        for _ in range(6):
            x, y = r.random_road_pixel(rng, inset=4)
            if x is None:
                continue
            rad = rng.uniform(2, 3.5)
            buf.ellipse(x, y, rad + 1, rad * 0.8 + 1, (70, 70, 74))
            buf.ellipse(x, y, rad, rad * 0.8, (14, 14, 16))
        # cracked earth in the baked patches
        for _ in range(70):
            x, y = rng.randrange(r.w), rng.randrange(r.h)
            if r.is_road(x, y):
                continue
            for _ in range(6):
                nx, ny = x + rng.randint(-3, 3), y + rng.randint(-3, 3)
                buf.line(x, y, nx, ny, (66, 50, 32, 200))
                x, y = nx, ny

    def decor(self, kind, rng):
        if kind == "deadtree":
            buf = PixelBuffer(32, 32)
            for k in range(6):
                a = k * math.tau / 6 + rng.uniform(-0.3, 0.3)
                ln = rng.uniform(8, 13)
                ex, ey = 16 + math.cos(a) * ln, 16 + math.sin(a) * ln
                buf.line(16, 16, ex, ey, "#2a1c12", 3)
                buf.line(16, 16, ex, ey, "#5a4430", 1)
                for _ in range(2):
                    bx = ex + rng.uniform(-4, 4)
                    by = ey + rng.uniform(-4, 4)
                    buf.line(ex, ey, bx, by, "#3e2c1c")
            buf.circle(16, 16, 3.5, "#2a1c12")
            buf.circle(15.5, 15.5, 2.3, "#6a5038")
            return buf, True, 1
        if kind == "rock":
            buf = PixelBuffer(16, 13)
            buf.ellipse(8, 7, 7, 5, "#3a2e22")
            buf.ellipse(8, 6.5, 6, 4.2, "#7a6a54")
            buf.ellipse(7, 5.5, 4.5, 3, "#94846c")
            buf.ellipse(6, 4.5, 2, 1.2, "#bcac90")
            return buf, True, 0
        if kind == "car":
            buf = PixelBuffer(36, 20)
            body = rng.choice(["#7a3a26", "#4a5a6a", "#6a6a4a"])
            buf.rect(1, 2, 32, 15, "#1a1410")
            buf.rect(2, 3, 30, 13, body)
            buf.rect(2, 3, 30, 2, shade(body, 1.3))
            buf.rect(2, 14, 30, 2, shade(body, 0.6))
            buf.speckle(2, 3, 30, 13, ["#8a4a24", "#5a2a18", "#3a2a20"], 0.25, rng)   # rust
            buf.rect(11, 4, 12, 11, "#20242a")                 # windows
            buf.rect(12, 5, 4, 9, "#3a4a5a")
            buf.rect(19, 5, 3, 9, "#3a4a5a")
            buf.rect(16, 5, 3, 9, shade(body, 0.85))           # roof
            buf.line(13, 6, 15, 9, "#8aa0b0")                  # cracked glass glint
            for x in (4, 26):
                buf.rect(x, 0, 6, 3, "#101010")
                buf.rect(x, 16, 6, 3, "#101010")
            return buf, True, 0
        if kind in ("barrel", "firebarrel"):
            buf = PixelBuffer(14, 14)
            toxic = kind == "barrel" and rng.random() < 0.5
            body = "#c8a020" if toxic else "#5a6a44"
            if kind == "firebarrel":
                body = "#6a3a26"
            buf.circle(7, 7, 6, "#1a1612")
            buf.circle(7, 7, 5.2, body)
            buf.circle(6, 6, 3.6, shade(body, 1.2))
            buf.ring(7, 7, 3.6, shade(body, 0.6))
            if toxic:
                buf.circle(7, 7, 1.6, "#1a1612")
                buf.set(7, 5, "#1a1612")
            if kind == "firebarrel":
                buf.circle(7, 7, 3.4, "#2a1008")
                buf.circle(7, 7, 2.6, "#e06018")
                buf.circle(6.5, 6.5, 1.6, "#ffb030")
                buf.set(6, 6, "#fff0a0")
            return buf, True, 0
        if kind == "tire":
            buf = PixelBuffer(12, 12)
            buf.circle(6, 6, 5, "#141414")
            buf.circle(6, 6, 2.3, (0, 0, 0, 0))
            buf.ring(6, 6, 5, "#2e2e2e")
            for a in range(8):
                ang = a * math.tau / 8
                buf.set(6 + math.cos(ang) * 4, 6 + math.sin(ang) * 4, "#3a3a3a")
            out = PixelBuffer(12, 12)
            for yy in range(12):                # punch the hole through
                for xx in range(12):
                    if math.hypot(xx + 0.5 - 6, yy + 0.5 - 6) > 2.2:
                        out.set(xx, yy, buf.get(xx, yy))
            return out, False, 0
        if kind == "bones":
            buf = PixelBuffer(14, 10)
            buf.circle(4, 4, 2.7, "#5a5448")
            buf.circle(4, 4, 2.3, "#e8e2d0")
            buf.set(3, 4, "#202020")
            buf.set(5, 4, "#202020")
            buf.line(8, 6, 13, 8, "#d8d2be")
            buf.line(8, 8, 12, 5, "#d8d2be")
            buf.set(13, 8, "#f0ead8")
            return buf, False, 0
        if kind == "crack":
            buf = PixelBuffer(16, 16)
            x, y = 8, 8
            for _ in range(8):
                nx, ny = x + rng.randint(-3, 3), y + rng.randint(-3, 3)
                buf.line(x, y, nx, ny, "#5a462c")
                x, y = nx, ny
            return buf, False, 0
        buf = PixelBuffer(10, 8)                            # dry tuft
        for i in range(5):
            x = 2 + i * 1.5
            top = rng.randint(1, 4)
            buf.line(x, 7, x + rng.uniform(-1.5, 1.5), top, "#9a8448")
            buf.set(x, top, "#d8c078")
        return buf, False, 0


THEMES = {"meadow": MeadowTheme, "forest": ForestTheme, "wasteland": WastelandTheme}
LIGHT_DECOR = {"firebarrel": (46, (1.25, 0.62, 0.25))}


# ---------------------------------------------------------------- cover walls
def cover_wall(theme, seed):
    """One tile of cover: stacked sandbags (or a concrete barrier in the wasteland)."""
    rng = random.Random(seed)
    buf = PixelBuffer(T + 3, T + 3)
    if theme == "wasteland":
        buf.rect(1, 1, T, T, "#3a3a38")
        buf.rect(2, 2, T - 2, T - 2, "#8e8e86")
        buf.rect(2, 2, T - 2, 3, "#b4b4aa")
        buf.rect(2, T - 3, T - 2, 2, "#6a6a64")
        buf.speckle(2, 5, T - 2, T - 8, ["#808078", "#9c9c92", "#74746c"], 0.3, rng)
        for x in range(3, T - 1, 4):                       # hazard stripes
            buf.line(x, 7, x + 2, 9, "#d0a030")
        buf.set(rng.randint(4, 12), rng.randint(10, 13), "#4a4a46")
        return buf
    sand, light, dark = ("#9a8a5a", "#c8b680", "#4e4228") if theme == "meadow" else \
        ("#847650", "#ab9a66", "#3e3420")
    for row, y in enumerate((1, 6, 11)):
        off = 4 if row % 2 else 0
        for x in range(-4 + off, T, 8):
            buf.ellipse(x + 5, y + 3, 4.5, 3.1, dark)
            buf.ellipse(x + 5, y + 2.6, 3.7, 2.3, sand)
            buf.rect(x + 3, y + 1, 4, 1, light)
            buf.set(x + 5, y + 4, shade(sand, 0.8))
    return buf


# ---------------------------------------------------------------- camp props
def tent(color="#d8c060"):
    """A ridge tent seen from above, flap tied open on a bedroll you slept in."""
    buf = PixelBuffer(32, 28)
    light, mid, dark = shade(color, 1.05), rgb(color), shade(color, 0.62)
    buf.rect(1, 1, 30, 25, shade(color, 0.35))
    buf.rect(2, 2, 14, 23, light)
    buf.rect(16, 2, 14, 23, dark)
    for x in range(4, 15, 3):
        buf.line(x, 3, x, 23, shade(color, 0.92))
    for x in range(18, 29, 3):
        buf.line(x, 3, x, 23, shade(color, 0.55))
    buf.rect(15, 1, 2, 25, shade(color, 0.4))              # ridge pole
    buf.polygon([(10, 25), (16, 15), (22, 25)], "#241810")  # open flap
    buf.rect(13, 21, 6, 4, "#3a5a8a")                      # bedroll
    buf.rect(13, 21, 6, 1, "#6a8aba")
    buf.polygon([(10, 25), (16, 15), (12, 25)], mid)        # folded-back flap
    for x, y in ((0, 0), (31, 0), (0, 27), (31, 27)):
        buf.line(x, y, 16, 13, (60, 50, 30, 110))           # guy ropes
    return buf.outline((30, 22, 12, 255))


def lantern():
    buf = PixelBuffer(6, 7)
    buf.rect(1, 1, 4, 5, "#2a2018")
    buf.rect(2, 2, 2, 3, "#ffd060")
    buf.set(2, 2, "#fff4c0")
    buf.rect(2, 0, 2, 1, "#5a4a3a")
    return buf


def crate(ammo=False):
    buf = PixelBuffer(15, 15)
    base = "#3c5a28" if ammo else "#8a5a2e"
    buf.rect(0, 0, 15, 15, shade(base, 0.45))
    buf.rect(1, 1, 13, 13, base)
    buf.rect(1, 1, 13, 2, shade(base, 1.3))
    buf.rect(1, 12, 13, 2, shade(base, 0.75))
    buf.rect(1, 6, 13, 1, shade(base, 0.7))
    if ammo:
        buf.rect(4, 8, 7, 2, "#e0c030")
        buf.rect(4, 3, 7, 2, "#e0c030")
    else:
        buf.line(2, 2, 12, 12, shade(base, 0.75))
    return buf


def log_seat(vertical=False):
    buf = PixelBuffer(15, 6)
    buf.rect(0, 0, 15, 6, "#2e1c0e")
    buf.rect(0, 1, 14, 4, "#5a3a1e")
    buf.rect(0, 1, 14, 2, "#7a5430")
    buf.ellipse(13.5, 3, 1.6, 2.6, "#b08a5a")
    if vertical:
        out = PixelBuffer(6, 15)
        for y in range(15):
            for x in range(6):
                out.set(x, y, buf.get(y, x))
        return out
    return buf


def sandbag():
    img = PixelBuffer(8, 7)
    img.ellipse(4, 3.6, 3.8, 3.1, "#4a3e22")
    img.ellipse(3.8, 3.1, 3, 2.3, "#a89660")
    img.rect(2, 2, 3, 1, "#cab886")
    return img


# ---------------------------------------------------------------- renderer
class MapRenderer:
    """Paints the full background for a GameMap."""

    def __init__(self, game_map):
        self.map = game_map
        self.theme = THEMES[game_map.d.theme](game_map.d.seed)
        self.w, self.h = game_map.cols * T, game_map.rows * T
        self.buf = None
        self.lights = []

    # ------------------------------------------------------------ queries
    def is_road(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h and self.road_mask[int(y) * self.w + int(x)]

    def random_road_pixel(self, rng, inset=3):
        for _ in range(60):
            c, r = rng.choice(self.road_tiles)
            x, y = c * T + rng.randint(inset, T - 1 - inset), r * T + rng.randint(inset, T - 1 - inset)
            if self.din[y * self.w + x] >= inset:
                return x, y
        return None, None

    # ------------------------------------------------------------ main
    def render(self):
        gm, th = self.map, self.theme
        W, H = self.w, self.h
        seed = gm.d.seed
        self.buf = buf = PixelBuffer(W, H)
        road_tiles = gm.path_tiles - gm.trail_tiles
        self.road_tiles = sorted(t for t in road_tiles if gm.in_bounds(*t))
        self.road_mask = mask = [False] * (W * H)
        trail = [False] * (W * H)
        for (c, r) in gm.path_tiles:
            if not gm.in_bounds(c, r):
                continue
            target = trail if (c, r) in gm.trail_tiles else mask
            for y in range(r * T, r * T + T):
                row = y * W
                for x in range(c * T, c * T + T):
                    target[row + x] = True
        self.dout = dout = distance_field(mask, W, H, 6.0)
        self.din = din = distance_field([not m for m in mask], W, H, 8.0)
        n = noise_field(seed, W, H, ((64, 0.5), (24, 0.32), (9, 0.18)))
        m = noise_field(seed + 1, W, H, ((48, 0.62), (16, 0.38)))
        f = noise_field(seed + 2, W, H, ((5, 0.6), (2, 0.4)))
        self.noise, self.fine = n, f
        jitter = random.Random(seed + 3)
        data = buf.data
        cobbles = self._cobble_points(seed) if gm.d.theme == "meadow" else None
        for y in range(H):
            row = y * W
            for x in range(W):
                i = row + x
                if mask[i]:
                    col = None if cobbles else th.road(x, y, n[i], m[i], f[i], din[i])
                    if col is None:
                        col = self._cobble(x, y, cobbles, din[i], f[i])
                elif trail[i]:
                    # the tunnel's trail: an old dirt track half grown over
                    if f[i] > 0.48 or m[i] > 0.6:
                        col = pick(th.trail, f[i] * 0.6 + 0.1, x, y)
                    else:
                        col = th.ground(x, y, n[i] * 0.6, m[i], f[i])
                else:
                    col = th.ground(x, y, n[i], m[i], f[i])
                    d = dout[i]
                    if d < 3.2 + jitter.random() * 0.6 - 0.3:
                        col = th.edge(x, y, col, d)
                j = i * 4
                data[j] = col[0]
                data[j + 1] = col[1]
                data[j + 2] = col[2]
                data[j + 3] = 255
        self._grass_blades(seed)
        th.details(self)
        self._camp_ground(random.Random(seed + 4))
        sa = th.shadow_alpha
        for (c, r) in sorted(gm.wall_tiles):
            img = cover_wall(gm.d.theme, c * 7 + r)
            shadow_of(buf, img, c * T - 1, r * T - 1, 3, 3, sa)
        for (c, r) in sorted(gm.wall_tiles):
            buf.blit(cover_wall(gm.d.theme, c * 7 + r), c * T - 1, r * T - 1)
        # small decorations, camp, then tall decorations (tree crowns) on top
        tall = []
        for kind, c, r in gm.decor:
            img, _solid, layer = th.decor(kind, random.Random(c * 131 + r * 17 + seed))
            x = c * T + T // 2 - img.w // 2
            y = r * T + T // 2 - img.h // 2
            if kind in LIGHT_DECOR:
                rad, color = LIGHT_DECOR[kind]
                self.lights.append((c * T + T / 2, r * T + T / 2, rad, color))
            if layer:
                tall.append((img, x, y))
            else:
                shadow_of(buf, img, x, y, 2, 2, sa - 25)
                buf.blit(img, x, y)
        self._camp_props()
        for img, x, y in tall:
            shadow_of(buf, img, x, y, 5, 5, sa)
        for img, x, y in tall:
            buf.blit(img, x, y)
        self._light(seed)
        return buf

    # ------------------------------------------------------------ cobblestones
    CELL = 6

    def _cobble_points(self, seed):
        rng = random.Random(seed + 77)
        cw, ch = self.w // self.CELL + 3, self.h // self.CELL + 3
        return [[(i * self.CELL + rng.uniform(0.8, self.CELL - 0.8),
                  j * self.CELL + rng.uniform(0.8, self.CELL - 0.8),
                  rng.uniform(0.25, 0.75)) for i in range(cw)] for j in range(ch)]

    def _cobble(self, x, y, pts, din, fine):
        th = self.theme
        ci, cj = x // self.CELL, y // self.CELL
        d1 = d2 = 1e9
        best = None
        for jj in (cj - 1, cj, cj + 1):
            if jj < 0:
                continue
            row = pts[jj]
            for ii in (ci - 1, ci, ci + 1):
                if ii < 0:
                    continue
                px, py, s = row[ii]
                d = (px - x - 0.5) ** 2 + (py - y - 0.5) ** 2
                if d < d1:
                    d2, d1, best = d1, d, (px, py, s)
                elif d < d2:
                    d2 = d
        gap = math.sqrt(d2) - math.sqrt(d1)
        if gap < 1.0:
            return th.moss if din < 2.5 and fine > 0.4 else th.mortar
        px, py, s = best
        t = s - ((x + 0.5 - px) + (y + 0.5 - py)) * 0.09        # lit from the top left
        if gap < 1.9:
            t -= 0.18
        if din < 1.5:
            t -= 0.2                                         # worn, sunken edge stones
        return pick(th.stone, t + (fine - 0.5) * 0.2, x, y, 0.8)

    # ------------------------------------------------------------ details
    def _grass_blades(self, seed):
        th = self.theme
        if not th.grass_blades:
            return
        rng = random.Random(seed + 11)
        buf, W, H = self.buf, self.w, self.h
        pal = th.grass
        for _ in range(int(W * H * th.grass_blades)):
            x, y = rng.randrange(W), rng.randrange(2, H)
            i = y * W + x
            if self.road_mask[i] or self.dout[i] < 3 or self.noise[i] < 0.15:
                continue
            base = buf.get(x, y)[:3]
            top = pal[min(len(pal) - 1, int(self.noise[i] * (len(pal) - 1)) + 2)]
            hgt = rng.randint(1, 3)
            for k in range(hgt):
                buf.set(x, y - k, mix(base, top, 0.5 + 0.5 * k / max(1, hgt - 1)))
            buf.set(x, y + 1, shade(base, 0.72))

    def _camp_ground(self, rng):
        gm, th = self.map, self.theme
        cx, cy = gm.camp_px[0] / 2, gm.camp_px[1] / 2
        dirt = th.dirt if gm.d.theme != "wasteland" else ramp("#4e3c28", "#5e4a32", "#6e583c",
                                                              "#7e6646", "#8c7450")
        radius = 58
        W = self.w
        for y in range(int(cy - radius), int(cy + radius)):
            for x in range(int(cx - radius), int(cx + radius)):
                if not (0 <= x < W and 0 <= y < self.h):
                    continue
                i = y * W + x
                if self.road_mask[i]:
                    continue
                d = math.hypot(x - cx, y - cy) / radius
                edge = 0.82 + (self.noise[i] - 0.5) * 0.35
                if d < edge or (d < 1 and rng.random() > (d - edge) / (1 - edge) * 1.6):
                    t = 0.55 + (self.noise[i] - 0.5) * 0.6 + rng.uniform(-0.15, 0.15) - d * 0.2
                    self.buf.set(x, y, pick(dirt, t, x, y))
        # trampled footprints
        for _ in range(40):
            a, d = rng.uniform(0, math.tau), rng.uniform(10, 44)
            self.buf.set(cx + math.cos(a) * d, cy + math.sin(a) * d, (0, 0, 0, 50))
        # fire pit: ring of stones, ash and charred logs
        buf = self.buf
        buf.ellipse(cx + 1, cy + 1, 9, 8, (0, 0, 0, 90))
        buf.ellipse(cx, cy, 6.5, 5.5, "#1e1814")
        buf.ellipse(cx, cy, 4.5, 3.8, "#3a3430")
        buf.line(cx - 4, cy - 1, cx + 3, cy + 2, "#2a1a10", 2)
        buf.line(cx - 3, cy + 2, cx + 4, cy - 2, "#2a1a10", 2)
        for k in range(11):
            a = k * math.tau / 11
            sx, sy = cx + math.cos(a) * 7.5, cy + math.sin(a) * 6.5
            buf.circle(sx, sy, 2, "#3e3e44")
            buf.circle(sx - 0.4, sy - 0.4, 1.4, "#7a7a82")
            buf.set(int(sx - 1), int(sy - 1), "#a8a8ae")
        self.lights.append((cx, cy, 104, (1.45, 0.78, 0.34)))

    def _camp_props(self):
        buf = self.buf
        sa = self.theme.shadow_alpha
        for kind, x, y in self.map.camp_props:
            if kind == "tent":
                img = tent()
            elif kind == "tent2":
                img = tent("#a8b868")
            elif kind == "crate":
                img = crate()
            elif kind == "ammo":
                img = crate(ammo=True)
            elif kind == "logh":
                img = log_seat()
            elif kind == "logv":
                img = log_seat(vertical=True)
            elif kind == "sandbag":
                img = sandbag()
            else:
                continue
            px, py = int(x / 2 - img.w / 2), int(y / 2 - img.h / 2)
            shadow_of(buf, img, px, py, 3, 3, sa)
            buf.blit(img, px, py)
            if kind in ("tent", "tent2"):
                lx, ly = px + img.w + 1, py + img.h - 9
                buf.blit(lantern(), lx, ly)
                self.lights.append((lx + 3, ly + 3, 34, (1.0, 0.8, 0.42)))

    # ------------------------------------------------------------ lighting
    def _light(self, seed):
        th = self.theme
        W, H = self.w, self.h
        ar, ag, ab = th.ambient
        clouds = noise_field(seed + 21, W, H, ((90, 0.7), (40, 0.3)))
        fog = noise_field(seed + 22, W, H, ((70, 0.6), (28, 0.4))) if th.fog else None
        lr, lg, lb = [0.0] * (W * H), [0.0] * (W * H), [0.0] * (W * H)
        for i in range(W * H):
            k = 1.0 + (clouds[i] - 0.5) * 2 * th.cloud
            lr[i], lg[i], lb[i] = ar * k, ag * k, ab * k
        for (lx, ly, rad, (cr, cg, cb)) in self.lights:
            for y in range(max(0, int(ly - rad)), min(H, int(ly + rad) + 1)):
                dy = (y - ly) / rad
                for x in range(max(0, int(lx - rad)), min(W, int(lx + rad) + 1)):
                    dx = (x - lx) / rad
                    d2 = dx * dx + dy * dy
                    if d2 >= 1.0:
                        continue
                    fall = (1.0 - math.sqrt(d2)) ** 1.6
                    i = y * W + x
                    lr[i] += cr * fall
                    lg[i] += cg * fall
                    lb[i] += cb * fall
        data = self.buf.data
        cx, cy = W / 2.0, H / 2.0
        vig = th.vignette
        for y in range(H):
            ny = (y - cy) / cy
            row = y * W
            for x in range(W):
                nx = (x - cx) / cx
                rr = math.sqrt(nx * nx * 0.8 + ny * ny * 0.8)
                v = 1.0 - vig * max(0.0, rr - 0.6) ** 2 * 2.4
                i = row + x
                j = i * 4
                r, g, b = data[j], data[j + 1], data[j + 2]
                if fog is not None:
                    fz = max(0.0, fog[i] - 0.45) * th.fog * 2
                    r, g, b = r + (120 - r) * fz, g + (140 - g) * fz, b + (150 - b) * fz
                lit_r = min(1.75, lr[i]) * v
                lit_g = min(1.6, lg[i]) * v
                lit_b = min(1.5, lb[i]) * v
                data[j] = min(255, int(r * lit_r))
                data[j + 1] = min(255, int(g * lit_g))
                data[j + 2] = min(255, int(b * lit_b))
