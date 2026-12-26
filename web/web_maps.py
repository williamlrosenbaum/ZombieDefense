"""The demo's fourth map, Frozen Pass: two roads that join just before the camp, made for two players
to hold one each. Importing this file adds it to the maps; the desktop game doesn't have it.

build.py paints its background and the pictures for the map select. After changing how the map
looks, run `python build.py`."""
import math
import random

from zombie_defense import config as C
from zombie_defense.content import art_tiles
from zombie_defense.content.art_tiles import ForestTheme, pick, ramp, star
from zombie_defense.content.maps import MAPS, MapDef
from zombie_defense.engine.pixels import PixelBuffer, mix
from zombie_defense.game import ambience
from zombie_defense.scenes import gameplay

T = art_tiles.T


def both(items):
    """Everything on the left half, and the same mirrored on the right half."""
    turn = {"l": "r", "r": "l", "u": "u", "d": "d"}
    out = []
    for item in items:
        col, row, *rest = item
        out.append(item)
        if len(rest) == 1:                              # a defense spot
            out.append((32 - col, row, turn[rest[0]]))
        else:                                           # a wall
            way, length = rest
            out.append((32 - col - (length - 1 if way == "h" else 0), row, way, length))
    return out


LEFT = [(-1, 3), (13, 3), (13, 7), (2, 7), (2, 20), (6, 20), (6, 10), (10, 10), (10, 13), (16, 13),
        (16, 15)]

# the numbers that make a map easy or hard are the Meadow's
FROZEN_PASS = MapDef(
    len(MAPS), "FROZEN PASS", "DEEP SNOW. A ROAD FROM EACH SIDE.", "snow",
    paths=[LEFT, [(32 - c, r) for c, r in LEFT]],
    spots=both([(7, 4, "u"), (3, 11, "l"), (7, 16, "l"), (8, 11, "u")]) + [(16, 12, "d")],
    walls=both([(4, 14, "v", 3), (12, 9, "h", 2), (9, 16, "v", 2)]) + [(15, 5, "h", 3)],
    camp=(16.5, 18.5), camp_hp=MAPS[0].camp_hp, waves=MAPS[0].waves, peak=MAPS[0].peak,
    bosses=MAPS[0].bosses, hp_mult=MAPS[0].hp_mult, boss_mult=MAPS[0].boss_mult,
    budget_mult=MAPS[0].budget_mult, armor_bonus=MAPS[0].armor_bonus, decor_density=0.2, seed=59,
    hp_growth=MAPS[0].hp_growth)


# ---------------------------------------------------------------- how it looks
SNOW = ("#c4d2e4", "#dfe8f2", "#f4f8fc")


class SnowTheme(ForestTheme):
    """Dusk in the mountains: deep snow, frozen mud on the roads, pines bent under their load."""

    decor_weights = {"pine": 7, "rock": 2, "drift": 5, "grass": 3, "log": 1, "stump": 1}
    ambient = (0.58, 0.64, 0.8)
    cloud = 0.14
    fog = 0.0
    vignette = 0.42
    grass = ramp("#6f829c", "#8596ae", "#9aa9be", "#acbacb", "#bdc9d7", "#d0d9e3", "#e2e8ee")
    ice = ramp("#6d8fb4", "#7ea2c4", "#93b6d3", "#b4d0e4")
    grass_blades = 0.0
    dirt = ramp("#56463a", "#675444", "#786351", "#8a735e", "#9b836c", "#ad967e")
    shadow_alpha = 85

    def ground(self, x, y, n, m, f):
        return pick(self.grass, n * 0.9 + f * 0.35 - 0.12, x, y)

    def road(self, x, y, n, m, f, din):
        if f > 0.7 and m > 0.45:                        # snow that the wind blew over it
            return pick(self.grass, f * 0.5, x, y)
        return pick(self.dirt, n * 0.5 + f * 0.4 - (0.25 if din < 1.5 else 0.0), x, y)

    def edge(self, x, y, base, dout):
        return mix(base, self.dirt[2], 0.45 - 0.12 * dout)[:3]

    def details(self, r):
        """A frozen pond by each road, and long soft ridges where the wind piled the snow up."""
        rng, buf = random.Random(r.map.d.seed + 5), r.buf
        for cx, cy in ((15.9 * T, 1.4 * T), (0.9 * T, 21.6 * T), (31.4 * T, 21.8 * T)):
            for y in range(int(cy - 24), int(cy + 24)):
                for x in range(int(cx - 34), int(cx + 34)):
                    if not (0 <= x < r.w and 0 <= y < r.h):
                        continue
                    n, f = r.noise[y * r.w + x], r.fine[y * r.w + x]
                    d = math.hypot((x - cx) / 30, (y - cy) / 17) + (n - 0.5) * 0.5
                    if r.dout[y * r.w + x] < 5 or d > 1:
                        continue
                    buf.set(x, y, (236, 243, 250) if d > 0.92 else pick(self.ice, f * 0.5 + n * 0.4, x, y))
            for _ in range(5):                          # cracks
                a, x, y = rng.uniform(0, math.tau), cx + rng.uniform(-14, 14), cy + rng.uniform(-6, 6)
                for _step in range(9):
                    if r.noise[min(r.h - 1, max(0, int(y))) * r.w + min(r.w - 1, max(0, int(x)))]:
                        buf.set(x, y, (214, 232, 244, 200))
                    a += rng.uniform(-0.5, 0.5)
                    x, y = x + math.cos(a), y + math.sin(a) * 0.6
        for _ in range(70):
            x, y, length = rng.randrange(r.w), rng.randrange(4, r.h - 4), rng.randint(10, 26)
            for i in range(length):
                px, py = x + i, int(y + 1.6 * math.sin(i / length * math.pi))
                if 0 <= px < r.w and r.dout[py * r.w + px] >= 5:
                    buf.set(px, py, (240, 246, 252, 70))
                    buf.set(px, py + 1, (70, 90, 125, 45))

    def decor(self, kind, rng):
        if kind == "pine":
            buf, rot = PixelBuffer(36, 36), rng.uniform(0, 1)
            for i, radius in enumerate((15, 12, 9, 6)):         # branches, then the snow on them
                x = y = 18 - i * 0.7
                buf.polygon(star(x, y, radius, 0.7, 11, rot + i * 0.29), "#14282a")
                buf.polygon(star(x - 0.4, y - 0.6, radius - 1, 0.68, 11, rot + i * 0.29), "#2b5148")
                buf.polygon(star(x - 0.8, y - 1, radius - 2.6, 0.55, 11, rot + i * 0.29), SNOW[min(2, i)])
            return buf, True, 1
        if kind == "drift":
            buf = PixelBuffer(22, 11)
            buf.ellipse(11, 7, 10, 3.6, (90, 110, 146, 120))
            buf.ellipse(10.5, 6, 9.5, 3.6, SNOW[0])
            buf.ellipse(9.5, 5, 7.5, 2.6, SNOW[1])
            buf.ellipse(8, 4.2, 4, 1.3, SNOW[2])
            return buf, False, 0
        if kind == "grass":                             # what still sticks out
            buf = PixelBuffer(10, 9)
            for i in range(5):
                x, top = 2 + i * 1.5, rng.randint(1, 4)
                buf.line(x, 8, x + rng.uniform(-1.5, 1.5), top, "#6e6248")
                buf.set(x, top, "#a89870")
            return buf, False, 0
        if kind == "rock":
            buf = PixelBuffer(18, 15)
            buf.ellipse(9, 8.5, 8, 5.6, "#23262e")
            buf.ellipse(9, 8, 7, 4.8, "#565c68")
            buf.ellipse(11, 10, 4, 2, "#424854")
            buf.ellipse(8, 5.6, 5.6, 2.9, SNOW[0])
            buf.ellipse(7.4, 4.8, 4.4, 2, SNOW[2])
            return buf, True, 0
        buf, solid, layer = super().decor(kind, rng)
        buf.ellipse(*{"log": (13, 3.2, 10, 1.4), "stump": (7, 6, 3.6, 2.8)}[kind], SNOW[1])
        return buf, solid, layer


_cover_wall = art_tiles.cover_wall


def cover_wall(theme, seed):
    buf = _cover_wall(theme, seed)
    if theme == "snow":
        rng = random.Random(seed)
        for x in range(1, T + 1):                       # snow on the top row of sandbags
            for y in range(1, 4 + rng.randint(0, 1)):
                buf.set(x, y, SNOW[2 if y < 3 else 0])
    return buf


class Mote(ambience.Mote):
    """Snowflakes: they fall, and sway a little."""

    def update(self, dt, t, rng):
        if self.kind != "snow":
            super().update(dt, t, rng)
            return
        self.x += (14 + 12 * math.sin(t * 0.8 + self.phase)) * dt
        self.y += 38 * self.speed * dt
        if self.y > 772:
            self.x, self.y = rng.uniform(-40, 1010), -6


class LowCampHUD(gameplay.HUD):
    """On this map the camp is where the tips and prompts would be, so they make room for it."""

    def __init__(self, scene, world):
        super().__init__(scene, world)
        if world.mapdef is FROZEN_PASS:
            self.tip.move_to(C.SCREEN_W // 2, 68)
            self.prompt.move_to(C.SCREEN_W // 2 - 32, C.SCREEN_H - 58)


# ---------------------------------------------------------------- the pictures for the map select
CARD_W = 104                                            # of the 128 that the game's own cards have


def paint_card(index):
    """A map's picture, cut to the narrower cards that fit four in a row."""
    from zombie_defense.content.art_scenes import paint_postcard        # only build.py needs these
    whole = paint_postcard(index) if index < 3 else paint_frozen_pass()
    left = (12, 8, 20, 13)[index]
    card = PixelBuffer(CARD_W, whole.h)
    for y in range(whole.h):
        i = (y * whole.w + left) * 4
        card.data[y * CARD_W * 4:(y + 1) * CARD_W * 4] = whole.data[i:i + CARD_W * 4]
    return card


def paint_frozen_pass():
    """Moonlight on two snowy mountains, and the two roads that meet at the camp fire."""
    from zombie_defense.content.art_scenes import PH, PW, Painter, pine
    rng, p = random.Random(63), Painter(PW, PH, seed=63)
    p.sky([(14, 20, 48), (40, 56, 100), (96, 116, 160), (170, 180, 206)], 0, 62)
    p.stars(34, 30)
    p.body(30, 16, 7, [(170, 180, 200), (226, 232, 240), (250, 252, 255)], seed=5, glow=(60, 80, 130),
           glow_r=30, glow_s=0.5)

    def peaks(x):
        return -34 * max(0, 1 - abs(x - 30) / 34) - 40 * max(0, 1 - abs(x - 104) / 38)
    tops = p.ridge(40, 64, 5, [(14, 1.0), (5, 0.5)], (66, 82, 122), (50, 64, 102), depth=34, x_shape=peaks)
    for x in range(PW):                                 # snow on the heights, brighter on the lit side
        top = int(tops[x])
        lit = x - (30 if x < 67 else 104) < 2
        for y in range(top, top + int((56 - top) * 0.55 + 3 * math.sin(x * 1.1) + rng.uniform(-1.5, 1.5))):
            p.put(x, y, (226, 234, 246) if lit else (158, 176, 210))
    trees = p.ridge(41, 68, 3, [(30, 1.0)], (134, 152, 188), (150, 168, 200), depth=12)
    p.treeline(trees, 26, 6, 13, (26, 44, 60), rim=(120, 146, 176), sink=2)
    p.ridge(42, 77, 3, [(44, 1.0)], (196, 208, 228), (120, 138, 176), depth=24)
    for road in ([(12, 97), (34, 88), (54, 82), (64, 78)], [(118, 97), (96, 88), (76, 82), (66, 78)]):
        for (x0, y0), (x1, y1) in zip(road, road[1:]):
            for k in range(60):
                x, y = x0 + (x1 - x0) * k / 59, y0 + (y1 - y0) * k / 59
                half = 0.8 + (y - 78) / 19 * 3.4
                for yy in range(int(y - half), int(y + half) + 1):
                    p.put(x, yy, (74, 62, 58) if abs(yy - y) < half - 0.7 else (100, 90, 92))
    p.glow(65, 75, 16, (170, 96, 30), 0.8)
    p.buf.polygon([(70, 77), (75, 69), (80, 77)], (150, 116, 60))       # the tent, and the fire
    p.buf.polygon([(74, 77), (75, 73), (77, 77)], (60, 40, 30))
    for x, y, color in ((65, 76, (255, 190, 90)), (64, 76, (255, 140, 50)), (65, 75, (255, 230, 150)),
                        (66, 76, (255, 150, 60))):
        p.put(x, y, color)
    for x, base, h in ((6, 86, 30), (20, 81, 20), (121, 88, 34), (108, 82, 20)):
        pine(p, x, base, h, (18, 34, 44), rim=(214, 226, 240), rim_dir=-1)
    for _ in range(46):
        p.put(rng.randrange(PW), rng.randrange(PH), (236, 242, 250))
    p.vignette(0.55)
    return p.buf


gameplay.HUD = LowCampHUD
art_tiles.THEMES["snow"] = SnowTheme
art_tiles.cover_wall = cover_wall
ambience.Mote = Mote
MAPS.append(FROZEN_PASS)
ambience.MOTES["snow"] = [("snow", 30, "#ffffff", "#ffffff")]
