"""Top-down character sprites (player and zombies), drawn facing right (+x).

Every function returns a PixelBuffer at 1x scale. Content stays inside the
inscribed circle so the sprite can be rotated without clipping.

Walking is 4 frames: frame 0 and 2 have the feet side by side, 1 and 3 have one
foot forward. Shading is "dome" shading (light in the middle, dark at the rim) so
it still looks right after the sprite is rotated to any of the 16 directions.
"""
import math
import random

from ..engine.pixels import PixelBuffer, rgb, shade

SHADOW = (0, 0, 0, 70)
OUTLINE = (20, 16, 14, 255)
WALK_FRAMES = 4

# gun length (pixels) held by the player for each weapon key
GUN_LENGTH = {"pistol": 4, "smg": 6, "shotgun": 8, "rifle": 8, "sniper": 10, "lmg": 9}
GUN_COLOR = {"pistol": "#3a3a40", "smg": "#2e3238", "shotgun": "#5a3a22", "rifle": "#30363a",
             "sniper": "#2a3a2a", "lmg": "#3a3e30"}


def _with_shadow(body, radius):
    """Outline the body, then lay it over a soft round shadow (round, so it rotates cleanly)."""
    out = PixelBuffer(body.w, body.h)
    out.circle(body.w / 2, body.h / 2, radius, SHADOW)
    out.blit(body.outline(OUTLINE), 0, 0)
    return out


def _step(frame):
    """Walk cycle: -1..1 for how far the left foot is forward (the right one mirrors it)."""
    return math.sin(frame * math.pi / 2)


def _dome(buf, cx, cy, rx, ry, color, light=1.18, dark=0.7):
    """An ellipse lit from above: dark rim, base colour, bright crown."""
    buf.ellipse(cx, cy, rx, ry, shade(color, dark))
    buf.ellipse(cx - 0.3, cy - 0.2, max(0.5, rx - 0.9), max(0.5, ry - 0.9), color)
    buf.ellipse(cx - 0.7, cy - 0.6, max(0.5, rx * 0.45), max(0.5, ry * 0.45), shade(color, light))


def _legs(buf, cx, cy, spread, stride, s, pants, shoe):
    """Two legs seen from above, the feet stepping forward and back."""
    for side, k in ((-1, s), (1, -s)):
        fx = cx + k * stride
        fy = cy + side * spread
        buf.line(cx - 1, cy + side * spread * 0.6, fx, fy, pants, 2)
        buf.rect(fx, fy - 1, 3, 2, shoe)
        buf.set(fx + 2, fy - 1, shade(shoe, 1.6))


# ---------------------------------------------------------------- player
def player_sprite(weapon="pistol", frame=0):
    buf = PixelBuffer(28, 28)
    cx, cy = 13, 14
    s = _step(frame)
    # backpack with a flap and straps
    buf.rect(cx - 9, cy - 4, 5, 9, "#4e3520")
    buf.rect(cx - 9, cy - 4, 5, 1, "#7a5734")
    buf.rect(cx - 8, cy - 3, 3, 3, "#6a4a2c")
    buf.rect(cx - 8, cy + 3, 3, 1, "#3a2818")
    _legs(buf, cx - 1, cy, 5, 7, s, "#3a4a2a", "#2a2018")     # boots step out past the pack
    # gun first so the hands draw over the grip
    length = GUN_LENGTH[weapon]
    gx = cx + 4
    col = GUN_COLOR[weapon]
    buf.rect(gx, cy, length + 2, 2, col)
    buf.rect(gx, cy, length + 2, 1, shade(col, 1.6))
    buf.set(gx + length + 1, cy, "#101010")                  # muzzle
    if weapon == "sniper":
        buf.rect(gx + 2, cy - 1, 4, 1, "#101010")             # scope
        buf.set(gx + 5, cy - 1, "#80c0ff")
    if weapon == "shotgun":
        buf.rect(gx + 3, cy + 1, 3, 1, "#3a2414")             # pump
    if weapon == "smg":
        buf.rect(gx + 2, cy + 2, 1, 2, "#202020")             # magazine
    if weapon == "rifle":
        buf.rect(gx + 3, cy + 2, 2, 2, "#202020")
    if weapon == "lmg":
        buf.rect(gx, cy - 1, length + 2, 1, shade(col, 0.8))  # thick barrel
        buf.rect(gx + 2, cy + 2, 3, 3, "#4a4a30")             # box magazine
        buf.rect(gx + 2, cy + 2, 3, 1, "#c0a040")             # ammo belt
    # torso: a vest with webbing over the shoulders
    _dome(buf, cx, cy + 0.5, 4.6, 7.4, "#4f6e34", light=1.2)
    buf.line(cx - 3, cy - 5, cx + 2, cy + 5, "#33461f")       # strap across the chest
    buf.rect(cx + 1, cy - 4, 2, 2, "#3a5226")                 # pouches
    buf.rect(cx + 1, cy + 3, 2, 2, "#3a5226")
    # arms (sleeves, then gloves on the gun)
    reach = 4 if weapon == "pistol" else 6
    buf.line(cx, cy - 6, gx + 1, cy - 1, "#46652c", 2)
    buf.line(cx, cy + 7, gx + reach // 2, cy + 2, "#46652c", 2)
    buf.circle(gx + 1.5, cy + 0.5, 1.4, "#3a3028")
    buf.circle(gx + reach - 0.5, cy + 1.5, 1.4, "#3a3028")
    buf.set(gx + 1, cy, "#d8a878")
    # head with a helmet: rim, cover, band and a glint on top
    buf.circle(cx + 0.5, cy + 1, 4.0, "#2a3a1c")
    _dome(buf, cx + 0.5, cy + 1, 3.4, 3.4, "#5a7438", light=1.3, dark=0.8)
    buf.line(cx - 2, cy - 1, cx - 2, cy + 3, "#3a4c24")        # helmet band
    buf.set(cx - 0.5, cy - 0.5, "#9ab866")
    buf.set(cx + 4, cy + 1, "#e0b080")                          # nose under the brim
    return _with_shadow(buf, 9)


def worn_vest():
    """Body armor drawn over the player: blue shoulder plates and a back plate."""
    buf = PixelBuffer(28, 28)
    cx, cy = 13, 14
    for side in (-1, 1):
        y = cy + 0.5 + side * 5.6
        buf.ellipse(cx - 0.5, y, 3.6, 2.5, "#1c3658")
        buf.ellipse(cx - 0.5, y, 2.7, 1.7, "#5a92d8")
        buf.rect(cx - 2, int(y) - (side > 0), 3, 1, "#c4dcfa")
    buf.rect(cx - 6, cy - 3, 3, 8, "#1c3658")
    buf.rect(cx - 5, cy - 2, 2, 6, "#5a92d8")
    buf.rect(cx - 5, cy - 2, 1, 6, "#8ab4e8")
    return buf


# ---------------------------------------------------------------- zombies
ZOMBIE_LOOKS = {
    # kind: canvas, shoulders (rx, ry), skin, shirt, hair, arm length, head radius
    "basic": dict(size=24, rx=4.0, ry=6.5, skin="#8fb57a", shirt="#4a5a78", hair="#3a3524",
                  arm=8, head=3.4),
    "ranged": dict(size=24, rx=4.0, ry=6.5, skin="#b6c95a", shirt="#6b5a3a", hair="#4a4a20",
                   arm=5, head=3.6),
    "fast": dict(size=24, rx=3.3, ry=5.5, skin="#b8a090", shirt="#8a2a2a", hair="#2a1a1a",
                 arm=-6, head=3.0),
    "crawler": dict(size=24, rx=6.0, ry=4.5, skin="#a7b59a", shirt="#5a4a4a", hair="#2a2a2a",
                    arm=8, head=3.0),
    "bloater": dict(size=28, rx=9.0, ry=9.0, skin="#9fb84a", shirt="#6e8a2a", hair="#3a4a18",
                    arm=3, head=2.8),
    "beefy": dict(size=28, rx=6.0, ry=10.0, skin="#6f8f5a", shirt="#505050", hair="#202018",
                  arm=8, head=4.2),
    "riot": dict(size=28, rx=5.0, ry=8.0, skin="#7a9a6a", shirt="#2a3550", hair="#1c2233",
                 arm=6, head=3.8),
    "alpha": dict(size=28, rx=5.4, ry=9.0, skin="#a9c6b4", shirt="#6a2f7a", hair="#e4e4dc",
                  arm=9, head=4.0),
    "bomber": dict(size=24, rx=4.4, ry=6.8, skin="#9ab07a", shirt="#4a4438", hair="#2a2418",
                   arm=7, head=3.4),
    "boss": dict(size=44, rx=10.0, ry=16.0, skin="#7a5a8a", shirt="#4a2a40", hair="#2a1a2a",
                 arm=13, head=6.0),
    "queen": dict(size=50, rx=15.0, ry=17.0, skin="#7a9a40", shirt="#3a4a1c", hair="#2a3010",
                  arm=9, head=5.0),
}
PANTS = {"basic": "#3a3a44", "ranged": "#4a4030", "fast": "#2a2a30", "bomber": "#3a3428",
         "beefy": "#34302a", "riot": "#1c2436", "bloater": "#4a5a24", "boss": "#3a2030",
         "alpha": "#2a2430"}


def _queen_body(buf, cx, cy, frame, rng):
    """The Brood Queen: a swollen egg-sac body ringed with glowing acid pods."""
    s = _step(frame)
    for k in range(6):                                  # spindly legs, walking in two sets
        a = math.pi * (0.25 + 0.3 * k) if k < 3 else -math.pi * (0.25 + 0.3 * (k - 3))
        lift = s * 2.2 if k % 2 else -s * 2.2
        ex, ey = cx + math.cos(a) * 21 + lift, cy + math.sin(a) * 21
        kx, ky = cx + math.cos(a) * 16 + lift * 0.5, cy + math.sin(a) * 17
        buf.line(cx + math.cos(a) * 12, cy + math.sin(a) * 12, kx, ky, "#3a4a1c", 2)
        buf.line(kx, ky, ex, ey, "#2e3c16", 2)
        buf.set(ex, ey, "#e0d8c0")
    buf.ellipse(cx - 2, cy, 15, 17, "#3a4a1c")
    _dome(buf, cx - 2.5, cy - 0.5, 13.5, 15.5, "#7a9a40", light=1.2, dark=0.85)
    pulse = 0.3 if frame % 2 else 0.0
    for _ in range(9):                                  # glowing acid pods
        px, py = cx - 2 + rng.randint(-10, 8), cy + rng.randint(-12, 12)
        buf.circle(px, py, 2.4 + pulse, "#2a5010")
        buf.circle(px, py, 1.7 + pulse, "#b8ff40")
        buf.set(px - 1, py - 1, "#f0ffc0")
    for k in range(5):                                  # bone crest on her back
        sy = cy - 10 + k * 5
        buf.polygon([(cx - 13, sy - 2), (cx - 13, sy + 2), (cx - 20, sy)], "#e0d8c0")
        buf.set(cx - 15, sy - 1, "#fffaf0")
    # small head and mandibles at the front
    hx = cx + 13
    buf.circle(hx, cy, 5, "#4a5a24")
    _dome(buf, hx - 0.3, cy, 4.2, 4.2, "#8aaa48", dark=0.85)
    m = 1 if frame in (1, 2) else -1
    buf.line(hx + 3, cy - 3, hx + 8, cy - 1 + m, "#e0d8c0", 2)
    buf.line(hx + 3, cy + 3, hx + 8, cy + 1 - m, "#e0d8c0", 2)
    buf.set(hx + 3, cy - 2, "#ff3020")
    buf.set(hx + 3, cy + 1, "#ff3020")


def _arms(buf, cx, cy, look, s, skin, sleeve):
    """Arms reaching forward and swaying (or swept back for a runner)."""
    ry = look["ry"]
    arm = look["arm"]
    big = look["size"] > 30
    width = 3 if big else 2
    for side, k in ((-1, s), (1, -s)):
        sx, sy = cx + 1, cy + side * (ry - 1.5)
        if arm >= 0:
            ex, ey = cx + arm + k * 1.6, cy + side * ry * 0.55 + k * 0.5
        else:                                         # swept back (running)
            ex, ey = cx + arm - k * 2, cy + side * (ry + 1)
        mx, my = sx + (ex - sx) * 0.4, sy + (ey - sy) * 0.4
        buf.line(sx, sy, mx, my, sleeve, width)       # torn sleeve
        buf.line(mx, my, ex, ey, shade(skin, 0.85), width)
        hand = 2.2 if big else 1.3
        buf.circle(ex + 0.5, ey + 0.5, hand, skin)
        if arm >= 0:                                  # fingers grasping forward
            fx = ex + hand + (1 if big else 0.5)
            buf.set(fx, ey - (1 if big else 0), shade(skin, 0.75))
            buf.set(fx, ey + 1, shade(skin, 0.75))


def _armor(buf, cx, cy, look):
    steel, light, dark = "#8a9098", "#c4ccd4", "#4a5058"
    ry = look["ry"]
    hx = cx + (2 if look["size"] < 30 else 3)
    for side in (-1, 1):                              # shoulder plates
        buf.ellipse(cx, cy + side * (ry - 2), 2.6, 2.2, dark)
        buf.ellipse(cx, cy + side * (ry - 2), 2.0, 1.6, steel)
        buf.set(cx - 1, cy + side * (ry - 2) - 1, light)
    r = look["head"] + 0.6                             # helmet
    buf.circle(hx, cy, r, dark)
    buf.circle(hx - 0.2, cy, r - 0.8, steel)
    buf.rect(hx - 1, cy - 2, 2, 1, light)
    buf.set(hx - 2, cy - 1, light)


def _head(buf, kind, hx, hy, r, skin, hair, rng):
    """A zombie head from above: ears, a patchy scalp, brow and glowing eyes at the front."""
    for side in (-1, 1):
        buf.circle(hx - 0.3, hy + side * (r - 0.2), max(0.8, r * 0.3), shade(skin, 0.75))
    buf.circle(hx, hy, r, shade(skin, 0.72))
    buf.circle(hx - 0.3, hy, r - 0.7, skin)
    buf.circle(hx - 0.8, hy - 0.6, max(0.6, r * 0.4), shade(skin, 1.15))
    hair = rgb(hair)
    for yy in range(int(hy - r), int(hy + r) + 1):           # patchy hair on the back half
        for xx in range(int(hx - r), int(hx) + 1):
            if math.hypot(xx + 0.5 - hx, yy + 0.5 - hy) < r - 0.6 and rng.random() < 0.55:
                buf.set(xx, yy, hair if rng.random() < 0.8 else shade(hair, 1.4))
    for yy in range(int(hy - 1), int(hy + 1) + 1):            # brow
        buf.set(hx + r * 0.5, yy, shade(skin, 0.8))
    eye = "#ff3020" if kind in ("fast", "boss", "alpha") else "#e8e040"
    if kind == "boss":
        eye = "#ffe040"
    ey = max(1, int(r * 0.5))
    buf.set(hx + r - 1, hy - ey, eye)
    buf.set(hx + r - 1, hy + ey - 1, eye)
    if kind == "boss":
        buf.set(hx + r - 2, hy - ey, eye)
        buf.set(hx + r - 2, hy + ey - 1, eye)
    buf.set(hx + r, hy, shade(skin, 0.5))                     # the jaw hangs open


def _zombie_body(kind, frame=0, armored=False, shield=True):
    """The drawn zombie (no outline or shadow yet) and the radius of its shadow."""
    look = ZOMBIE_LOOKS[kind]
    size = look["size"]
    buf = PixelBuffer(size, size)
    cx, cy = size // 2 - 1, size // 2
    rng = random.Random("rags-" + kind)
    skin, shirt, hair = rgb(look["skin"]), rgb(look["shirt"]), rgb(look["hair"])
    s = _step(frame)
    loll = (0, 1, 0, -1)[frame % 4]                     # the head rolls from side to side
    if kind == "queen":
        _queen_body(buf, cx, cy, frame, rng)
        if armored:
            _armor(buf, cx, cy, look)
        return buf, 18

    hy = cy
    if kind == "crawler":
        # legless torso dragging a blood smear, pulling itself along arm over arm
        buf.ellipse(cx - 7, cy, 4, 2.5, (110, 10, 10, 120))
        buf.set(cx - 10, cy - 1, (110, 10, 10, 160))
        _dome(buf, cx - 1, cy, look["rx"], look["ry"], shirt)
        buf.rect(cx - 6, cy - 1, 2, 2, (140, 20, 20))          # where the legs were
        for side, k in ((-1, s), (1, -s)):
            ex, ey = cx + 7 + k * 2, cy + side * (7 - abs(k))
            buf.line(cx + 1, cy + side * 3, ex, ey, shade(skin, 0.85), 2)
            buf.circle(ex + 0.5, ey + 0.5, 1.3, skin)
        hx = cx + 5
    elif kind == "bloater":
        _legs(buf, cx, cy, 6, 2, s, PANTS[kind], "#2a2418")
        _arms(buf, cx, cy, look, s, skin, shade(shirt, 0.9))
        buf.circle(cx, cy, 9, shade(skin, 0.65))
        _dome(buf, cx - 0.5, cy - 0.5, 8, 8, skin, light=1.2, dark=0.85)
        pulse = 0.35 if frame % 2 else 0.0
        for _ in range(7):                                  # pustules, throbbing
            px, py = cx + rng.randint(-6, 5), cy + rng.randint(-6, 6)
            buf.circle(px, py, 1.2 + pulse, "#d4e070")
            buf.set(px, py, "#f4ff9a")
        for _ in range(3):                                  # veins
            x0, y0 = cx + rng.randint(-5, 3), cy + rng.randint(-5, 5)
            buf.line(x0, y0, x0 + rng.randint(-3, 3), y0 + rng.randint(-3, 3), "#5a7a20")
        hx = cx + 7
    else:
        spread = max(2, int(look["ry"] * 0.5))
        stride = look["rx"] + (2.5 if kind == "fast" else 1.5)    # feet show past the body
        _legs(buf, cx - 1, cy, spread, stride, s, PANTS.get(kind, "#3a3a44"), "#2a2418")
        if kind == "riot" and shield:
            # arms hold the shield up front
            buf.line(cx + 1, cy - 6, cx + 7, cy - 3, shade(shirt, 0.9), 2)
            buf.line(cx + 1, cy + 6, cx + 7, cy + 3, shade(shirt, 0.9), 2)
        else:
            sleeve = skin if kind == "beefy" else shade(shirt, 0.9)
            _arms(buf, cx, cy, look, s, skin, sleeve)
        _dome(buf, cx, cy, look["rx"], look["ry"], shirt)
        # torn clothes show skin, with old blood
        for _ in range(3 if size < 30 else 8):
            px = cx + rng.randint(-int(look["rx"]) + 1, int(look["rx"]) - 2)
            py = cy + rng.randint(-int(look["ry"]) + 2, int(look["ry"]) - 2)
            buf.rect(px, py, 2, 1, shade(skin, 0.9))
        for _ in range(2 if size < 30 else 5):
            buf.set(cx + rng.randint(-2, 2), cy + rng.randint(-int(look["ry"]) + 2,
                                                              int(look["ry"]) - 2), (110, 20, 20))
        if kind == "bomber":
            # a vest of dynamite: red sticks strapped across the chest, wired together
            for y in (cy - 5, cy - 2, cy + 1, cy + 4):
                buf.rect(cx - 3, y, 6, 2, "#c02818")
                buf.rect(cx - 3, y, 6, 1, "#e85838")
                buf.set(cx + 3, y, "#f0e0c0")
            buf.line(cx + 3, cy - 5, cx + 3, cy + 5, "#202020")
            buf.rect(cx + 4, cy - 1, 2, 2, "#303030")           # detonator box, blinking
            buf.set(cx + 5, cy - 1, "#ff4020" if frame < 2 else "#5a1810")
        if kind == "beefy":
            for side in (-1, 1):                               # bare, scarred shoulders
                _dome(buf, cx, cy + side * 6, 3, 3, shade(skin, 0.95), dark=0.8)
                buf.line(cx - 1, cy + side * 5, cx + 1, cy + side * 7, shade(skin, 0.6))
            buf.line(cx - 3, cy - 8, cx + 3, cy + 8, "#3a3020")    # a strap
        if kind == "alpha":
            for side in (-1, 1):                               # bulging shoulders, purple veins
                _dome(buf, cx, cy + side * 6, 3.2, 3.2, skin, light=1.2, dark=0.8)
                buf.line(cx - 2, cy + side * 7, cx, cy + side * 5, "#8a3aa8")
                buf.set(cx + 1, cy + side * 6, "#8a3aa8")
        if kind == "boss":
            for i in range(5):                              # bone spikes on the back
                sy = cy - 12 + i * 6
                buf.polygon([(cx - 4, sy - 2), (cx - 4, sy + 2), (cx - 12, sy)], "#e8e0c8")
                buf.line(cx - 4, sy, cx - 10, sy, "#b8b098")
            for _ in range(6):                              # exposed muscle
                px, py = cx + rng.randint(-6, 6), cy + rng.randint(-12, 12)
                buf.circle(px, py, 1.6, "#a83a4a")
                buf.set(px - 1, py - 1, "#d06070")
        hx = cx + (2 if size < 30 else 3)
        if kind == "fast":
            hx = cx + 3
        if kind in ("basic", "ranged", "bomber", "beefy", "alpha", "boss"):
            hy = cy + loll * (1 if size < 40 else 1.5)

    r = look["head"]
    _head(buf, kind, hx, hy, r, skin, hair, rng)
    if kind == "ranged":
        swell = 0.4 if frame % 2 else 0.0
        for side in (-1, 1):                                # acid sacs on the neck
            buf.circle(hx + 1, hy + side * (r + 0.5), 1.6 + swell, "#5a7a10")
            buf.circle(hx + 0.7, hy + side * (r + 0.5) - 0.3, 1.0 + swell, "#b8e040")
        buf.rect(hx + r - 1, hy - 1, 2, 2, "#304010")       # open mouth, dripping
        buf.set(hx + r + 1, hy, "#a0e030")

    if kind == "riot":
        # helmet with visor
        buf.circle(hx, hy, r + 0.5, "#1c2233")
        _dome(buf, hx - 0.5, hy, r - 0.5, r - 0.5, "#2c3650", light=1.35, dark=0.9)
        buf.rect(int(hx + r - 2), hy - 2, 2, 4, "#6a8ab0")
        buf.set(int(hx + r - 2), hy - 2, "#c0e0ff")
        if shield:
            sx = cx + 8
            buf.rect(sx, cy - 10, 3, 21, "#5a6a80")
            buf.rect(sx, cy - 9, 2, 19, "#8fa3b8")
            buf.rect(sx, cy - 9, 1, 19, "#b4c8dc")
            buf.rect(sx, cy - 3, 2, 2, "#c8dcf0")
            buf.rect(sx + 2, cy - 10, 1, 21, "#3a4a60")
            buf.rect(sx, cy + 4, 2, 1, "#4a5a70")            # a dent

    if armored:
        _armor(buf, cx, cy, look)
    shadow_r = 7 if kind == "crawler" else max(look["rx"], look["ry"]) + 1
    return buf, shadow_r


def zombie_sprite(kind, frame=0, armored=False, shield=True):
    body, shadow_r = _zombie_body(kind, frame, armored, shield)
    return _with_shadow(body, shadow_r)


def zombie_flash(kind, shield=True):
    """The white flash shown for a moment when a zombie is hit."""
    body, shadow_r = _zombie_body(kind, 0, False, shield)
    return _with_shadow(body.tinted((255, 250, 240), 0.7), shadow_r)


# ---------------------------------------------------------------- dying
def _fallen(kind, stage):
    """A zombie falling over backwards (stage 1) and lying flat (stage 2), facing +x.
    The whole figure is kept centred so it fits the sprite's circle when rotated."""
    look = ZOMBIE_LOOKS[kind]
    size = look["size"]
    buf = PixelBuffer(size, size)
    cx, cy = size // 2 - 1, size // 2
    skin, shirt, hair = rgb(look["skin"]), rgb(look["shirt"]), rgb(look["hair"])
    rng = random.Random("fall-" + kind)
    r = look["head"]
    ry = look["ry"]
    if kind == "queen":
        buf.ellipse(cx - 2, cy, 15, 16, "#2e3c16")
        _dome(buf, cx - 2.5, cy, 13, 14 if stage == 2 else 15, "#5a7430", dark=0.8)
        for k in range(6):                                     # legs curling up
            a = math.pi * (0.3 + 0.28 * k) if k < 3 else -math.pi * (0.3 + 0.28 * (k - 3))
            reach = 17 if stage == 1 else 14
            buf.line(cx + math.cos(a) * 11, cy + math.sin(a) * 11, cx + math.cos(a + 0.4) * reach,
                     cy + math.sin(a + 0.4) * reach, "#2e3c16", 2)
        for _ in range(9):
            px, py = cx - 2 + rng.randint(-9, 7), cy + rng.randint(-11, 11)
            buf.circle(px, py, 1.8, "#2a5010")
            buf.set(px, py, "#6a9a20")
        buf.circle(cx + 12, cy, 4.5, "#4a5a24")
        return buf
    if kind == "bloater":
        for _ in range(14 if stage == 2 else 8):               # burst: skin flaps and goo
            px, py = cx + rng.uniform(-8, 8), cy + rng.uniform(-8, 8)
            buf.circle(px, py, rng.uniform(1.2, 3.0), (120, 160, 30, 220))
        buf.ellipse(cx, cy, 5, 4, shade(skin, 0.6))
        buf.ellipse(cx - 0.5, cy - 0.5, 3.5, 2.5, shade(skin, 0.85))
        buf.circle(cx + 6, cy + 1, 2.4, shade(skin, 0.7))
        return buf
    pants = PANTS.get(kind, "#3a3a44")
    if stage == 1:                                             # tipping backwards
        L = max(2.0, min(ry * 0.5, (size - 2 - 2 * r - 6) / 2 - 1))
        tx = cx + 1
        for side in (-1, 1):
            buf.line(tx + L - 1, cy + side * 2, tx + L + 3, cy + side * 2.5, pants, 2)
            sy = cy + side * ry * 0.75
            buf.line(tx, sy, tx - L - 2, sy + side * 1.5, shade(skin, 0.85), 2)   # arms flung back
            buf.circle(tx - L - 2, sy + side * 1.5, 1.2, skin)
        _dome(buf, tx, cy, L + 1, ry * 0.95, shirt)
        hx = tx - L - r * 0.6
    else:                                                      # flat on its back
        L = max(2.5, min(ry * 0.75, (size - 2 - 2 * r - 6) / 2 - 1))
        tx = cx + 2
        legs = 0 if kind == "crawler" else 4
        for side in (-1, 1):
            if legs:
                buf.line(tx + L - 1, cy + side * 2, tx + L + legs, cy + side * 3, pants, 2)
                buf.rect(tx + L + legs, cy + side * 3 - 1, 2, 2, "#2a2418")
            ax, ay = tx - L * 0.3, cy + side * ry * 0.6
            ex, ey = tx - L - 2, ay + side * 3                 # arms flung back over the head
            buf.line(ax, ay, ex, ey, shade(skin, 0.85), 2)
            buf.circle(ex, ey + 0.5, 1.3, skin)
        _dome(buf, tx, cy, L, ry * 0.7, shirt, light=1.1)
        hx = tx - L - r + 0.5
        if kind == "riot":
            buf.rect(tx + L + 2, cy + 4, 7, 3, "#5a6a80")         # the dropped shield
            buf.rect(tx + L + 2, cy + 4, 7, 1, "#8fa3b8")
        if kind == "bomber":
            for y in (cy - 3, cy, cy + 3):
                buf.rect(tx - 2, y, 5, 2, "#a02010")
    if kind == "boss":
        for i in range(4):
            buf.set(tx - 2, cy - 9 + i * 6, "#e8e0c8")
    buf.circle(hx, cy, r, shade(skin, 0.65))
    buf.circle(hx - 0.3, cy, r - 0.7, shade(skin, 0.9))
    buf.ellipse(hx - r * 0.4, cy, r * 0.5, r * 0.7, hair)
    if kind == "riot":
        buf.circle(hx, cy, r, "#1c2233")
        buf.circle(hx - 0.3, cy, r - 0.8, "#2c3650")
    return buf


def death_frames(kind):
    """Two frames (falling, lying) with a shadow, drawn facing +x."""
    out = []
    for stage in (1, 2):
        body = _fallen(kind, stage).tinted((40, 10, 10), 0.15 * stage)
        out.append(body.outline(OUTLINE))
    return out


def corpse_sprite(kind):
    """The body left on the ground for a few seconds: lying flat in a pool of blood."""
    look = ZOMBIE_LOOKS[kind]
    size = look["size"]
    buf = PixelBuffer(size, size)
    rng = random.Random("corpse-" + kind)
    c = size / 2
    pool = (120, 140, 20) if kind in ("bloater", "queen") else (100, 8, 8)
    buf.ellipse(c, c, size * 0.32, size * 0.24, pool + (150,))
    for _ in range(8 if size < 30 else 16):
        buf.circle(c + rng.uniform(-size / 3.5, size / 3.5), c + rng.uniform(-size / 4, size / 4),
                   rng.uniform(1.0, 2.4), pool + (200,))
    body = _fallen(kind, 2).tinted((30, 10, 10), 0.35).outline((14, 8, 8, 255))
    buf.blit(body, 0, 0)
    return buf
