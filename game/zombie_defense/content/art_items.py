"""Sprites for effects, pickups, HUD icons, weapons and defenses (1x scale)."""
import math
import random

from ..engine.pixels import PixelBuffer, shade

OUTLINE = (20, 16, 14, 255)


# ---------------------------------------------------------------- effects
def muzzle_flash(frame):
    buf = PixelBuffer(10, 10)
    r = 4.5 if frame == 0 else 3
    buf.circle(5, 5, r, (255, 190, 60, 200))
    buf.circle(5, 5, r - 1.5, (255, 250, 200, 255))
    if frame == 0:
        for dx, dy in ((4, 0), (-4, 0), (0, 4), (0, -4)):
            buf.set(5 + dx, 5 + dy, (255, 220, 120, 255))
    return buf


def slash(frame):
    """Knife arc in front of the player (drawn facing right)."""
    buf = PixelBuffer(36, 36)
    c = 18
    alpha = (255, 200, 110)[frame]
    for a in range(-55, 56, 3):
        rad = math.radians(a)
        for r in (13, 14, 15):
            x = c + math.cos(rad) * r
            y = c + math.sin(rad) * r
            col = (255, 255, 255, alpha) if r == 14 else (170, 210, 255, alpha // 2)
            buf.set(int(x), int(y), col)
    return buf


def explosion(frame, size=32):
    buf = PixelBuffer(size, size)
    c = size / 2
    t = (frame + 1) / 5.0
    r = c * (0.35 + 0.6 * t)
    if frame < 4:
        buf.circle(c, c, r, (90, 60, 50, int(200 * (1 - t * 0.6))))
        buf.circle(c, c, r * 0.85, (255, 120, 30, 230))
        buf.circle(c, c, r * 0.6, (255, 210, 80, 255))
        if frame < 2:
            buf.circle(c, c, r * 0.35, (255, 255, 220, 255))
    else:
        buf.circle(c, c, r, (80, 70, 65, 110))
    rng = random.Random(frame)
    for _ in range(8):
        a = rng.uniform(0, math.tau)
        d = r * rng.uniform(0.8, 1.1)
        buf.circle(c + math.cos(a) * d, c + math.sin(a) * d, 1.5, (60, 50, 45, 160))
    return buf


def acid_burst(frame):
    buf = PixelBuffer(40, 40)
    t = (frame + 1) / 4.0
    r = 19 * (0.4 + 0.6 * t)
    a = int(220 * (1 - t * 0.5))
    buf.circle(20, 20, r, (150, 190, 40, a // 2))
    buf.circle(20, 20, r * 0.7, (190, 220, 60, a))
    rng = random.Random(10 + frame)
    for _ in range(14):
        ang = rng.uniform(0, math.tau)
        d = r * rng.uniform(0.6, 1.05)
        buf.circle(20 + math.cos(ang) * d, 20 + math.sin(ang) * d, 1.8, (110, 150, 20, a))
    return buf


def blood_splat(variant):
    buf = PixelBuffer(14, 14)
    rng = random.Random(100 + variant)
    for _ in range(9):
        buf.circle(7 + rng.uniform(-4, 4), 7 + rng.uniform(-4, 4), rng.uniform(0.8, 2.2),
                   (100 + rng.randint(0, 50), 10, 10, 200))
    return buf


def spit_glob():
    buf = PixelBuffer(7, 7)
    buf.circle(3.5, 3.5, 3, "#5a8a10")
    buf.circle(3.5, 3.5, 2, "#a8e030")
    buf.set(2, 2, "#e8ff90")
    return buf


def acid_orb(frame):
    """Brood Queen orb: a glowing green sphere with a pulsing core."""
    buf = PixelBuffer(14, 14)
    buf.circle(7, 7, 6.5, (120, 220, 40, 90))
    buf.circle(7, 7, 5, "#3a7010")
    buf.circle(7, 7, 4 if frame == 0 else 3.3, "#9ae040")
    buf.circle(7, 7, 2, "#e8ffa0")
    buf.set(5, 5, "#ffffff")
    return buf


def crit_spot(frame):
    """A boss's weak spot: a pulsing yellow target."""
    buf = PixelBuffer(14, 14)
    r = 6 if frame == 0 else 5
    buf.ring(7, 7, r, (255, 230, 60, 255), 1.4)
    buf.circle(7, 7, 2.4, (255, 250, 180, 255))
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        buf.set(7 + dx * (r + 1), 7 + dy * (r + 1), (255, 200, 40, 255))
    return buf


def spark():
    buf = PixelBuffer(5, 5)
    buf.rect(2, 0, 1, 5, (255, 240, 180, 255))
    buf.rect(0, 2, 5, 1, (255, 240, 180, 255))
    buf.set(2, 2, (255, 255, 255, 255))
    return buf


def flame(frame):
    buf = PixelBuffer(14, 16)
    rng = random.Random(frame * 7)
    sway = (-1, 0, 1)[frame % 3]
    buf.polygon([(2, 15), (12, 15), (10, 8), (7 + sway, 1), (4, 8)], "#e0401a")
    buf.polygon([(4, 15), (10, 15), (9, 9), (7 + sway, 4), (5, 9)], "#ff9a20")
    buf.polygon([(5, 15), (9, 15), (8, 11), (7 + sway, 8), (6, 11)], "#ffe870")
    for _ in range(2):
        buf.set(rng.randint(3, 10), rng.randint(0, 6), (255, 200, 80, 200))
    return buf


def smoke_puff():
    buf = PixelBuffer(10, 10)
    buf.circle(5, 5, 4.5, (120, 120, 120, 120))
    buf.circle(4, 4, 2.5, (170, 170, 170, 120))
    return buf


# ---------------------------------------------------------------- pickups / icons
def coin(frame):
    buf = PixelBuffer(9, 9)
    widths = (3.6, 2.6, 1.2, 2.6)
    w = widths[frame % 4]
    buf.ellipse(4.5, 4.5, w + 0.6, 4.2, "#8a5a10")
    buf.ellipse(4.5, 4.5, w, 3.6, "#f0c030")
    if w > 2:
        buf.ellipse(4.5, 4.5, w - 1.2, 2.4, "#ffe070")
        buf.set(4, 3, "#fffbe0")
    return buf


def coin_bag():
    buf = PixelBuffer(11, 11)
    buf.circle(5.5, 6.5, 4.5, "#7a5420")
    buf.circle(5.5, 6.5, 3.8, "#b8863a")
    buf.rect(4, 1, 3, 2, "#7a5420")
    buf.rect(3, 2, 5, 1, "#d0a050")
    buf.rect(4, 5, 3, 3, "#f0c030")
    buf.set(5, 6, "#8a5a10")
    return buf.outline(OUTLINE)


def ammo_box():
    buf = PixelBuffer(12, 9)
    buf.rect(0, 2, 12, 7, "#3c5a28")
    buf.rect(1, 3, 10, 5, "#4f7434")
    buf.rect(0, 2, 12, 1, "#6a9a44")
    for i in range(4):
        buf.rect(2 + i * 2, 0, 1, 3, "#e0b030")
        buf.set(2 + i * 2, 0, "#fff0a0")
    buf.rect(4, 5, 4, 1, "#e0d060")
    return buf.outline(OUTLINE)


def bandage():
    """A rolled bandage with a red cross (small heal pickup)."""
    buf = PixelBuffer(11, 9)
    buf.ellipse(5.5, 4.5, 5, 3.8, "#d8d4c8")
    buf.ellipse(5, 4, 4, 2.8, "#f4f2ea")
    buf.ring(5.5, 4.5, 2.2, "#c8c4b8", 1.0)
    buf.rect(4, 3, 3, 3, "#e02828")
    buf.rect(5, 2, 1, 5, "#e02828")
    buf.rect(3, 4, 5, 1, "#e02828")
    return buf.outline(OUTLINE)


def grenade(lit=False):
    """A frag grenade: olive body, grooves, a lever and pin on top."""
    buf = PixelBuffer(10, 11)
    buf.ellipse(5, 6.5, 3.8, 4.2, "#3e4a26")
    buf.ellipse(4.6, 6, 3, 3.4, "#5c6e36")
    buf.rect(2, 6, 6, 1, "#2e3a1a")
    buf.rect(5, 3, 1, 7, "#2e3a1a")
    buf.rect(4, 1, 3, 2, "#9a9a9a")
    buf.rect(7, 1, 2, 1, "#c8c8c8")
    buf.ring(8.5, 2, 1.5, "#d0b040", 1.0)
    if lit:
        buf.set(5, 0, "#ff5020")
    return buf.outline(OUTLINE)


def loot_box():
    """A purple-trimmed supply crate with a question mark."""
    buf = PixelBuffer(14, 13)
    buf.rect(1, 2, 12, 10, "#5a3a1e")
    buf.rect(2, 3, 10, 8, "#8a5a2e")
    buf.rect(1, 2, 12, 2, "#a070d0")                    # lid band
    buf.rect(1, 2, 12, 1, "#d0a8ff")
    buf.rect(1, 11, 12, 1, "#a070d0")
    for x, y in ((6, 4), (7, 4), (8, 4), (5, 5), (9, 5), (8, 6), (7, 7), (7, 9)):
        buf.set(x, y, "#ffe070")                        # a "?" on the front
    return buf.outline((30, 16, 40, 255))


def medkit():
    """A white first-aid box with a red cross (shop item, full heal)."""
    buf = PixelBuffer(13, 11)
    buf.rect(4, 0, 5, 2, "#8a8a8a")
    buf.rect(0, 2, 13, 9, "#c8c8c0")
    buf.rect(1, 3, 11, 7, "#f2f2ec")
    buf.rect(5, 4, 3, 5, "#e02828")
    buf.rect(4, 5, 5, 3, "#e02828")
    return buf.outline(OUTLINE)


def vest():
    """A blue body armor vest with shoulder straps and two chest plates."""
    buf = PixelBuffer(13, 13)
    for x in (2, 8):
        buf.rect(x, 0, 3, 4, "#2c4668")                 # straps
    buf.rect(1, 3, 11, 9, "#35557e")
    buf.rect(0, 6, 13, 5, "#35557e")
    buf.rect(5, 2, 3, 2, (0, 0, 0, 0))
    buf.rect(2, 4, 4, 4, "#8ab4e8")                     # plates
    buf.rect(7, 4, 4, 4, "#8ab4e8")
    buf.rect(2, 4, 4, 1, "#c4dcfa")
    buf.rect(7, 4, 4, 1, "#c4dcfa")
    buf.rect(0, 9, 13, 1, "#1e3048")                    # belt
    buf.rect(5, 9, 3, 1, "#d0b040")
    return buf.outline(OUTLINE)


def heart():
    buf = PixelBuffer(9, 8)
    rows = [".##.##.", "#######", "#######", "#######", ".#####.", "..###..", "...#..."]
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == "#":
                buf.set(x + 1, y, "#e83040")
    buf.set(2, 1, "#ff9aa0")
    buf.set(3, 1, "#ffd0d4")
    return buf.outline(OUTLINE)


def tent_icon():
    buf = PixelBuffer(11, 9)
    buf.polygon([(0, 8), (5.5, 0), (11, 8)], "#d8c060")
    buf.polygon([(4, 8), (5.5, 4), (7, 8)], "#4a3a20")
    buf.line(5, 0, 5, 1, "#8a7030")
    return buf.outline(OUTLINE)


def skull_icon():
    buf = PixelBuffer(8, 8)
    buf.circle(4, 3.5, 3.5, "#e8e4d8")
    buf.rect(2, 5, 4, 3, "#e8e4d8")
    buf.rect(2, 3, 1, 2, "#202020")
    buf.rect(5, 3, 1, 2, "#202020")
    buf.set(3, 7, "#202020")
    buf.set(4, 7, "#e8e4d8")
    return buf.outline(OUTLINE)


def bullet_icon():
    buf = PixelBuffer(4, 9)
    buf.rect(0, 3, 4, 6, "#c89030")
    buf.rect(1, 0, 2, 3, "#e8c060")
    buf.rect(0, 8, 4, 1, "#8a6020")
    return buf.outline(OUTLINE)


def weapon_icon(kind):
    """Side-view weapon art for the HUD, shop and pickups."""
    buf = PixelBuffer(28, 12)
    dark, mid, wood, lite = "#26282c", "#44484e", "#7a4a26", "#8a9098"
    if kind == "pistol":
        buf.rect(8, 3, 11, 3, mid)
        buf.rect(8, 3, 11, 1, lite)
        buf.rect(9, 6, 4, 5, dark)
        buf.rect(13, 6, 2, 2, dark)
    elif kind == "smg":
        buf.rect(5, 3, 17, 3, mid)
        buf.rect(5, 3, 17, 1, lite)
        buf.rect(21, 4, 4, 1, dark)
        buf.rect(10, 6, 3, 5, dark)
        buf.rect(15, 6, 2, 4, dark)
        buf.rect(2, 4, 4, 2, dark)
    elif kind == "shotgun":
        buf.rect(1, 4, 7, 4, wood)
        buf.rect(7, 3, 19, 2, dark)
        buf.rect(7, 5, 19, 1, mid)
        buf.rect(14, 6, 6, 2, wood)
        buf.rect(8, 6, 2, 3, dark)
    elif kind == "rifle":
        buf.rect(1, 4, 6, 4, dark)
        buf.rect(6, 3, 15, 3, mid)
        buf.rect(6, 3, 15, 1, lite)
        buf.rect(20, 4, 6, 1, dark)
        buf.rect(12, 6, 3, 5, dark)
        buf.rect(9, 6, 2, 3, dark)
        buf.rect(10, 1, 5, 2, dark)
    elif kind == "sniper":
        buf.rect(0, 4, 7, 4, "#3a4a2a")
        buf.rect(6, 4, 20, 2, dark)
        buf.rect(6, 4, 20, 1, mid)
        buf.rect(9, 1, 8, 2, "#101010")
        buf.rect(8, 1, 1, 3, dark)
        buf.rect(10, 6, 2, 3, dark)
        buf.rect(22, 6, 1, 4, dark)
        buf.rect(25, 6, 1, 4, dark)
    elif kind == "lmg":
        buf.rect(0, 4, 6, 4, "#3a3e30")                     # stock
        buf.rect(5, 3, 16, 4, "#3a3e30")                    # heavy receiver
        buf.rect(5, 3, 16, 1, "#6a705a")
        buf.rect(20, 4, 7, 2, dark)                          # barrel
        buf.rect(10, 7, 5, 4, "#4a4a30")                     # box magazine
        buf.rect(10, 7, 5, 1, "#c0a040")                     # ammo belt
        buf.rect(16, 7, 2, 3, dark)                          # grip
        buf.line(22, 6, 20, 11, dark)                        # bipod
        buf.line(23, 6, 25, 11, dark)
        buf.rect(8, 1, 6, 2, dark)                           # carry handle
    elif kind == "knife":
        buf.rect(4, 5, 7, 3, "#3a2a1a")
        buf.rect(11, 4, 2, 5, "#606060")
        buf.polygon([(13, 5), (25, 5), (22, 8), (13, 8)], "#c8d0d8")
        buf.rect(13, 5, 12, 1, "#f0f4f8")
    return buf.outline(OUTLINE)


# ---------------------------------------------------------------- defenses
def defense_pad(highlight=False):
    buf = PixelBuffer(16, 16)
    base = "#7a7a72" if not highlight else "#9a9a90"
    buf.rect(1, 1, 14, 14, shade(base, 0.7))
    buf.rect(2, 2, 12, 12, base)
    stripe = "#e0c020" if not highlight else "#fff060"
    for x0, y0 in ((2, 2), (11, 2), (2, 11), (11, 11)):
        buf.rect(x0, y0, 3, 3, stripe)
        buf.set(x0 + 1, y0 + 1, "#202020")
    buf.rect(7, 4, 2, 8, shade(base, 0.85))
    buf.rect(4, 7, 8, 2, shade(base, 0.85))
    return buf


def claymore():
    """Curved mine facing right (toward the path)."""
    buf = PixelBuffer(16, 16)
    buf.rect(5, 3, 1, 3, "#303030")
    buf.rect(5, 10, 1, 3, "#303030")
    buf.polygon([(6, 3), (10, 5), (10, 11), (6, 13)], "#4a5a30")
    buf.polygon([(7, 4), (9.5, 5.5), (9.5, 10.5), (7, 12)], "#62783e")
    buf.set(8, 8, "#d02020")
    buf.line(6, 8, 2, 8, "#202020")
    return buf.outline(OUTLINE)


def shotgun_trap(loaded=2):
    buf = PixelBuffer(16, 16)
    buf.rect(3, 4, 7, 8, "#6a4424")
    buf.rect(4, 5, 5, 6, "#86592e")
    buf.rect(9, 5, 6, 2, "#303438")
    buf.rect(9, 9, 6, 2, "#303438")
    buf.rect(9, 5, 6, 1, "#60666c")
    buf.rect(9, 9, 6, 1, "#60666c")
    for i in range(loaded):
        buf.rect(4, 5 + i * 4, 2, 2, "#d03020")
    return buf.outline(OUTLINE)


def turret_base(level):
    buf = PixelBuffer(16, 16)
    if level == 3:      # pistol turret: sandbag ring
        for a in range(0, 360, 45):
            x = 8 + math.cos(math.radians(a)) * 5.5
            y = 8 + math.sin(math.radians(a)) * 5.5
            buf.ellipse(x, y, 2.6, 2.2, "#8a7a50")
            buf.ellipse(x - 0.4, y - 0.4, 1.8, 1.4, "#b0a070")
        buf.circle(8, 8, 3.5, "#4a4a42")
    elif level == 5:    # LMG turret: armored octagon with ammo crates
        buf.polygon([(4, 0), (12, 0), (16, 4), (16, 12), (12, 16), (4, 16), (0, 12), (0, 4)],
                    "#2e3428")
        buf.polygon([(5, 1), (11, 1), (15, 5), (15, 11), (11, 15), (5, 15), (1, 11), (1, 5)],
                    "#4a5440")
        buf.rect(1, 6, 3, 4, "#5a4a28")
        buf.rect(1, 6, 3, 1, "#c0a040")
        buf.rect(12, 6, 3, 4, "#5a4a28")
        buf.rect(12, 6, 3, 1, "#c0a040")
        buf.circle(8, 8, 4.5, "#262a22")
    else:               # rifle turret: steel plate
        buf.rect(1, 1, 14, 14, "#3a4048")
        buf.rect(2, 2, 12, 12, "#58606a")
        for x, y in ((3, 3), (12, 3), (3, 12), (12, 12)):
            buf.set(x, y, "#a0a8b0")
        buf.circle(8, 8, 4.5, "#2a3038")
    return buf.outline(OUTLINE)


def tunnel_mouth(opened, theme="forest"):
    """The zombie tunnel: a boarded-up hole in a dirt mound, or the broken-open pit."""
    rng = random.Random(77)
    buf = PixelBuffer(30, 26)
    dirt, dark = ("#7a5a38", "#4e3820") if theme != "wasteland" else ("#8a7458", "#5a4a36")
    buf.ellipse(15.5, 14.5, 14, 11, (0, 0, 0, 70))              # shadow
    buf.ellipse(15, 13, 14, 11, dark)
    buf.ellipse(15, 12.5, 13, 10, dirt)
    buf.speckle(3, 3, 24, 20, [shade(dirt, 0.85), shade(dirt, 1.15)], 0.3, rng)
    # rocks around the rim
    for a in range(0, 360, 40):
        x = 15 + math.cos(math.radians(a)) * 10.5
        y = 13 + math.sin(math.radians(a)) * 8
        buf.ellipse(x, y, 2.4, 1.9, "#6a6a66")
        buf.ellipse(x - 0.5, y - 0.6, 1.5, 1.1, "#9a9a92")
    if opened:
        buf.ellipse(15, 13, 8, 6, "#1a120a")                    # the black hole
        buf.ellipse(15, 14, 6, 4, "#050302")
        buf.rect(10, 8, 10, 1, "#2a1c10")
        for x0, y0, x1, y1 in ((4, 20, 9, 18), (21, 5, 26, 8), (23, 20, 27, 22)):
            buf.line(x0, y0, x1, y1, "#7a5430", 2)              # smashed planks
    else:
        buf.ellipse(15, 13, 7.5, 5.5, "#2a1c10")                # a crack under the boards
        for y in (9, 13, 17):
            buf.rect(7, y - 1, 16, 3, "#6a4424")
            buf.rect(7, y - 1, 16, 1, "#8a6034")
            buf.set(8, y, "#303030")
            buf.set(21, y, "#303030")
        buf.line(8, 8, 22, 18, "#5a3a1e", 2)                    # a cross plank
    return buf.outline((30, 20, 10, 255))


def turret_head(level):
    buf = PixelBuffer(22, 22)
    c = 11
    if level == 3:
        buf.rect(c, c - 1, 8, 2, "#2a2a2e")
        buf.rect(c, c - 1, 8, 1, "#6a6a72")
        buf.circle(c, c, 3.5, "#5a5a50")
        buf.circle(c - 0.5, c - 0.5, 2.5, "#7a7a6a")
    elif level == 5:    # twin belt-fed barrels
        buf.rect(c, c - 3, 11, 2, "#202418")
        buf.rect(c, c + 1, 11, 2, "#202418")
        buf.rect(c, c - 3, 11, 1, "#6a705a")
        buf.rect(c, c + 1, 11, 1, "#6a705a")
        buf.rect(c - 5, c + 3, 4, 3, "#5a4a28")               # ammo box
        buf.rect(c - 5, c + 3, 4, 1, "#c0a040")
        buf.circle(c, c, 5.2, "#3a4232")
        buf.circle(c - 0.5, c - 0.5, 4.0, "#56604a")
        buf.rect(c - 2, c - 1, 3, 2, "#a0aa90")
    else:
        buf.rect(c, c - 2, 10, 2, "#26282c")
        buf.rect(c, c + 1, 10, 2, "#26282c")
        buf.rect(c, c - 2, 10, 1, "#70767e")
        buf.rect(c + 8, c - 3, 2, 7, "#1a1a1a")
        buf.circle(c, c, 4.8, "#3a424c")
        buf.circle(c - 0.5, c - 0.5, 3.6, "#58626e")
        buf.rect(c - 2, c - 1, 3, 2, "#90a0b0")
    return buf.outline(OUTLINE)
