"""Painted illustrations: title screen, victory and game-over scenes, map postcards and
the logo.

They use the same 16-bit methods as the map art (art_tiles): colour ramps with
ordered (Bayer) dithering, value-noise ridgelines for hills and mountains, dark
silhouettes with a thin rim of moonlight or firelight, and glow that is added in
a few dithered steps instead of a smooth blur.

Every picture is painted at 1x and kept in cache/scenes as a PNG, so painting
only happens on the first launch (bump SCENE_VERSION after changing a painting).
The title screen's moving parts (horde, fire, fog) are small sprites made here
too and animated by scenes/title.py.
"""
import math
import random

from ..engine.font import FONT, GLYPH_H
from ..engine.pixels import PixelBuffer, rgb
from .art_tiles import BAYER4, noise_field

SCENE_VERSION = 4
W, H = 512, 384


def bayer(x, y):
    return BAYER4[((y & 3) << 2) | (x & 3)] / 16.0


def blend_ramp(keys, n):
    """n colours evenly mixed through the key colours (a smooth palette ramp)."""
    keys = [rgb(k)[:3] for k in keys]
    out = []
    for i in range(n):
        t = i / (n - 1) * (len(keys) - 1)
        k = min(int(t), len(keys) - 2)
        f = t - k
        a, b = keys[k], keys[k + 1]
        out.append(tuple(int(a[j] + (b[j] - a[j]) * f) for j in range(3)))
    return out


def fbm1(seed, n, layers):
    """1-D fractal noise: n floats in about 0..1 (ridgelines, treelines)."""
    rng = random.Random(seed)
    out = [0.0] * n
    total = 0.0
    for cell, weight in layers:
        pts = [rng.random() for _ in range(n // cell + 3)]
        for x in range(n):
            f = x / cell
            i = int(f)
            t = f - i
            t = t * t * (3 - 2 * t)
            out[x] += (pts[i] + (pts[i + 1] - pts[i]) * t) * weight
        total += weight
    lo, hi = min(out), max(out)
    return [(v - lo) / ((hi - lo) or 1.0) for v in out]


# ---------------------------------------------------------------- silhouettes
class Sil:
    """A silhouette drawn as a mask, then coloured with a rim of light on one side."""

    MASK = (255, 255, 255)

    def __init__(self, w, h):
        self.m = PixelBuffer(int(w), int(h))
        self.marks = []                  # (x, y, colour): eyes, embers, small lit details

    def line(self, x0, y0, x1, y1, width):
        self.m.line(x0, y0, x1, y1, self.MASK, max(1, width))

    def poly(self, pts):
        self.m.polygon(pts, self.MASK)

    def blob(self, cx, cy, rx, ry=None):
        self.m.ellipse(cx, cy, rx, ry if ry is not None else rx, self.MASK)

    def rect(self, x, y, w, h):
        self.m.rect(x, y, w, h, self.MASK)

    def mark(self, x, y, color):
        self.marks.append((int(x), int(y), color))

    def colored(self, fill, rim=None, light=(1, -1), rim2=None):
        """fill: body colour; rim: the edge facing the light; rim2: a softer second row."""
        m, w, h = self.m, self.m.w, self.m.h
        out = PixelBuffer(w, h)
        dx, dy = light
        fill, rim = rgb(fill), rgb(rim) if rim else None
        rim2 = rgb(rim2) if rim2 else None
        for y in range(h):
            for x in range(w):
                if not m.opaque(x, y):
                    continue
                c = fill
                if rim and not m.opaque(x + dx, y + dy):
                    c = rim
                elif rim2 and not m.opaque(x + 2 * dx, y + 2 * dy):
                    c = rim2
                out.set(x, y, c)
        for x, y, c in self.marks:
            out.set(x, y, c)
        return out


def limb(s, pts, w0, w1):
    """A tapering limb through a list of joints (thigh to foot, shoulder to hand)."""
    n = len(pts) - 1
    for k in range(n):
        (ax, ay), (bx, by) = pts[k], pts[k + 1]
        wa = w0 + (w1 - w0) * k / n
        wb = w0 + (w1 - w0) * (k + 1) / n
        steps = int(max(abs(bx - ax), abs(by - ay)) * 2) + 1
        for i in range(steps + 1):
            t = i / steps
            r = max(0.5, (wa + (wb - wa) * t) / 2)
            s.m.circle(ax + (bx - ax) * t + 0.5, ay + (by - ay) * t + 0.5, r, Sil.MASK)


def zombie_sil(h, rng, pose=0.0, facing=-1, eye=(190, 255, 110)):
    """A shambling zombie seen from the side, hunched, arms reaching toward `facing`
    (-1 = left). pose (-1..1) sways the arms and head for a two-frame idle."""
    u = h / 100.0
    w = int(h * 1.05) + 6
    s = Sil(w, h + 3)
    f = facing
    cx = w * 0.5 - f * h * 0.08
    bulk = rng.uniform(0.85, 1.25)                     # thin or heavy
    lean = rng.uniform(9, 17) * u                      # shoulders ahead of the hips
    stride = rng.uniform(14, 24) * u
    neck = (cx + f * lean, 25 * u)
    # legs: thigh, bent knee, shin, foot; the back one drags
    limb(s, [(cx, 55 * u), (cx + f * stride * 0.55, 77 * u), (cx + f * stride * 0.4, 99 * u)],
         9 * u * bulk, 5.5 * u)
    s.line(cx + f * stride * 0.4, 99 * u, cx + f * (stride * 0.4 + 6 * u), 99 * u, max(1, 2.5 * u))
    limb(s, [(cx - f * 2 * u, 55 * u), (cx - f * 5 * u, 77 * u), (cx - f * stride * 0.6, 98 * u)],
         8.5 * u * bulk, 5 * u)
    s.line(cx - f * stride * 0.6, 98 * u, cx - f * (stride * 0.6 - 3 * u), 100 * u, max(1, 2 * u))
    # torso: a hunched back with a hump behind the shoulders
    b = bulk
    s.poly([(neck[0] + f * 4 * u, neck[1] + 2 * u),
            (cx + f * (lean * 0.75 + 7 * u * b), 35 * u),
            (cx + f * 7 * u * b, 48 * u),
            (cx + f * 7 * u * b, 58 * u),
            (cx - f * 7 * u * b, 58 * u),
            (cx - f * 9 * u * b, 45 * u),
            (neck[0] - f * 10 * u * b, 28 * u),
            (neck[0] - f * 4 * u, 21 * u)])
    for _ in range(4):                                  # torn shirt hem
        rx = cx + rng.uniform(-7, 7) * u * b
        s.line(rx, 57 * u, rx + rng.uniform(-1.5, 1.5) * u, (60 + rng.uniform(2, 9)) * u, max(1, 1.5 * u))
    # head drooping forward, jaw hanging, a few strands of hair
    head = (neck[0] + f * 7 * u, (16 + pose * 1.5) * u)
    s.blob(head[0], head[1], 7.5 * u, 8.5 * u)
    s.blob(head[0] + f * 4 * u, head[1] + 6 * u, 4 * u, 3.5 * u)
    for k in range(3):
        hx = head[0] - f * (2 + k * 2.5) * u
        s.line(hx, head[1] - 7 * u, hx - f * rng.uniform(1, 4) * u, head[1] + rng.uniform(-2, 4) * u, 1)
    # arms: shoulder, elbow, hand; the far arm a little higher and shorter
    sho = (neck[0] + f * 1 * u, 29 * u)
    for k, (lift, reach) in enumerate(((3.0, 34.0), (-3.0, 30.0))):
        sway = pose * 3.0 * (1 if k else -1)
        elbow = (sho[0] + f * reach * 0.48 * u, (sho[1] / u + 6 + lift * 0.5 + sway * 0.5) * u)
        hand = (sho[0] + f * reach * u, (sho[1] / u + 4 + lift + sway + rng.uniform(-2, 3)) * u)
        limb(s, [sho, elbow, hand], 6 * u * bulk, 4.5 * u)
        for fi in range(3):                              # dangling fingers
            s.line(hand[0], hand[1], hand[0] + f * 4.5 * u, hand[1] + (fi * 1.6 + 1.5) * u, max(1, 1.2 * u))
    # glowing eye
    ex, ey = int(head[0] + f * 4 * u), int(head[1] - 1.5 * u)
    s.mark(ex, ey, eye)
    if h >= 60:
        s.mark(ex - f, ey, eye)
    return s


def sleeper_sil(w):
    """The survivor asleep in a sleeping bag by the fire (head on the left)."""
    s = Sil(w, w * 0.4)
    h = w * 0.4
    s.blob(w * 0.55, h * 0.65, w * 0.42, h * 0.3)               # the bag
    s.blob(w * 0.14, h * 0.5, w * 0.09, h * 0.22)               # head
    s.blob(w * 0.8, h * 0.45, w * 0.12, h * 0.2)                # feet end
    return s


def sitter_sil(h, facing=1):
    """The survivor sitting up, startled, looking toward `facing`."""
    f = facing
    w = int(h * 1.1)
    s = Sil(w, h + 2)
    cx = w * 0.35 if f > 0 else w * 0.65
    s.poly([(cx - h * 0.12, h * 0.3), (cx + h * 0.1, h * 0.3), (cx + h * 0.12, h * 0.85),
            (cx - h * 0.14, h * 0.85)])                             # torso, upright
    s.blob(cx + f * h * 0.03, h * 0.18, h * 0.11, h * 0.12)          # head turned
    s.line(cx, h * 0.82, cx + f * h * 0.6, h * 0.9, h * 0.13)        # legs out in front
    s.line(cx + f * h * 0.02, h * 0.4, cx + f * h * 0.3, h * 0.62, h * 0.08)   # arm propping up
    s.blob(cx + f * h * 0.15, h * 0.9, h * 0.32, h * 0.1)            # bedroll
    return s


def heli_sil(w):
    """A rescue helicopter seen from the side, nose to the left."""
    h = int(w * 0.45)
    s = Sil(w, h)
    body_y = h * 0.55
    s.blob(w * 0.26, body_y, w * 0.2, h * 0.2)                      # cabin and nose
    s.poly([(w * 0.2, body_y - h * 0.2), (w * 0.5, body_y - h * 0.16), (w * 0.52, body_y + h * 0.08),
            (w * 0.24, body_y + h * 0.2)])
    s.poly([(w * 0.48, body_y - h * 0.12), (w * 0.94, body_y - h * 0.05), (w * 0.94, body_y),
            (w * 0.48, body_y + h * 0.05)])                         # tail boom
    s.poly([(w * 0.88, body_y - h * 0.3), (w * 0.95, body_y - h * 0.3), (w * 0.96, body_y),
            (w * 0.9, body_y)])                                     # tail fin
    s.rect(w * 0.28, body_y - h * 0.32, w * 0.04, h * 0.14)         # rotor mast
    s.line(w * 0.12, body_y + h * 0.34, w * 0.44, body_y + h * 0.34, max(1, h * 0.04))   # skid
    s.line(w * 0.18, body_y + h * 0.18, w * 0.16, body_y + h * 0.34, max(1, h * 0.03))
    s.line(w * 0.36, body_y + h * 0.18, w * 0.38, body_y + h * 0.34, max(1, h * 0.03))
    s.mark(int(w * 0.12), int(body_y - h * 0.02), (255, 240, 200))        # landing light
    return s


def car_sil(w):
    h = int(w * 0.42)
    s = Sil(w, h)
    s.poly([(0, h - 3), (w * 0.05, h * 0.45), (w * 0.28, h * 0.4), (w * 0.38, h * 0.05),
            (w * 0.72, h * 0.05), (w * 0.84, h * 0.4), (w - 1, h * 0.5), (w - 1, h - 3)])
    s.blob(w * 0.22, h - 3, w * 0.1)
    s.blob(w * 0.78, h - 3, w * 0.1)
    return s


def survivor_sil(h, facing=1, rest=False, waving=False):
    """The camp survivor: cap, backpack and a rifle held ready (or over the shoulder)."""
    w = int(h * 0.9)
    s = Sil(w, h + 2)
    f = facing
    cx = w * 0.45
    thick = max(2.0, h * 0.09)
    hip = (cx, h * 0.55)
    s.line(hip[0], hip[1], hip[0] - f * h * 0.1, h - 1, thick)           # legs apart
    s.line(hip[0], hip[1], hip[0] + f * h * 0.12, h - 1, thick)
    s.rect(hip[0] - f * h * 0.14 - 1, h - 2, h * 0.08, 2)
    s.rect(hip[0] + f * h * 0.08, h - 2, h * 0.08, 2)
    s.poly([(cx - h * 0.11, h * 0.24), (cx + h * 0.11, h * 0.24),
            (cx + h * 0.09, h * 0.58), (cx - h * 0.09, h * 0.58)])        # torso
    s.poly([(cx - f * h * 0.11, h * 0.26), (cx - f * h * 0.24, h * 0.3),
            (cx - f * h * 0.22, h * 0.52), (cx - f * h * 0.09, h * 0.5)])  # backpack
    s.blob(cx + f * h * 0.01, h * 0.15, h * 0.085, h * 0.095)              # head
    s.poly([(cx - f * h * 0.09, h * 0.09), (cx + f * h * 0.08, h * 0.08),
            (cx + f * h * 0.19, h * 0.12), (cx - f * h * 0.08, h * 0.12)])  # cap
    if rest:                                    # rifle over the shoulder, arm down
        s.line(cx - f * h * 0.2, h * 0.02, cx + f * h * 0.12, h * 0.5, max(1, h * 0.04))
        if waving:                              # the free arm up, waving
            s.line(cx + f * h * 0.04, h * 0.28, cx + f * h * 0.2, h * 0.0, thick * 0.7)
        else:
            s.line(cx + f * h * 0.04, h * 0.28, cx + f * h * 0.08, h * 0.5, thick * 0.7)
    else:                                       # rifle held ready
        s.line(cx - f * h * 0.05, h * 0.42, cx + f * h * 0.5, h * 0.3, max(1, h * 0.04))
        s.line(cx + f * h * 0.03, h * 0.31, cx + f * h * 0.28, h * 0.36, thick * 0.7)
    return s


def _in_tri(x, y, a, b, c):
    def side(p, q):
        return (x - q[0]) * (p[1] - q[1]) - (p[0] - q[0]) * (y - q[1])
    d1, d2, d3 = side(a, b), side(b, c), side(c, a)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


class TentSil(Sil):
    """A ridge tent seen from the front-left: a triangle front with a door flap, the long
    roof running back to the rear pole, and guy ropes pegged into the ground."""

    def __init__(self, w, h, broken=False):
        Sil.__init__(self, w, h)
        m = w * 0.08
        gw = w * 0.42                                        # width of the front gable
        self.a, self.b = (m, h - 1), (m + gw, h - 1)          # front corners on the ground
        self.p = (m + gw / 2, h * 0.08)                       # front pole top
        if broken:                                           # rear pole down, the roof sagging
            self.r = (w - 1 - m - gw * 0.2, h * 0.62)
            sag = ((self.p[0] + self.r[0]) / 2, h * 0.5)
            self.poly([self.p, sag, self.r, (w - 1 - m, h - 1), self.b])
        else:
            self.r = (w - 1 - m - gw * 0.22, h * 0.16)
            self.poly([self.p, self.r, (w - 1 - m, h - 2), self.b])
        self.poly([self.a, self.p, self.b])
        self.broken = broken
        # where a lantern would hang: just inside the door
        self.door = (int(self.p[0]), int(h * 0.72))

    def colored(self, fill, rim=None, light=(1, -1), rim2=None):
        out = Sil.colored(self, fill, rim, light, rim2)
        w, h = self.m.w, self.m.h
        f = tuple(rgb(fill)[:3])
        r = tuple(rgb(rim)[:3]) if rim else tuple(min(255, c + 60) for c in f)

        def mix(a, b, t):
            return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
        dark, shade, seam = mix(f, (0, 0, 0), 0.7), mix(f, (0, 0, 0), 0.22), mix(f, r, 0.5)
        a, b, p = self.a, self.b, self.p
        for y in range(h):                                   # the front gable sits in shadow
            for x in range(w):
                if _in_tri(x + 0.5, y + 0.5, a, p, b) and out.get(x, y)[:3] == f:
                    out.set(x, y, shade)
        door_top = p[1] + (h - p[1]) * (0.5 if self.broken else 0.36)
        dl, dr = (a[0] + b[0]) / 2 - (b[0] - a[0]) * 0.2, (a[0] + b[0]) / 2 + (b[0] - a[0]) * 0.2
        for y in range(int(door_top), h):                    # the open door flap, dark inside
            t = (y - door_top) / float(h - door_top)
            half = (dr - dl) / 2 * t
            for x in range(int(p[0] - half), int(p[0] + half) + 1):
                out.set(x, y, dark)
            if t > 0.15:                                     # the flap folded back
                out.set(int(p[0] + half) + 1, y, seam)
        out.line(int(p[0]), int(p[1]), int(b[0]), int(b[1]), seam)   # the edge where front meets roof
        rx, ry = self.r
        for k in (1, 2):                                     # fabric panels down the roof
            t = k / 3.0
            x0, y0 = p[0] + (rx - p[0]) * t, p[1] + (ry - p[1]) * t
            out.line(int(x0), int(y0), int(x0 + (b[0] - p[0])), h - 2, shade)
        rope = mix(f, r, 0.35)                               # guy ropes and pegs
        for (x0, y0), x1 in ((p, 0), ((rx, ry), w - 1)):
            out.line(int(x0), int(y0), int(x1), h - 1, rope)
            out.set(int(x1), h - 1, dark)
        return out


def tent_sil(w, h, broken=False):
    return TentSil(w, h, broken)


def pine(p, x, base, h, color, rim=None, rim_dir=1):
    """A layered pine silhouette with jagged tiers."""
    top = base - h
    tier = max(3, int(h / 4.5))
    for y in range(int(top), int(base) + 1):
        k = (y - top) / max(1.0, h)
        saw = ((y - top) % tier) / tier
        half = (0.6 + k * h * 0.28) * (0.6 + 0.4 * saw)
        x0, x1 = int(x - half), int(x + half)
        for xx in range(x0, x1 + 1):
            p.put(xx, y, color)
        if rim:
            p.put(x1 if rim_dir > 0 else x0, y, rim)
    for y in range(int(base), int(base + h * 0.12) + 1):
        p.put(int(x), y, color)


def dead_tree(p, x, base, h, color, rng):
    """A bare tree: trunk and a few forking branches."""
    def branch(x0, y0, ang, length, width):
        if length < 3:
            return
        x1, y1 = x0 + math.cos(ang) * length, y0 - math.sin(ang) * length
        for t in range(int(length * 2) + 1):
            u = t / (length * 2)
            px, py = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
            for k in range(max(1, int(width))):
                p.put(int(px) + k, int(py), color)
        for _ in range(2):
            branch(x1, y1, ang + rng.uniform(-0.7, 0.7), length * rng.uniform(0.5, 0.7),
                   max(1, width * 0.6))
    branch(x, base, math.pi / 2 + rng.uniform(-0.1, 0.1), h * 0.45, max(2, h / 14))


# ---------------------------------------------------------------- painter
class Painter:
    """A canvas for one illustration, with the painting steps the scenes share."""

    def __init__(self, w, h, seed=1):
        self.w, self.h = w, h
        self.buf = PixelBuffer(w, h, fill=(0, 0, 0))
        self.d = self.buf.data
        self.rng = random.Random(seed)
        self.seed = seed

    def put(self, x, y, c):
        x, y = int(x), int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 4
            self.d[i] = c[0]
            self.d[i + 1] = c[1]
            self.d[i + 2] = c[2]

    def mixin(self, x, y, c, a):
        """Blend colour c over the pixel with opacity a (0..1)."""
        x, y = int(x), int(y)
        if a > 0 and 0 <= x < self.w and 0 <= y < self.h:
            a = min(1.0, a)
            i = (y * self.w + x) * 4
            d = self.d
            d[i] = int(d[i] + (c[0] - d[i]) * a)
            d[i + 1] = int(d[i + 1] + (c[1] - d[i + 1]) * a)
            d[i + 2] = int(d[i + 2] + (c[2] - d[i + 2]) * a)

    def stamp(self, sprite, x, y):
        """Blit a coloured silhouette (PixelBuffer) with its top-left at x, y."""
        self.buf.blit(sprite, int(x), int(y))

    # ------------------------------------------------------------ sky
    def sky(self, keys, y0, y1, n=14):
        """Vertical dithered gradient through the key colours, from y0 down to y1."""
        pal = blend_ramp(keys, n)
        w = self.w
        for y in range(self.h):
            t = (y - y0) / float(y1 - y0)
            f = (0.0 if t < 0 else (1.0 if t > 1 else t)) * (n - 1)
            tile = bytearray()
            for x in range(4):
                c = pal[min(n - 1, int(f + bayer(x, y)))]
                tile += bytes((c[0], c[1], c[2], 255))
            self.d[y * w * 4:(y + 1) * w * 4] = tile * (w // 4)

    def clouds(self, seed, y0, y1, color, amount, lit=None, light_x=None, cell=48):
        """Wispy cloud bands between y0 and y1: blend toward `color`, with lit edges."""
        h = int(y1 - y0)
        sw = self.w // 3 + 2                       # noise squashed 3:1, so clouds stretch out
        nf = noise_field(seed, sw, h + 3, [(cell // 3, 1.0), (max(2, cell // 8), 0.45), (2, 0.18)])

        def at(x, yy):
            fx = x / 3.0
            i = int(fx)
            t = fx - i
            row = yy * sw
            return nf[row + i] + (nf[row + i + 1] - nf[row + i]) * t
        for yy in range(h):
            band = math.sin(math.pi * yy / h)
            for x in range(self.w):
                v = at(x, yy) * band
                a = (v - 0.42) * 2.6 * amount
                if a <= 0:
                    continue
                a = int(a * 4 + bayer(x, yy)) / 4.0
                if a <= 0:
                    continue
                c = color
                if lit and at(x, yy + 2) * band < v - 0.03:
                    near = 1.0 if light_x is None else max(0.0, 1 - abs(x - light_x) / 220.0)
                    if near > 0.2:
                        c = lit
                self.mixin(x, y0 + yy, c, min(0.85, a))

    def stars(self, count, y_max, warm=False):
        rng = self.rng
        for _ in range(count):
            x, y = rng.randrange(self.w), rng.randrange(int(y_max))
            b = rng.random()
            fade = 1.0 - (y / y_max) ** 2
            col = (255, 236, 210) if warm and b > 0.7 else (220, 228, 255)
            self.mixin(x, y, col, (0.25 + 0.75 * b) * fade)
            if b > 0.94:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    self.mixin(x + dx, y + dy, col, 0.35 * fade)

    def glow(self, cx, cy, r, color, strength, steps=5):
        """Additive light falling off from the centre, in a few dithered steps."""
        c = rgb(color)
        d = self.d
        for y in range(max(0, int(cy - r)), min(self.h, int(cy + r) + 1)):
            for x in range(max(0, int(cx - r)), min(self.w, int(cx + r) + 1)):
                q = math.hypot(x + 0.5 - cx, y + 0.5 - cy) / r
                if q >= 1:
                    continue
                f = int((1 - q) ** 2 * strength * steps + bayer(x, y)) / steps
                if f <= 0:
                    continue
                i = (y * self.w + x) * 4
                d[i] = min(255, int(d[i] + c[0] * f))
                d[i + 1] = min(255, int(d[i + 1] + c[1] * f))
                d[i + 2] = min(255, int(d[i + 2] + c[2] * f))

    def haze(self, cx, cy, r, color, strength, steps=4):
        """A soft blob blended toward `color` (smoke, dust): unlike glow it can darken."""
        c = rgb(color)
        for y in range(max(0, int(cy - r)), min(self.h, int(cy + r) + 1)):
            for x in range(max(0, int(cx - r)), min(self.w, int(cx + r) + 1)):
                q = math.hypot(x + 0.5 - cx, y + 0.5 - cy) / r
                if q < 1:
                    self.mixin(x, y, c, int((1 - q) ** 1.5 * strength * steps + bayer(x, y)) / steps)

    def smoke(self, x, y, rise, color, strength=0.55, drift=1.2, seed=1):
        """A column of smoke rising and drifting to the right."""
        rng = random.Random(seed)
        for k in range(int(rise / 8)):
            self.haze(x + k * drift + math.sin(k * 0.6 + seed) * (2 + k * 0.4), y - k * 8,
                      5 + k * 0.9, color, strength * (1 - k / (rise / 8.0)) + rng.uniform(0, 0.05))

    def body(self, cx, cy, r, keys, seed, glow=None, glow_r=0, glow_s=0.5, crater=True):
        """A moon or sun: a dithered disc with darker patches and a darker limb."""
        if glow:
            self.glow(cx, cy, glow_r, glow, glow_s)
        pal = blend_ramp(keys, 6)
        size = int(2 * r + 4)
        nf = noise_field(seed, size, size, [(max(3, int(r // 2)), 1.0), (3, 0.4)])
        for y in range(size):
            for x in range(size):
                px, py = cx - r - 2 + x, cy - r - 2 + y
                q = math.hypot(px + 0.5 - cx, py + 0.5 - cy) / r
                if q > 1:
                    continue
                t = 1.0 - 0.3 * q ** 4
                if crater:
                    t -= max(0.0, nf[y * size + x] - 0.52) * 1.6
                t = max(0.0, min(1.0, t))
                self.put(px, py, pal[min(5, int(t * 5 + bayer(int(px), int(py))))])

    # ------------------------------------------------------------ land
    def ridge(self, seed, base, amp, layers, top_col, bottom_col, depth=60, rim=None,
              light=1, x_shape=None, lit=None):
        """A hill or mountain range: heights from 1-D noise, filled down to the bottom.

        x_shape(x) can add a bump (negative raises the ground). lit: colour of the slopes
        that face the light (mountain faces). Returns the top y per column.
        """
        hs = fbm1(seed, self.w + 2, layers)
        tops = [base - amp * hs[x] + (x_shape(x) if x_shape else 0) for x in range(self.w)]
        pal = blend_ramp([top_col, bottom_col], 6)
        lit_pal = blend_ramp([lit, bottom_col], 6) if lit else None
        for x in range(self.w):
            top = int(tops[x])
            face = 0.0
            if lit:
                a, b = tops[max(0, x - 2)], tops[min(self.w - 1, x + 2)]
                face = max(0.0, min(1.0, (b - a) * light * 0.35))
            for y in range(max(0, top), self.h):
                t = min(1.0, (y - top) / float(depth))
                if face and bayer(x, y) < face * (1 - t):
                    self.put(x, y, lit_pal[min(5, int(t * 5 + bayer(x, y)))])
                else:
                    self.put(x, y, pal[min(5, int(t * 5 + bayer(x, y)))])
            if rim and 0 <= top < self.h:
                self.put(x, top, rim)
                nxt = tops[min(self.w - 1, max(0, x + light))]
                if nxt > tops[x] + 0.4 and top + 1 < self.h:       # slope faces the light
                    self.put(x, top + 1, rim)
        return tops

    def treeline(self, tops, count, hmin, hmax, color, rim=None, rim_dir=1, sink=2, x0=0, x1=None):
        rng = self.rng
        x1 = self.w if x1 is None else x1
        for _ in range(count):
            x = rng.uniform(x0, x1)
            xi = max(0, min(self.w - 1, int(x)))
            pine(self, x, tops[xi] + sink, rng.uniform(hmin, hmax), color, rim, rim_dir)

    def grass_edge(self, tops, color, density=0.5, hmax=4):
        """Tufts of grass standing up along a ground line."""
        rng = self.rng
        for x in range(self.w):
            if rng.random() < density:
                top = int(tops[x])
                for k in range(rng.randint(1, hmax)):
                    self.put(x + (1 if k > 2 and rng.random() < 0.4 else 0), top - k, color)

    def fog(self, seed, y0, y1, color, strength, cell=40):
        """A soft band of mist (thickest in the middle of the band)."""
        h = int(y1 - y0)
        nf = noise_field(seed, self.w, h, [(cell, 1.0), (cell // 3, 0.4)])
        for yy in range(h):
            band = math.sin(math.pi * yy / h)
            for x in range(self.w):
                a = (0.35 + 0.65 * nf[yy * self.w + x]) * band * strength
                a = int(a * 6 + bayer(x, yy)) / 6.0
                self.mixin(x, y0 + yy, color, a)

    def road(self, pts, w_near, w_far, color, edge=None):
        """A road drawn along pts (far end first), widening toward the viewer."""
        n = len(pts) - 1
        for i in range(n * 12 + 1):
            u = i / float(n * 12)
            k = min(n - 1, int(u * n))
            f = u * n - k
            (ax, ay), (bx, by) = pts[k], pts[k + 1]
            x, y = ax + (bx - ax) * f, ay + (by - ay) * f
            half = (w_far + (w_near - w_far) * u) / 2
            for xx in range(int(x - half), int(x + half) + 1):
                for yy in (int(y), int(y) + 1):
                    c = edge if edge and abs(xx - x) > half - 1.5 else color
                    self.put(xx, yy, c)

    def vignette(self, strength=0.6, color=(0, 0, 0)):
        cx, cy = self.w / 2.0, self.h / 2.0
        for y in range(self.h):
            for x in range(self.w):
                q = ((x - cx) / cx) ** 2 + ((y - cy) / cy) ** 2
                a = max(0.0, q - 0.55) * strength
                if a > 0:
                    self.mixin(x, y, color, int(a * 6 + bayer(x, y)) / 6.0)


# ---------------------------------------------------------------- title
TITLE_LIGHT = (1, -1)                  # moonlight comes from the upper right
FIRE = (96, 299)                       # the camp fire on the title painting (1x)
HORDE = [  # (x, feet y, height, depth 0 = nearest)  in 1x pixels
    (446, 396, 96, 0), (372, 402, 84, 0), (498, 386, 70, 1), (318, 370, 52, 1),
    (410, 352, 46, 2), (276, 352, 38, 2), (350, 340, 32, 3), (468, 338, 30, 3),
    (238, 334, 26, 3),
]


def paint_title():
    p = Painter(W, H, seed=11)
    p.sky([(4, 6, 18), (10, 14, 38), (24, 26, 64), (52, 40, 86), (92, 58, 92)], 0, 262)
    p.stars(260, 230)
    p.clouds(5, 40, 150, (30, 34, 70), 0.9, lit=(120, 128, 170), light_x=420)
    p.body(420, 76, 30, [(120, 118, 138), (178, 176, 186), (226, 224, 214), (250, 248, 232)],
           seed=7, glow=(70, 80, 130), glow_r=120, glow_s=0.55)
    p.clouds(9, 84, 112, (22, 24, 52), 0.75, lit=(150, 156, 196), light_x=420, cell=32)
    far = p.ridge(21, 240, 62, [(90, 1.0), (30, 0.45), (9, 0.15)], (30, 28, 60), (24, 22, 48),
                  depth=70, rim=(120, 118, 168), light=TITLE_LIGHT[0], lit=(70, 70, 118))
    p.fog(31, 226, 262, (90, 84, 130), 0.45)
    mid = p.ridge(41, 282, 30, [(70, 1.0), (20, 0.4)], (22, 24, 46), (16, 17, 34), depth=40,
                  rim=(60, 64, 104))
    p.treeline(mid, 140, 8, 26, (18, 19, 38), rim=(40, 44, 76), rim_dir=1, sink=3)
    p.fog(32, 272, 312, (70, 72, 116), 0.42)

    def hill(x):
        return -26 * math.exp(-((x - 85) / 95.0) ** 2) + 0.05 * max(0, x - 200)
    near = p.ridge(51, 324, 10, [(60, 1.0), (12, 0.3)], (16, 18, 30), (6, 7, 14), depth=70,
                   rim=(52, 58, 90), x_shape=hill)
    p.road([(130, 302), (230, 318), (330, 340), (430, 368), (520, 392)], 64, 8, (24, 24, 38),
           edge=(30, 30, 46))
    p.grass_edge(near, (8, 9, 16), density=0.55)
    # the camp on the hill (left of the menu window): tent, logs, fire glow, survivor on watch
    tent = tent_sil(52, 32)
    p.stamp(tent.colored((40, 30, 28), (190, 110, 56), light=(1, 0), rim2=(110, 66, 40)),
            24, int(near[50]) - 30)
    lx, ly = 24 + tent.door[0], int(near[50]) - 30 + tent.door[1]
    p.put(lx, ly, (230, 160, 80))                                    # lantern in the door
    p.glow(lx, ly - 2, 16, (120, 80, 30), 0.6)
    for k in range(9):
        p.put(FIRE[0] - 14 + k, int(near[FIRE[0] - 10]) + 1, (60, 36, 24))
        p.put(FIRE[0] + 8 + k, int(near[FIRE[0] + 12]) + 1, (60, 36, 24))
    p.glow(FIRE[0], FIRE[1] - 4, 74, (190, 96, 32), 0.75)
    p.glow(FIRE[0], FIRE[1] - 4, 26, (120, 70, 20), 0.8)
    guard = survivor_sil(36, facing=1)
    p.stamp(guard.colored((14, 12, 18), (230, 140, 70), light=(-1, 0), rim2=(120, 70, 46)),
            FIRE[0] + 16, int(near[FIRE[0] + 30]) - 35)
    # a fence line and a dead tree on the far right of the near ground
    for k in range(6):
        fx = 200 + k * 13
        fy = int(near[min(W - 1, fx)])
        for yy in range(fy - 12, fy + 1):
            p.put(fx, yy, (10, 11, 20))
        if k < 5:
            for xx in range(fx, fx + 13):
                p.put(xx, int(fy - 9 + (xx - fx) * 0.15), (12, 13, 24))
    dead_tree(p, 486, near[486] + 4, 70, (8, 8, 16), random.Random(4))
    p.vignette(0.9)
    return p.buf


def title_horde(frame):
    """The foreground zombies as separate sprites: [(PixelBuffer, x, y), ...]."""
    out = []
    for i, (x, feet, h, depth) in enumerate(HORDE):
        rng = random.Random(100 + i)
        sil = zombie_sil(h, rng, pose=1.0 if (frame + i) % 2 else -1.0)
        fill = [(6, 6, 12), (12, 12, 22), (18, 18, 32), (26, 26, 44)][depth]
        rim = [(90, 100, 140), (80, 88, 126), (70, 76, 112), (60, 64, 98)][depth]
        img = sil.colored(fill, rim, light=TITLE_LIGHT, rim2=(36, 40, 62) if depth < 2 else None)
        out.append((img, x - img.w // 2, feet - img.h))
    return out


def flame_frames(n=4, size=14, seed=40):
    """Looping flames: a few teardrop tongues, red outside, orange, then a yellow core."""
    frames = []
    for k in range(n):
        rng = random.Random(seed + k)
        b = PixelBuffer(size, size + 4)
        base = size + 3
        tongues = max(3, size // 6)
        spec = [(0.5 - 0.34 + 0.68 * i / (tongues - 1) + rng.uniform(-0.05, 0.05),
                 rng.uniform(0.45, 0.75) + 0.35 * (1 - abs(i / (tongues - 1) - 0.5) * 2))
                for i in range(tongues)]
        for col, scale in (((190, 46, 18), 1.0), ((246, 132, 30), 0.7), ((255, 226, 130), 0.4)):
            for cxf, hf in spec:
                bx, ht = size * cxf, size * hf * scale
                hw = size * 0.17 * (0.6 + 0.4 * scale)
                left = [(bx - hw * math.sqrt(t / 5.0), base - ht * (1 - t / 5.0)) for t in range(6)]
                right = [(bx + hw * math.sqrt(t / 5.0), base - ht * (1 - t / 5.0)) for t in range(5, -1, -1)]
                b.polygon(left + right, col)
            b.ellipse(size / 2.0, base - 1, size * 0.36 * scale + 1, 2.2 * scale + 0.6, col)
        frames.append(b)
    return frames


def fog_strip(seed, w=W, h=40, color=(96, 100, 150), strength=0.5):
    """A wide transparent strip of mist that tiles left to right (title animation)."""
    b = PixelBuffer(w, h)
    ww = w + 64
    nf = noise_field(seed, ww, h, [(64, 1.0), (24, 0.35)])
    for y in range(h):
        band = math.sin(math.pi * y / h) ** 1.5
        for x in range(w):
            # cross-fade the first 64 columns with the 64 past the end: no seam when tiled
            v = nf[y * ww + x]
            if x < 64:
                t = x / 64.0
                v = v * t + nf[y * ww + x + w] * (1 - t)
            a = (v - 0.3) * band * strength * 2
            a = int(max(0.0, a) * 5 + bayer(x, y)) / 5.0
            if a > 0:
                b.set(x, y, (color[0], color[1], color[2], int(min(0.8, a) * 255)))
    return b


# ---------------------------------------------------------------- logo
def logo(text, top, bottom, edge, drip, seed, block=5):
    """Big title letters: every font pixel becomes a bevelled block, with grime and drips."""
    glyph_w = FONT.line_width(text)
    rng = random.Random(seed)
    gw, gh = glyph_w * block, GLYPH_H * block
    pad = 3
    b = PixelBuffer(gw + pad * 2, gh + pad * 2 + 14)
    on = set()
    x = 0
    for ch in text:
        g = FONT.glyph(ch)
        if g is None:
            x += 3 + 1
            continue
        for gy, row in enumerate(g):
            for gx, cell in enumerate(row):
                if cell == "#":
                    on.add((x + gx, gy))
        x += len(g[0]) + 1
    pal = blend_ramp([top, bottom], 6)
    grime = noise_field(seed, gw, gh, [(6, 1.0), (2, 0.5)])
    for (cx, cy) in on:
        for by in range(block):
            for bx in range(block):
                # chamfer outside corners for a cut-stone look
                left, right = (cx - 1, cy) not in on, (cx + 1, cy) not in on
                up, down = (cx, cy - 1) not in on, (cx, cy + 1) not in on
                if (bx == 0 and by == 0 and left and up) or (bx == block - 1 and by == 0 and right and up) \
                        or (bx == 0 and by == block - 1 and left and down) \
                        or (bx == block - 1 and by == block - 1 and right and down):
                    continue
                px, py = cx * block + bx, cy * block + by
                t = py / float(gh)
                c = pal[min(5, int(t * 5 + bayer(px, py)))]
                g = grime[py * gw + px]
                if g > 0.68:
                    c = tuple(int(v * 0.72) for v in c)
                if (by == 0 and up) or (bx == 0 and left):
                    c = tuple(min(255, int(v * 1.35) + 18) for v in c)        # lit bevel
                elif (by == block - 1 and down) or (bx == block - 1 and right):
                    c = tuple(int(v * 0.55) for v in c)                       # shaded bevel
                b.set(px + pad, py + pad, c)
    # drips hanging from the bottom edges of the letters
    bottoms = [(cx, cy) for (cx, cy) in on if (cx, cy + 1) not in on]
    rng.shuffle(bottoms)
    for (cx, cy) in bottoms[:max(3, len(bottoms) // 3)]:
        x = cx * block + rng.randrange(block) + pad
        y0 = (cy + 1) * block + pad - 1
        length = rng.randint(2, 9 if cy == GLYPH_H - 1 else 4)
        for k in range(length):
            b.set(x, y0 + k, drip)
        b.rect(x, y0 + length, 2, 2, drip)                     # the drop at the end
        b.set(x + 1, y0 + length + 1, tuple(int(v * 0.65) for v in drip))
    return b.outline(edge, diagonal=True).outline((0, 0, 0, 170))


# ---------------------------------------------------------------- results
def paint_victory():
    """Dawn after the night: the sun comes up behind the hills, the camp still stands."""
    p = Painter(W, H, seed=21)
    sun = (176, 226)        # left half: the results panel covers the right side
    p.sky([(34, 44, 104), (90, 76, 140), (190, 106, 122), (246, 152, 96), (255, 214, 140)], 0, 250)
    p.stars(40, 70, warm=True)
    p.clouds(12, 70, 170, (214, 112, 120), 0.8, lit=(255, 210, 150), light_x=sun[0])
    p.glow(sun[0], sun[1], 200, (120, 70, 20), 0.7)
    for k in range(11):                                      # light shafts from the sun
        a = math.pi * (1.05 + k * 0.09)
        for r in range(44, 300):
            x, y = sun[0] + math.cos(a) * r, sun[1] + math.sin(a) * r
            for wdt in (-1, 0, 1):
                p.mixin(x + wdt * -math.sin(a), y + wdt * math.cos(a), (255, 230, 180),
                        0.12 * (1 - r / 300.0) * (k % 2 + 0.5))
    p.body(sun[0], sun[1], 30, [(255, 170, 70), (255, 210, 110), (255, 240, 180), (255, 252, 230)],
           seed=3, crater=False)

    def dip(x):                                              # a saddle the sun rises in
        return 22 * math.exp(-((x - sun[0]) / 60.0) ** 2)
    far = p.ridge(22, 252, 50, [(90, 1.0), (30, 0.4)], (126, 82, 120), (100, 66, 104), depth=40,
                  rim=(255, 196, 140), light=-1, x_shape=dip)
    p.fog(33, 236, 276, (255, 190, 150), 0.5)
    mid = p.ridge(42, 284, 26, [(60, 1.0), (18, 0.4)], (70, 46, 80), (50, 32, 60), depth=40,
                  rim=(240, 150, 110))
    p.treeline(mid, 110, 8, 22, (56, 36, 66), rim=(200, 120, 100), rim_dir=-1, sink=3)
    p.fog(34, 276, 316, (250, 180, 150), 0.42)

    def hill(x):
        return -22 * math.exp(-((x - 100) / 110.0) ** 2)
    near = p.ridge(52, 334, 10, [(60, 1.0), (12, 0.3)], (40, 26, 44), (20, 14, 26), depth=60,
                   rim=(250, 170, 120), light=1, x_shape=hill)
    p.grass_edge(near, (30, 20, 34), density=0.55)
    tent = tent_sil(56, 34)
    p.stamp(tent.colored((60, 38, 50), (255, 180, 120), light=(1, 0), rim2=(150, 90, 80)),
            12, int(near[40]) - 32)
    for k in range(10):                                      # smoke from the burnt-out fire
        y = near[96] - 6 - k * 9
        x = 96 + math.sin(k * 0.7) * (3 + k)
        p.glow(x, y, 6 + k * 0.8, (60, 50, 60), 0.5, steps=3)
    for k in range(10):
        p.put(90 + k, int(near[94]) + 1, (30, 18, 18))
    guard = survivor_sil(40, facing=1, rest=True)
    p.stamp(guard.colored((26, 18, 30), (255, 196, 140), light=(1, 0), rim2=(130, 90, 90)),
            124, int(near[140]) - 39)
    for k in range(5):                                      # birds over the valley
        bx, by = 214 + k * 15 + (k % 2) * 6, 118 + (k * 7) % 19
        for dx in (-2, -1, 1, 2):
            p.put(bx + dx, by - (1 if abs(dx) == 1 else 0), (60, 36, 60))
        p.put(bx, by + 1, (60, 36, 60))
    p.vignette(0.6, (30, 10, 30))
    return p.buf


def paint_gameover():
    """The camp is overrun: a blood moon, the tent burning, the horde all around."""
    p = Painter(W, H, seed=31)
    p.sky([(10, 2, 6), (40, 6, 12), (90, 16, 18), (150, 40, 24)], 0, 270)
    p.stars(80, 150, warm=True)
    p.body(236, 74, 28, [(110, 20, 16), (170, 40, 28), (214, 70, 44), (236, 110, 70)],
           seed=5, glow=(90, 10, 6), glow_r=110, glow_s=0.6)
    p.clouds(14, 50, 170, (20, 4, 8), 1.0, lit=(150, 40, 30), light_x=236)
    far = p.ridge(23, 246, 50, [(90, 1.0), (30, 0.4)], (60, 14, 18), (40, 8, 12), depth=50,
                  rim=(150, 44, 30))
    p.fog(35, 236, 280, (130, 40, 30), 0.4)

    def hill(x):
        return -40 * math.exp(-((x - 140) / 120.0) ** 2)
    near = p.ridge(53, 336, 10, [(60, 1.0), (12, 0.3)], (26, 8, 10), (10, 3, 5), depth=60,
                   rim=(200, 80, 40), x_shape=hill)
    fire_x, fire_y = 140, int(near[140])          # left half: the results panel is on the right
    p.glow(fire_x, fire_y - 20, 150, (170, 70, 20), 0.85)
    # smoke columns rising from the burning tent
    rng = random.Random(9)
    for k in range(22):
        y = fire_y - 40 - k * 9
        x = fire_x + math.sin(k * 0.5) * (4 + k * 1.4) + k * 1.2
        p.glow(x, y, 10 + k * 1.3, (40, 20, 20), 0.6, steps=3)
    tent = tent_sil(70, 40, broken=True)
    p.stamp(tent.colored((30, 10, 10), (255, 150, 60), light=(0, -1), rim2=(150, 60, 30)),
            fire_x - 35, fire_y - 38)
    p.glow(fire_x + 4, fire_y - 26, 46, (160, 100, 40), 0.7)
    for fx, fy, size, seed in ((fire_x + 4, fire_y - 34, 34, 71), (fire_x - 18, fire_y - 20, 22, 72),
                               (fire_x + 22, fire_y - 16, 18, 73)):
        fl = flame_frames(1, size, seed)[0]
        p.stamp(fl, fx - fl.w // 2, fy + size // 3 - fl.h // 2)
    p.grass_edge(near, (8, 2, 4), density=0.5)
    # the horde closing in from both sides
    spots = [(48, 0.82), (80, 0.66), (106, 0.54), (178, 0.52), (210, 0.62), (248, 0.76),
             (292, 0.9), (14, 1.0), (340, 1.0)]
    for i, (x, scale) in enumerate(spots):
        h = int(36 + 60 * (scale - 0.5))
        facing = 1 if x < fire_x else -1
        sil = zombie_sil(h, random.Random(200 + i), pose=rng.uniform(-1, 1), facing=facing,
                         eye=(255, 220, 120))
        img = sil.colored((8, 2, 4), (230, 110, 50), light=(1 if x < fire_x else -1, 0),
                          rim2=(110, 40, 24))
        feet = near[min(W - 1, x)] + int((scale - 0.5) * 70) + 4
        p.stamp(img, x - img.w // 2, feet - img.h)
    # the survivor's rifle left on the ground
    for k in range(22):
        p.put(120 + k, H - 22 + k // 6, (20, 10, 10))
    p.vignette(1.0, (10, 0, 0))
    return p.buf


# ---------------------------------------------------------------- map postcards
PW, PH = 128, 96


def paint_postcard(index):
    rng = random.Random(60 + index)
    p = Painter(PW, PH, seed=60 + index)
    if index == 0:          # Meadow: moonlit field, a fence and the road
        p.sky([(8, 12, 34), (26, 30, 70), (60, 56, 104)], 0, 60)
        p.stars(50, 50)
        p.body(98, 20, 9, [(150, 150, 170), (226, 224, 214), (250, 248, 232)], seed=2,
               glow=(60, 70, 120), glow_r=36, glow_s=0.6)
        far = p.ridge(4, 62, 12, [(40, 1.0), (10, 0.3)], (32, 40, 70), (26, 32, 56), depth=20,
                      rim=(80, 90, 130))
        p.treeline(far, 18, 4, 9, (24, 30, 52), rim=(70, 80, 120), sink=2)
        near = p.ridge(5, 74, 6, [(50, 1.0)], (34, 62, 50), (14, 30, 26), depth=26,
                       rim=(80, 110, 100))
        p.road([(70, 70), (66, 78), (56, 86), (44, 97)], 26, 3, (70, 70, 84), edge=(50, 50, 64))
        for k in range(7):                                  # fence along the field
            fx = 8 + k * 8
            fy = 78 + k
            for yy in range(fy - 7, fy + 1):
                p.put(fx, yy, (50, 36, 30))
            if k < 6:
                for xx in range(fx, fx + 8):
                    p.put(xx, fy - 5 + (xx - fx) // 8, (66, 48, 38))
        for bx, by in ((98, 84), (110, 80)):               # hay bales in the field
            p.buf.ellipse(bx, by, 6, 4.5, (96, 82, 40))
            p.buf.ellipse(bx - 1, by - 1, 4.5, 3, (140, 120, 62))
            p.buf.rect(bx - 6, by - 1, 12, 1, (70, 58, 30))
        p.glow(84, 66, 10, (140, 90, 30), 0.7)
        p.put(84, 66, (255, 200, 120))
        p.grass_edge(near, (20, 40, 32), density=0.4, hmax=2)
    elif index == 1:        # Forest: misty pines and a trail into the dark
        p.sky([(10, 16, 22), (26, 40, 46), (60, 78, 80)], 0, 70)
        p.body(30, 18, 7, [(150, 160, 160), (220, 226, 220)], seed=3, glow=(40, 60, 60),
               glow_r=30, glow_s=0.5, crater=False)
        for layer, (base, col, rim) in enumerate([(56, (38, 56, 60), (70, 92, 96)),
                                                   (68, (24, 38, 40), (50, 70, 72)),
                                                   (82, (12, 22, 24), (34, 52, 52))]):
            tops = p.ridge(10 + layer, base, 4, [(30, 1.0)], col, col, depth=10)
            p.treeline(tops, 22 + layer * 4, 10 + layer * 6, 20 + layer * 10, col, sink=3)
            p.fog(20 + layer, base - 10, base + 6, (90, 110, 110), 0.35)
        p.road([(64, 80), (62, 86), (58, 97)], 18, 3, (34, 34, 30), edge=(28, 30, 28))
        for ex, ey in ((22, 80), (106, 76), (94, 86)):      # eyes in the trees
            p.put(ex, ey, (200, 255, 120))
            p.put(ex + 2, ey, (200, 255, 120))
    else:                   # Wasteland: red dawn, an empty highway, wrecks and poles
        p.sky([(40, 14, 22), (120, 40, 40), (220, 110, 60), (250, 190, 110)], 0, 62)
        p.body(40, 58, 12, [(255, 190, 90), (255, 230, 160)], seed=4, glow=(120, 50, 20),
               glow_r=44, glow_s=0.7, crater=False)
        far = p.ridge(30, 62, 10, [(50, 1.0), (12, 0.3)], (110, 50, 50), (90, 40, 44), depth=20,
                      rim=(240, 140, 90))
        p.ridge(31, 70, 3, [(40, 1.0)], (96, 60, 46), (60, 36, 30), depth=26)
        for yy in range(64, PH):                            # the highway, in perspective
            t = (yy - 64) / float(PH - 64)
            half = 3 + t * 46
            for xx in range(int(64 - half), int(64 + half) + 1):
                p.put(xx, yy, (46, 40, 44) if abs(xx - 64) < half - 1 else (90, 80, 70))
            if int(t * 12) % 2 == 0:
                for xx in range(64 - int(t * 1.5), 64 + int(t * 1.5) + 1):
                    p.put(xx, yy, (220, 180, 60))
        car = Sil(30, 12)                                   # a wreck on the shoulder
        car.poly([(0, 11), (2, 5), (8, 4), (12, 0), (22, 0), (26, 4), (29, 6), (29, 11)])
        p.stamp(car.colored((30, 16, 20), (240, 130, 80), light=(-1, -1)), 86, 74)
        for k in range(4):                                  # power poles and sagging wires
            x = 10 + k * 15
            top = 40 + k * 4
            for yy in range(top, top + 30 - k * 4):
                p.put(x, yy, (30, 14, 18))
            for xx in range(x - 3, x + 4):
                p.put(xx, top + 2, (30, 14, 18))
            if k < 3:
                nx, nt = x + 15, top + 4
                for xx in range(x, nx):
                    u = (xx - x) / 15.0
                    p.put(xx, int(top + 2 + (nt - top) * u + 3 * math.sin(math.pi * u)), (40, 20, 24))
        dead_tree(p, 116, 80, 30, (30, 14, 18), rng)
    p.vignette(0.7)
    return p.buf


# ---------------------------------------------------------------- story panels
SW, SH = 544, 288          # 1x; shown at 2x (1088 x 576) and panned slowly across the screen
CAMP_FIRE = (188, 248)     # the camp fire in intro panels 2-4 (flames are animated on top)
HELI = (272, 92, 150)      # end2: helicopter centre x, rotor y, rotor span (blades animated)
HELI3 = (348, 70, 54)      # end3: the helicopter flying away


def _road(p, vx, vy, left, right, asphalt, edge, dash=None):
    """A straight road from a vanishing point (vx, vy) to the bottom edge."""
    for y in range(int(vy), p.h):
        t = (y - vy) / float(p.h - vy)
        x0, x1 = vx + (left - vx) * t, vx + (right - vx) * t
        for x in range(int(x0), int(x1) + 1):
            p.put(x, y, edge if x - x0 < 1 + t * 2 or x1 - x < 1 + t * 2 else asphalt)
        if dash and int(t * 14 + t * t * 6) % 2 == 0:
            mid = (x0 + x1) / 2
            for x in range(int(mid - t * 2), int(mid + t * 2) + 1):
                p.put(x, y, dash)


def _sandbag(p, cx, cy, color, top):
    """One burlap sandbag seen from the front: a fat pillow with pinched, tied ends."""
    x0, y0 = int(cx) - 6, int(cy) - 3
    dark = tuple(int(c * 0.35) for c in color[:3])
    shade = tuple(int(c * 0.72) for c in color[:3])
    b = p.buf
    b.rect(x0 + 1, y0, 11, 7, dark)                          # outline, so bags read one by one
    b.rect(x0, y0 + 1, 13, 5, dark)
    b.rect(x0 + 2, y0 + 1, 9, 5, color)                      # the stuffed body
    b.rect(x0 + 1, y0 + 2, 11, 3, color)
    b.rect(x0 + 3, y0 + 1, 7, 1, top)                        # light on the top
    b.rect(x0 + 2, y0 + 5, 9, 1, shade)                      # shadow underneath
    for x in range(x0 + 3, x0 + 10, 2):                      # the stitched seam
        b.set(x, y0 + 3, shade)
    b.set(x0 + 1, y0 + 3, shade)                             # the tied ends
    b.set(x0 + 11, y0 + 3, shade)


def _sandbags(p, x0, y, count, color=(110, 96, 80), top=(150, 134, 110), curve=0.0):
    """A low wall of sandbags: a bottom row and a second row laid on top like bricks.
    curve > 0 bows the middle of the wall forward (toward the viewer)."""
    mid = (count - 1) / 2.0 or 1.0

    def bow(k):
        return curve * (1 - ((k - mid) / mid) ** 2)
    for k in range(count):
        _sandbag(p, x0 + k * 13, y + bow(k), color, top)
    for k in range(count - 1):
        kk = k + 0.5
        _sandbag(p, x0 + kk * 13, y - 4 + bow(kk), color, top)


def _camp(p, mode):
    """Intro panels 2-4: the meadow camp at dusk, asleep at night, and waking up."""
    if mode == "dusk":
        p.sky([(36, 36, 84), (110, 74, 124), (220, 120, 96), (250, 186, 116)], 0, 180)
        p.clouds(91, 30, 120, (210, 120, 120), 0.7, lit=(255, 210, 150), light_x=440)
        p.glow(440, 178, 150, (110, 60, 20), 0.6)
        p.body(440, 178, 18, [(255, 170, 70), (255, 220, 130), (255, 246, 200)], seed=3, crater=False)
        far = (110, 74, 110), (90, 60, 96), (255, 190, 130), (170, 110, 120)
        mid = (60, 44, 70), (52, 38, 62), (220, 140, 100)
        ground = (70, 62, 64), (34, 30, 40), (250, 180, 120), (44, 38, 48)
        fogc, tent_rim, guard_rim = (255, 190, 150), (255, 190, 130), (255, 200, 140)
    else:
        dark = mode == "wake"
        p.sky([(4, 6, 16), (10, 14, 36), (24, 26, 60), (44, 40, 80)], 0, 190)
        p.stars(150 if not dark else 60, 170)
        if not dark:
            p.body(90, 52, 16, [(150, 150, 170), (226, 224, 214), (250, 248, 232)], seed=7,
                   glow=(60, 70, 120), glow_r=70, glow_s=0.5)
        p.clouds(92, 20, 130, (14, 16, 34) if dark else (26, 30, 64), 1.0 if dark else 0.6,
                 lit=(90, 96, 140), light_x=90)
        far = (30, 28, 60), (24, 22, 48), (90, 90, 140), (50, 50, 90)
        mid = (18, 20, 40), (16, 17, 34), (40, 44, 76)
        ground = (22, 26, 34), (8, 9, 16), (60, 66, 100), (12, 14, 22)
        fogc, tent_rim, guard_rim = (70, 72, 116), (210, 120, 60), (220, 130, 70)
    p.ridge(93, 196, 36, [(90, 1.0), (30, 0.4)], far[0], far[1], depth=40, rim=far[2], light=1,
            lit=far[3])
    p.fog(94, 182, 210, fogc, 0.4)
    tops = p.ridge(95, 216, 14, [(60, 1.0), (20, 0.4)], mid[0], mid[1], depth=30, rim=mid[2])
    p.treeline(tops, 90, 6, 20, mid[1], rim=mid[2], rim_dir=1, sink=3)

    def hill(x):
        return -16 * math.exp(-((x - 160) / 120.0) ** 2)
    near = p.ridge(96, 246, 6, [(60, 1.0), (14, 0.3)], ground[0], ground[1], depth=50,
                   rim=ground[2], x_shape=hill)
    p.grass_edge(near, ground[3], density=0.5, hmax=3)
    fx, fy = CAMP_FIRE
    for k in range(6):                                       # fence posts along the old road
        x = 330 + k * 34
        top = int(near[min(SW - 1, x)])
        for y in range(top - 12, top + 2):
            p.put(x, y, ground[3])
        for xx in range(x, x + 34):
            p.put(xx, top - 8, ground[3])
    tent = tent_sil(86, 54)
    p.stamp(tent.colored(ground[3] if mode != "dusk" else (70, 50, 50), tent_rim, light=(1, 0),
                         rim2=tuple(c // 2 for c in tent_rim)), 70, fy - 52)
    if mode != "dusk":
        lx, ly = 70 + tent.door[0], fy - 52 + tent.door[1]
        p.buf.rect(lx - 1, ly, 3, 4, (230, 160, 80))          # lantern in the door
        p.glow(lx, ly, 18 if mode == "night" else 10, (110, 70, 30), 0.6)
    for k in range(12):                                      # logs round the fire
        p.buf.rect(fx - 18 + k, fy + 2, 1, 2, (60, 36, 24))
        p.buf.rect(fx + 7 + k, fy + 3, 1, 2, (60, 36, 24))
    if mode == "wake":
        p.glow(fx, fy - 2, 24, (130, 40, 10), 0.8)            # just embers left
        for k in range(5):
            p.put(fx - 3 + k, fy + 1, (230, 90, 30) if k % 2 else (150, 40, 20))
    else:
        p.glow(fx, fy - 6, 70, (170, 90, 30), 0.7)
        p.glow(fx, fy - 6, 22, (120, 70, 20), 0.8)
    _sandbags(p, 30, fy + 20, 19, (124, 100, 72) if mode == "dusk" else (44, 42, 50),
              (176, 150, 110) if mode == "dusk" else (78, 80, 100), curve=5)
    if mode == "dusk":
        guard = survivor_sil(50, facing=-1, rest=True)
        p.stamp(guard.colored((30, 22, 30), guard_rim, light=(1, 0), rim2=(130, 90, 80)), 212, fy - 48)
        for k in range(4):
            bx, by = 300 + k * 16, 70 + (k * 7) % 13
            for dx in (-2, -1, 1, 2):
                p.put(bx + dx, by - (1 if abs(dx) == 1 else 0), (60, 40, 60))
    elif mode == "night":
        sleeper = sleeper_sil(52)
        p.stamp(sleeper.colored((30, 24, 30), guard_rim, light=(-1, -1)), fx + 18, fy - 14)
    else:
        sitter = sitter_sil(40, facing=1)
        p.stamp(sitter.colored((10, 10, 16), (150, 60, 30), light=(-1, 0)), fx + 14, fy - 38)
        p.fog(97, 196, 250, (60, 62, 100), 0.5)
        rng = random.Random(14)
        for i in range(16):                                  # the dead on the road, in the fog
            x = 290 + rng.uniform(0, 250)
            depth = rng.random()
            h = int(12 + depth * 20)
            sil = zombie_sil(h, random.Random(300 + i), pose=rng.uniform(-1, 1))
            img = sil.colored((10, 10, 18), (60, 66, 100), light=(1, -1))
            p.stamp(img, x - img.w // 2, 208 + depth * 30 - img.h)


def paint_intro1():
    """The cities burn on the horizon; the survivor walks away down a highway of wrecks."""
    p = Painter(SW, SH, seed=81)
    p.sky([(6, 4, 14), (26, 12, 28), (80, 26, 36), (170, 70, 40)], 0, 196)
    p.stars(70, 110, warm=True)
    p.glow(380, 205, 240, (110, 40, 10), 0.6)
    p.clouds(82, 30, 120, (40, 14, 20), 0.8, lit=(200, 90, 50), light_x=380)
    rng = random.Random(5)
    x = 150
    base = 212                                               # behind the hills, not on top
    towers = []
    while x < SW:                                            # the skyline, windows still lit
        bw, bh = rng.randint(10, 26), rng.randint(14, 66)
        towers.append((x, bw, bh))
        for yy in range(base - bh, 240):                     # the ridge covers the bottoms
            for xx in range(x, x + bw):
                p.put(xx, yy, (24, 12, 18))
        if rng.random() < 0.25:
            for yy in range(base - bh - rng.randint(4, 10), base - bh):
                p.put(x + bw // 2, yy, (24, 12, 18))
        for wy in range(base - bh + 3, base + 2, 4):
            for wx in range(x + 2, x + bw - 2, 3):
                if rng.random() < 0.16:
                    p.put(wx, wy, (230, 150, 70) if rng.random() < 0.7 else (255, 220, 140))
        x += bw + rng.randint(0, 3)
    # a few towers burn: whole floors of windows on fire, smoke pouring off the roofs
    frng = random.Random(9)
    for i, aim in enumerate((205, 290, 380, 470)):
        tower = min((t for t in towers if t[2] >= 26 and t[1] >= 12),
                    key=lambda t: abs(t[0] + t[1] / 2 - aim))
        towers.remove(tower)                                 # never the same tower twice
        bx, bw, bh = tower
        top = base - bh
        p.smoke(bx + bw / 2, top - 2, 150, (40, 18, 22), 0.6, seed=i)
        rows = list(range(top + 3, base + 2, 4))
        first = frng.randint(1, max(1, len(rows) // 2))      # the fire has taken a few floors
        burning = rows[first:first + frng.randint(2, 4)]
        mid = (burning[0] + burning[-1]) / 2
        p.glow(bx + bw / 2, mid, bw * 0.9 + 14, (200, 80, 20), 0.95)
        for wy in burning:
            for wx in range(bx + 2, bx + bw - 2, 3):
                hot = frng.random()
                p.put(wx, wy, (255, 230, 140) if hot < 0.35 else (255, 150, 50))
                p.put(wx + 1, wy, (230, 100, 30))
                p.put(wx, wy + 1, (200, 70, 20))
                # flames lick up out of the windows, tallest on the top burning floor
                lick = frng.randint(1, 3) if wy == burning[0] else (1 if hot < 0.6 else 0)
                for k in range(1, lick + 1):
                    p.put(wx + (k == 3), wy - k, ((255, 170, 60), (240, 110, 30), (190, 60, 20))[k - 1])
    p.ridge(83, 214, 10, [(60, 1.0)], (18, 8, 14), (12, 6, 10), depth=20, rim=(130, 50, 30))
    p.ridge(84, 238, 5, [(40, 1.0)], (22, 12, 16), (8, 6, 8), depth=50, rim=(150, 60, 30))
    _road(p, 300, 214, 20, 470, (30, 22, 28), (60, 40, 40), dash=(150, 110, 50))
    for i, (cx, cy, w) in enumerate(((326, 226, 20), (352, 238, 34), (250, 252, 46), (420, 272, 70))):
        car = car_sil(w)
        p.stamp(car.colored((10, 6, 8), (220, 110, 60), light=(1, -1), rim2=(90, 40, 30)),
                cx - w // 2, cy - car.m.h)
    for i in range(4):                                       # the dead, far off on the road
        z = zombie_sil(14, random.Random(400 + i), facing=1)
        img = z.colored((14, 8, 12), (160, 70, 40), light=(1, -1))
        p.stamp(img, 300 + i * 9, 216 - img.h + i)
    guard = survivor_sil(52, facing=-1, rest=True)
    p.stamp(guard.colored((12, 8, 12), (240, 130, 60), light=(1, 0), rim2=(110, 50, 30)), 120, 232)
    p.vignette(0.9, (6, 0, 4))
    return p.buf


def paint_intro2():
    p = Painter(SW, SH, seed=82)
    _camp(p, "dusk")
    p.vignette(0.6, (30, 10, 30))
    return p.buf


def paint_intro3():
    p = Painter(SW, SH, seed=83)
    _camp(p, "night")
    p.vignette(0.8)
    return p.buf


def paint_intro4():
    p = Painter(SW, SH, seed=84)
    _camp(p, "wake")
    p.vignette(1.0)
    return p.buf


def paint_intro5():
    """Close up: the survivor with the rifle up, the horde coming out of the fog."""
    p = Painter(SW, SH, seed=85)
    p.sky([(4, 6, 16), (12, 14, 36), (30, 30, 66), (50, 44, 84)], 0, 200)
    p.stars(90, 150)
    p.body(470, 60, 22, [(150, 150, 170), (226, 224, 214), (250, 248, 232)], seed=9,
           glow=(60, 70, 120), glow_r=100, glow_s=0.55)
    p.clouds(98, 70, 110, (20, 22, 48), 0.8, lit=(130, 136, 180), light_x=470)
    p.ridge(99, 210, 30, [(80, 1.0), (24, 0.4)], (26, 26, 54), (20, 20, 42), depth=40,
            rim=(90, 90, 140), lit=(50, 52, 92))
    p.fog(100, 196, 236, (70, 72, 116), 0.5)
    p.ridge(101, 250, 6, [(50, 1.0)], (16, 18, 30), (6, 7, 14), depth=40, rim=(50, 56, 90))
    rng = random.Random(15)
    horde = sorted([(rng.uniform(150, 540), rng.random()) for _ in range(16)], key=lambda z: z[1])
    for i, (x, depth) in enumerate(horde):                  # far ones first
        h = int(26 + depth * 90)
        z = zombie_sil(h, random.Random(500 + i), pose=rng.uniform(-1, 1))
        fill = (int(26 - depth * 18),) * 2 + (int(44 - depth * 30),)
        img = z.colored(fill, (int(60 + depth * 50), int(66 + depth * 54), int(100 + depth * 60)),
                        light=(1, -1), rim2=(30, 32, 50) if depth > 0.6 else None)
        p.stamp(img, x - img.w // 2, 232 + depth * 50 - img.h)
    p.fog(102, 240, 288, (60, 62, 100), 0.45)
    # first person: the sandbag wall right in front, the rifle resting on it
    for k in range(9):
        x, y = k * 66 - 10 + (k % 2) * 20, 270 + (k % 2) * 6
        p.buf.ellipse(x, y, 40, 17, (10, 10, 18))
        p.buf.ellipse(x - 2, y - 2, 37, 14, (24, 24, 38))
        p.buf.rect(x - 26, y - 13, 44, 1, (80, 86, 124))
    gun = Sil(260, 110)
    gun.poly([(0, 110), (0, 86), (70, 60), (96, 58), (104, 66), (30, 110)])     # stock and grip
    gun.poly([(90, 56), (170, 30), (176, 40), (100, 68)])                        # body
    gun.line(170, 34, 250, 8, 4)                                                 # barrel
    gun.poly([(112, 40), (150, 27), (153, 33), (115, 46)])                       # scope
    gun.poly([(130, 52), (140, 49), (150, 70), (141, 72)])                       # magazine
    p.stamp(gun.colored((6, 6, 12), (120, 130, 180), light=(1, -1), rim2=(40, 44, 70)), 30, 180)
    p.vignette(0.9)
    return p.buf


def _dawn(p, keys, sun, sun_r):
    p.sky(keys, 0, 196)
    p.clouds(103, 40, 130, (230, 130, 120), 0.7, lit=(255, 220, 160), light_x=sun[0])
    p.glow(sun[0], sun[1], 200, (120, 70, 20), 0.7)
    for k in range(13):                                      # light shafts
        a = math.pi * (1.04 + k * 0.073)
        for r in range(sun_r + 10, 320):
            x, y = sun[0] + math.cos(a) * r, sun[1] + math.sin(a) * r
            p.mixin(x, y, (255, 232, 190), 0.13 * (1 - r / 320.0) * (k % 2 + 0.4))
    p.body(sun[0], sun[1], sun_r, [(255, 170, 70), (255, 214, 120), (255, 242, 190), (255, 252, 232)],
           seed=3, crater=False)


def paint_end1():
    """Sunrise over the highway junction: the dead have stopped coming."""
    p = Painter(SW, SH, seed=86)
    _dawn(p, [(60, 60, 120), (170, 100, 120), (250, 150, 90), (255, 214, 140)], (300, 200), 26)
    p.ridge(104, 206, 16, [(70, 1.0), (20, 0.3)], (140, 86, 100), (120, 74, 90), depth=20,
            rim=(255, 200, 140))
    p.ridge(105, 214, 2, [(40, 1.0)], (130, 84, 70), (70, 42, 44), depth=74)
    for y in range(234, 246):                                # the crossing road
        for x in range(SW):
            p.put(x, y, (74, 56, 60) if 235 < y < 245 else (110, 80, 70))
    _road(p, 300, 212, 40, 560, (70, 52, 58), (120, 90, 80), dash=(230, 190, 90))
    rng = random.Random(16)
    for i in range(12):                                      # the fallen, on the road
        x, y = rng.uniform(150, 520), rng.uniform(232, 284)
        s = 0.6 + (y - 230) / 60.0
        p.buf.ellipse(x, y, 7 * s, 2.2 * s, (40, 24, 30))
        p.buf.line(x + 5 * s, y, x + 10 * s, y - 2 * s, (40, 24, 30), max(1, 1.4 * s))
        p.buf.circle(x - 7 * s, y - 1, 1.8 * s, (40, 24, 30))
    for i, (sx, sy) in enumerate(((380, 238), (460, 262), (230, 248))):
        p.smoke(sx, sy, 90, (120, 90, 100), 0.4, seed=10 + i)
    _sandbags(p, 30, 262, 11, (120, 100, 80), (170, 150, 120))
    tent = tent_sil(54, 34)
    p.stamp(tent.colored((70, 44, 50), (255, 200, 140), light=(1, 0), rim2=(160, 110, 90)), 50, 228)
    guard = survivor_sil(44, facing=1, rest=True)
    p.stamp(guard.colored((40, 24, 32), (255, 210, 150), light=(1, 0), rim2=(150, 100, 90)), 140, 228)
    p.vignette(0.5, (40, 10, 30))
    return p.buf


def paint_end2():
    """The rescue helicopter comes in out of the sun."""
    p = Painter(SW, SH, seed=87)
    _dawn(p, [(90, 110, 170), (220, 150, 120), (255, 200, 130), (255, 236, 180)], (272, 170), 32)
    p.ridge(106, 214, 22, [(70, 1.0), (20, 0.3)], (150, 100, 110), (130, 86, 96), depth=20,
            rim=(255, 220, 160))
    p.ridge(107, 240, 4, [(40, 1.0)], (120, 82, 70), (70, 46, 46), depth=48)
    for k in range(10):                                      # dust kicked up by the rotors
        p.haze(200 + k * 16, 246 - (k % 3) * 4, 16 + (k % 4) * 4, (230, 190, 150), 0.35)
    hx, hy, span = HELI
    heli = heli_sil(150)
    hb = heli.colored((44, 28, 34), (255, 226, 170), light=(0, -1), rim2=(140, 100, 90))
    top = hy - int(heli.m.h * 0.55 - heli.m.h * 0.32)
    p.stamp(hb, hx - 150 * 0.3, top)
    for x in range(int(hx - span / 2 - 2), int(hx + span / 2 + 2)):   # rotor blur
        for dy in (-1, 0, 1):
            p.mixin(x, hy + dy, (60, 40, 44), 0.35 if dy else 0.55)
    guard = survivor_sil(30, facing=1, rest=True, waving=True)
    p.stamp(guard.colored((50, 30, 36), (255, 220, 170), light=(1, 0)), 330, 226)
    _sandbags(p, 380, 256, 8, (120, 100, 80), (170, 150, 120))
    p.vignette(0.5, (40, 20, 30))
    return p.buf


def paint_end3():
    """Morning: the helicopter flies away over the hills."""
    p = Painter(SW, SH, seed=88)
    p.sky([(60, 100, 180), (130, 166, 220), (230, 210, 180), (255, 226, 170)], 0, 200)
    p.clouds(108, 30, 130, (240, 240, 250), 0.7, lit=(255, 255, 255), light_x=150)
    p.glow(120, 190, 160, (100, 70, 30), 0.5)
    layers = [(170, (120, 140, 170), (150, 170, 200)), (200, (80, 110, 110), (110, 140, 140)),
              (236, (50, 80, 60), (90, 120, 90))]
    for i, (base, col, rim) in enumerate(layers):
        tops = p.ridge(109 + i, base, 24 - i * 6, [(80, 1.0), (24, 0.4)], col,
                       tuple(int(c * 0.8) for c in col), depth=40, rim=rim)
        if i:
            p.treeline(tops, 50 + i * 30, 4 + i * 3, 10 + i * 6, tuple(int(c * 0.85) for c in col),
                       rim=rim, rim_dir=-1, sink=2)
        p.fog(112 + i, base - 8, base + 10, (230, 220, 210), 0.35)
    p.smoke(92, 222, 60, (160, 160, 170), 0.35, drift=0.6, seed=3)     # a camp far behind
    hx, hy, span = HELI3
    heli = heli_sil(54)
    hb = heli.colored((40, 44, 60), (220, 230, 250), light=(0, -1))
    p.stamp(hb, hx - 54 * 0.3, hy - int(heli.m.h * 0.23))
    for x in range(int(hx - span / 2), int(hx + span / 2)):
        p.mixin(x, hy, (40, 44, 60), 0.5)
    p.vignette(0.4, (20, 30, 50))
    return p.buf


# ---------------------------------------------------------------- between the maps
RANGER_FIRE = (236, 254)   # trip1b: the fire in front of the ranger cabin
JUNCTION_FIRE = (140, 262) # trip2b: the fire inside the sandbag ring at the junction


def _fallen(p, rng, n, x0, x1, y0, y1, color):
    """Dead zombies lying on the ground (bigger the nearer they are)."""
    for _ in range(n):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        s = 0.6 + (y - y0) / max(1.0, y1 - y0)
        p.buf.ellipse(x, y, 7 * s, 2.2 * s, color)
        p.buf.line(x + 5 * s, y, x + 10 * s, y - 2 * s, color, max(1, 1.4 * s))
        p.buf.circle(x - 7 * s, y - 1, 1.8 * s, color)


def _birds(p, pts, color):
    for bx, by in pts:
        for dx in (-2, -1, 1, 2):
            p.put(bx + dx, by - (1 if abs(dx) == 1 else 0), color)


def paint_trip1a():
    """Morning after night one: the meadow camp in pieces, the survivor heading for the forest."""
    p = Painter(SW, SH, seed=89)
    p.sky([(70, 84, 140), (150, 130, 170), (236, 170, 150), (255, 216, 170)], 0, 190)
    p.clouds(113, 20, 110, (230, 170, 170), 0.6, lit=(255, 230, 190), light_x=120)
    p.glow(110, 192, 170, (110, 70, 30), 0.6)
    p.body(110, 192, 15, [(255, 180, 90), (255, 224, 150), (255, 248, 210)], seed=4, crater=False)
    p.ridge(114, 188, 30, [(90, 1.0), (30, 0.4)], (110, 104, 150), (90, 86, 126), depth=40,
            rim=(255, 210, 170), light=-1, lit=(170, 140, 160))

    def forest(x):                                         # the forest hills rise on the right
        return -26 / (1 + math.exp(-(x - 360) / 40.0))
    tops = p.ridge(115, 212, 10, [(60, 1.0), (20, 0.4)], (56, 62, 80), (44, 48, 66), depth=30,
                   rim=(220, 170, 150), x_shape=forest)
    p.treeline(tops, 50, 5, 12, (44, 48, 66), sink=3, x0=0, x1=300)
    p.treeline(tops, 160, 10, 30, (36, 40, 58), rim=(200, 150, 140), rim_dir=-1, sink=3, x0=300)
    p.fog(116, 196, 226, (240, 210, 200), 0.5)

    def hill(x):
        return -10 * math.exp(-((x - 130) / 120.0) ** 2)
    near = p.ridge(117, 244, 5, [(60, 1.0), (14, 0.3)], (110, 112, 96), (50, 52, 50), depth=50,
                   rim=(255, 220, 170), x_shape=hill)
    p.grass_edge(near, (70, 72, 64), density=0.5, hmax=3)
    tent = tent_sil(80, 46, broken=True)
    p.stamp(tent.colored((86, 64, 64), (255, 210, 160), light=(-1, 0), rim2=(150, 110, 100)), 40, 206)
    fx, fy = 150, 250
    for k in range(12):                                     # the burnt-out fire, still smoking
        p.buf.rect(fx - 12 + k * 2, fy + (k % 3), 2, 2, (50, 36, 30))
    p.put(fx, fy - 1, (200, 90, 40))
    p.put(fx + 3, fy, (170, 60, 30))
    p.smoke(fx, fy - 4, 130, (180, 170, 180), 0.45, drift=1.6, seed=21)
    rng = random.Random(31)
    for k in range(9):                                      # sandbags knocked about
        x, y = 20 + k * 22 + rng.uniform(-4, 4), 262 + rng.uniform(-3, 6)
        p.buf.ellipse(x, y, 7, 3.5, (40, 34, 34))
        p.buf.ellipse(x, y - 0.5, 6, 2.8, (130, 112, 92))
        p.buf.rect(x - 4, y - 2, 7, 1, (180, 160, 130))
    _fallen(p, random.Random(32), 10, 90, 420, 250, 284, (50, 40, 46))
    guard = survivor_sil(46, facing=1, rest=True)
    p.stamp(guard.colored((44, 36, 44), (255, 220, 170), light=(-1, 0), rim2=(150, 120, 110)), 300, 216)
    _birds(p, [(250, 60), (266, 68), (280, 58), (300, 72)], (70, 60, 90))
    p.vignette(0.5, (40, 30, 60))
    return p.buf


def paint_trip1b():
    """Night two begins: the old ranger camp in the pines at sunset, Kate's tower on the ridge."""
    p = Painter(SW, SH, seed=90)
    p.sky([(30, 22, 60), (90, 44, 80), (200, 90, 70), (250, 160, 90)], 0, 200)
    p.stars(40, 70, warm=True)
    p.clouds(118, 40, 130, (120, 50, 70), 0.7, lit=(255, 170, 110), light_x=280)
    p.glow(290, 205, 190, (130, 60, 20), 0.6)
    ridge = p.ridge(119, 186, 34, [(110, 1.0), (30, 0.4)], (60, 36, 64), (44, 28, 50), depth=40,
                    rim=(255, 150, 100), lit=(110, 56, 70))
    tx = 404                                                 # Kate's radio tower on the ridge
    ty = int(ridge[tx])
    for y in range(ty - 30, ty + 1):
        half = (y - (ty - 30)) / 30.0 * 3
        p.put(tx - half, y, (40, 24, 40))
        p.put(tx + half, y, (40, 24, 40))
        if y % 5 == 0:
            for x in range(int(tx - half), int(tx + half) + 1):
                p.put(x, y, (40, 24, 40))
    p.put(tx, ty - 31, (40, 24, 40))
    p.glow(tx, ty - 32, 10, (200, 30, 20), 0.9)
    p.put(tx, ty - 32, (255, 80, 60))
    p.fog(120, 190, 222, (200, 110, 110), 0.4)
    tops = p.ridge(121, 222, 8, [(60, 1.0), (20, 0.4)], (34, 24, 40), (24, 18, 30), depth=30,
                   rim=(230, 120, 80))
    p.treeline(tops, 130, 12, 34, (24, 18, 30), rim=(200, 100, 70), rim_dir=1, sink=3)
    near = p.ridge(122, 262, 3, [(60, 1.0)], (46, 36, 40), (16, 12, 18), depth=30, rim=(200, 120, 80))
    p.grass_edge(near, (30, 24, 30), density=0.4, hmax=3)
    cabin = Sil(96, 64)                                      # the old ranger cabin
    cabin.poly([(4, 30), (48, 4), (92, 30)])                 # roof
    cabin.rect(12, 28, 72, 36)
    cabin.rect(66, 8, 7, 16)                                 # chimney
    p.stamp(cabin.colored((30, 22, 28), (255, 150, 90), light=(1, -1), rim2=(120, 70, 60)), 140, 200)
    p.buf.rect(166, 236, 10, 8, (255, 190, 100))             # a lit window
    p.buf.rect(170, 236, 1, 8, (120, 70, 40))
    p.glow(171, 240, 22, (110, 70, 20), 0.6)
    tower = Sil(40, 110)                                     # the fire lookout tower
    tower.line(6, 109, 14, 24, 2)
    tower.line(34, 109, 26, 24, 2)
    tower.line(8, 90, 32, 60, 1.5)
    tower.line(32, 90, 8, 60, 1.5)
    tower.line(11, 60, 29, 34, 1.5)
    tower.line(29, 60, 11, 34, 1.5)
    tower.rect(8, 14, 24, 12)                                # the cab
    tower.poly([(4, 15), (20, 4), (36, 15)])
    p.stamp(tower.colored((26, 18, 26), (255, 140, 90), light=(1, -1)), 70, 154)
    fx, fy = RANGER_FIRE
    p.glow(fx, fy - 6, 60, (170, 90, 30), 0.7)
    p.glow(fx, fy - 6, 20, (120, 70, 20), 0.8)
    for k in range(12):
        p.buf.rect(fx - 16 + k, fy + 2, 1, 2, (60, 36, 24))
        p.buf.rect(fx + 5 + k, fy + 3, 1, 2, (60, 36, 24))
    guard = survivor_sil(46, facing=-1, rest=True)
    p.stamp(guard.colored((26, 18, 26), (255, 180, 110), light=(-1, 0), rim2=(130, 80, 60)), 300, 216)
    for x, h in ((8, 200), (38, 170), (510, 210), (536, 180), (486, 120)):   # pines framing it
        pine(p, x, 300, h, (8, 6, 12), rim=(120, 60, 50), rim_dir=1 if x < 272 else -1)
    p.vignette(0.8, (10, 4, 14))
    return p.buf


def truck_sil(w, overturned=False):
    """A box truck; overturned = on its side with the wheels toward the viewer."""
    h = int(w * 0.45)
    s = Sil(w, h)
    if overturned:
        s.poly([(0, h - 1), (2, h * 0.3), (w * 0.7, h * 0.22), (w * 0.72, h * 0.12),
                (w - 1, h * 0.2), (w - 1, h - 1)])
        for wx in (0.16, 0.3, 0.84):
            s.blob(w * wx, h * 0.3, w * 0.07, h * 0.16)
    else:
        s.rect(0, h * 0.05, w * 0.66, h * 0.72)                    # cargo box
        s.poly([(w * 0.68, h * 0.3), (w * 0.86, h * 0.3), (w - 1, h * 0.55), (w - 1, h * 0.8),
                (w * 0.68, h * 0.8)])                               # cab
        for wx in (0.14, 0.5, 0.84):
            s.blob(w * wx, h * 0.84, w * 0.07)
    return s


def paint_trip2a():
    """The dead highway into the wasteland at sunset: mesas, wrecks, telephone poles."""
    p = Painter(SW, SH, seed=91)
    _dawn(p, [(60, 40, 90), (170, 80, 90), (250, 130, 60), (255, 200, 110)], (150, 186), 30)

    def mesas(x):                                          # flat-topped buttes on the horizon
        out = 0.0
        for cx, half, height in ((90, 40, 34), (330, 60, 24), (470, 26, 40)):
            d = abs(x - cx) - half
            out -= height * (1.0 if d < 0 else max(0.0, 1 - d / 10.0))
        return out
    p.ridge(123, 200, 4, [(50, 1.0)], (110, 56, 64), (90, 46, 56), depth=24, rim=(255, 180, 110),
            x_shape=mesas)
    p.haze(150, 200, 120, (255, 170, 100), 0.35)
    ground = p.ridge(124, 214, 3, [(60, 1.0)], (170, 110, 80), (90, 54, 50), depth=74,
                     rim=(255, 200, 140))
    rng = random.Random(33)
    for _ in range(260):                                    # pebbles and cracks in the sand
        x, y = rng.uniform(0, SW), rng.uniform(220, SH)
        p.mixin(x, y, (60, 36, 36), 0.5)
    _road(p, 300, 212, 80, 600, (64, 48, 56), (120, 90, 80), dash=(230, 190, 90))
    for k in range(7):                                      # telephone poles, wires sagging
        t = (k + 1) / 7.0
        x = 300 + (40 - 300) * t ** 1.6 * 1.0
        base = 212 + (SH - 212) * t ** 1.6
        h = 6 + 110 * t ** 1.6
        for y in range(int(base - h), int(base)):
            for dx in range(max(1, int(t * 4))):
                p.put(x + dx, y, (40, 24, 32))
        for dx in range(-int(h * 0.12), int(h * 0.12) + 1):
            p.put(x + dx, base - h + 2, (40, 24, 32))
        if k:
            px, pb, ph = prev
            for i in range(41):
                u = i / 40.0
                xx = px + (x - px) * u
                yy = (pb - ph + 2) + ((base - h + 2) - (pb - ph + 2)) * u + math.sin(u * math.pi) * h * 0.08
                p.put(xx, yy, (60, 34, 40))
        prev = (x, base, h)
    for (cx, cy, w, over) in ((360, 228, 40, False), (420, 248, 70, True), (210, 262, 56, False)):
        sil = truck_sil(w, over) if w > 50 or over else car_sil(w)
        p.stamp(sil.colored((50, 30, 36), (255, 180, 120), light=(-1, -1), rim2=(140, 80, 70)),
                cx - w // 2, cy - sil.m.h)
    dead_tree(p, 490, 230, 60, (50, 30, 36), random.Random(7))
    guard = survivor_sil(34, facing=1, rest=True)
    p.stamp(guard.colored((50, 30, 38), (255, 200, 140), light=(-1, 0)), 316, 222)
    _birds(p, [(380, 60), (396, 54), (410, 66)], (60, 30, 40))
    p.vignette(0.6, (40, 10, 30))
    return p.buf


def paint_trip2b():
    """The last night begins: the camp at the highway junction, dust rising on both horizons."""
    p = Painter(SW, SH, seed=92)
    p.sky([(24, 10, 30), (80, 20, 40), (180, 50, 40), (240, 110, 60)], 0, 200)
    p.stars(40, 70, warm=True)
    p.clouds(125, 30, 120, (90, 20, 40), 0.8, lit=(255, 130, 90), light_x=272)
    p.glow(272, 210, 220, (140, 40, 20), 0.6)
    p.ridge(126, 202, 14, [(70, 1.0), (20, 0.3)], (70, 24, 36), (54, 20, 30), depth=24,
            rim=(255, 120, 80))
    for i, (cx, d) in enumerate(((40, 1), (500, -1))):     # dust: the dead coming from both sides
        for k in range(8):
            p.haze(cx + d * k * 14, 200 - k * 4, 26 + k * 4, (190, 90, 60), 0.6)
        for k in range(7):
            z = zombie_sil(12, random.Random(600 + i * 10 + k), facing=d)
            img = z.colored((30, 10, 18), (230, 110, 70), light=(1, -1))
            p.stamp(img, cx + d * k * 11 - img.w // 2, 212 - img.h + (k % 2))
    p.ridge(127, 212, 2, [(40, 1.0)], (110, 50, 46), (50, 22, 30), depth=76)
    for y in range(226, 238):                                # the crossing road
        for x in range(SW):
            p.put(x, y, (50, 30, 38) if 227 < y < 237 else (90, 50, 50))
        if 231 <= y <= 232:
            for x in range(0, SW, 18):
                for dx in range(8):
                    p.put(x + dx, y, (200, 150, 70))
    _road(p, 272, 212, 120, 470, (50, 30, 38), (90, 50, 50), dash=(200, 150, 70))
    fx, fy = JUNCTION_FIRE
    p.glow(fx, fy - 6, 70, (170, 80, 30), 0.7)
    p.glow(fx, fy - 6, 22, (120, 60, 20), 0.8)
    for k in range(12):
        p.buf.rect(fx - 16 + k, fy + 2, 1, 2, (50, 26, 24))
        p.buf.rect(fx + 5 + k, fy + 3, 1, 2, (50, 26, 24))
    tent = tent_sil(70, 42)
    p.stamp(tent.colored((60, 24, 34), (255, 140, 90), light=(1, 0), rim2=(130, 60, 50)), 26, fy - 40)
    _sandbags(p, 14, fy + 18, 17, (90, 60, 56), (150, 100, 80))
    guard = survivor_sil(48, facing=1)
    p.stamp(guard.colored((30, 12, 20), (255, 150, 90), light=(-1, 0), rim2=(130, 60, 50)), 176, fy - 46)
    for x, y, w in ((440, 256, 46), (330, 224, 26)):
        car = car_sil(w)
        p.stamp(car.colored((30, 12, 20), (255, 120, 80), light=(1, -1)), x - w // 2, y - car.m.h)
    p.vignette(0.9, (14, 0, 8))
    return p.buf


def kate_portrait(talking=False):
    """Ranger Kate on the radio: campaign hat, headset, ponytail, on a green screen."""
    S_ = 36
    b = PixelBuffer(S_, S_, fill=(10, 30, 24))
    for y in range(S_):                                      # radio screen with scanlines
        for x in range(S_):
            g = 30 + int(14 * (1 - abs(x - 18) / 18.0)) - (6 if y % 2 else 0)
            b.set(x, y, (8, g, int(g * 0.8)))
    skin, shade_, hair = (226, 182, 150), (190, 140, 116), (110, 66, 36)
    khaki, khaki_d = (150, 140, 92), (110, 100, 64)
    b.polygon([(4, 36), (8, 29), (28, 29), (32, 36)], khaki)            # shoulders
    b.polygon([(14, 29), (18, 34), (22, 29)], khaki_d)                 # collar
    b.rect(24, 31, 2, 2, (230, 190, 70))                               # badge
    b.ellipse(25, 22, 5, 9, hair)                                       # ponytail behind
    b.rect(15, 25, 7, 5, shade_)                                        # neck
    b.ellipse(18, 19, 7.5, 9, skin)
    b.ellipse(21, 20, 4, 8, shade_)                                     # shaded side
    b.ellipse(18.5, 19, 6, 8.5, skin)
    b.rect(11, 11, 15, 4, hair)                                         # hair under the hat
    b.rect(11, 14, 2, 6, hair)
    b.rect(24, 14, 2, 7, hair)
    b.polygon([(11, 10), (13, 2), (17, 4), (19, 2), (23, 4), (25, 10)], (150, 118, 66))  # hat
    b.rect(11, 8, 15, 2, (80, 58, 30))                                  # hat band
    b.ellipse(18, 11, 14, 2.5, (170, 136, 80))                          # brim
    b.rect(4, 11, 28, 1, (120, 94, 52))
    for ex in (15, 21):                                                 # eyes and brows
        b.set(ex, 18, (40, 30, 30))
        b.rect(ex - 1, 16, 3, 1, (90, 56, 34))
    b.set(18, 21, shade_)                                               # nose
    if talking:
        b.rect(16, 24, 4, 2, (90, 30, 30))
        b.rect(17, 24, 2, 1, (200, 120, 110))
    else:
        b.rect(16, 24, 4, 1, (160, 86, 76))
    b.ellipse(10, 19, 2.2, 3, (50, 54, 60))                             # headset
    b.line(10, 21, 14, 26, (50, 54, 60))
    b.rect(14, 26, 2, 1, (30, 30, 34))
    b.frame(0, 0, S_, S_, (4, 10, 8))
    return b


STORY_PANELS = ["intro1", "intro2", "intro3", "intro4", "intro5", "trip1a", "trip1b", "trip2a",
                "trip2b", "end1", "end2", "end3"]

SCENES = {
    "intro1": paint_intro1, "intro2": paint_intro2, "intro3": paint_intro3,
    "intro4": paint_intro4, "intro5": paint_intro5,
    "trip1a": paint_trip1a, "trip1b": paint_trip1b, "trip2a": paint_trip2a, "trip2b": paint_trip2b,
    "end1": paint_end1, "end2": paint_end2, "end3": paint_end3,
    "title": paint_title,
    "victory": paint_victory,
    "gameover": paint_gameover,
    "card0": lambda: paint_postcard(0),
    "card1": lambda: paint_postcard(1),
    "card2": lambda: paint_postcard(2),
}


def paint_scene(name):
    return SCENES[name]()
