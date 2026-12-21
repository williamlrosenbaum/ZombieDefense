"""Ambient life on the map: fireflies, drifting dust and embers rising from fires.

None of it touches the gameplay. It is a small fixed pool of canvas items that
drift around the screen, so it costs the same every frame however busy a wave is.
"""
import math
import random
import sys

from .. import config as C

STIPPLE_SOLID = sys.platform == "darwin"

# per theme: (kind, how many, core colour, dim colour)
MOTES = {
    "meadow": [("firefly", 16, "#e8ff7a", "#6a8a2a")],
    "forest": [("firefly", 26, "#b8ff8a", "#3a6a2a")],
    "wasteland": [("dust", 34, "#e0c088", "#a08050")],
}


class Mote:
    """One firefly or speck of dust."""

    def __init__(self, amb, kind, color, dim, rng):
        self.amb = amb
        self.kind = kind
        self.color, self.dim = color, dim
        self.x = rng.uniform(0, C.SCREEN_W)
        self.y = rng.uniform(0, C.SCREEN_H)
        self.vx = rng.uniform(-12, 12)
        self.vy = rng.uniform(-12, 12)
        self.phase = rng.uniform(0, math.tau)
        self.speed = rng.uniform(0.7, 1.6)       # how fast it pulses
        self.lit = None
        world = amb.world
        if kind == "firefly":
            # macOS Tk draws stipple patterns solid, so the soft halo is Windows only
            self.halo = None if STIPPLE_SOLID else world.new_item("rect", "effect", fill=dim,
                                                                  stipple="gray25")
            self.core = world.new_item("rect", "effect", fill=color)
        else:
            self.halo = None
            self.core = world.new_item("rect", "effect", fill=color,
                                       stipple="" if STIPPLE_SOLID else "gray50")
            self.size = rng.choice((2, 2, 4))

    def update(self, dt, t, rng):
        if self.kind == "firefly":
            # wander: a slowly turning random walk
            self.vx += rng.uniform(-40, 40) * dt
            self.vy += rng.uniform(-40, 40) * dt
            sp = math.hypot(self.vx, self.vy)
            if sp > 22:
                self.vx, self.vy = self.vx / sp * 22, self.vy / sp * 22
        else:
            # dust rides the wind from the west, bobbing up and down
            self.vx = 34 + 14 * math.sin(t * 0.7 + self.phase)
            self.vy = 8 * math.sin(t * 1.9 + self.phase * 2)
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.x < -10:
            self.x += C.SCREEN_W + 20
        elif self.x > C.SCREEN_W + 10:
            self.x -= C.SCREEN_W + 20
        if self.y < -10:
            self.y += C.SCREEN_H + 20
        elif self.y > C.SCREEN_H + 10:
            self.y -= C.SCREEN_H + 20

    def render(self, t):
        c = self.amb.world.canvas
        ox, oy = self.amb.world.ox, self.amb.world.oy
        x, y = int(self.x + ox) // 2 * 2, int(self.y + oy) // 2 * 2
        if self.kind == "firefly":
            glow = math.sin(t * self.speed * 2.2 + self.phase)
            lit = glow > 0.1
            if lit != self.lit:
                self.lit = lit
                state = "normal" if lit else "hidden"
                c.itemconfigure(self.core, state=state)
                if self.halo:
                    c.itemconfigure(self.halo, state=state)
            if lit:
                c.coords(self.core, x, y, x + 2, y + 2)
                if self.halo:
                    c.coords(self.halo, x - 2, y - 2, x + 4, y + 4)
        else:
            s = self.size
            c.coords(self.core, x, y, x + s, y + s)


class Ambience:
    EMBER_RATE = 0.12           # seconds between embers from the camp fire

    def __init__(self, world):
        self.world = world
        self.t = 0.0
        self.rng = random.Random()
        self.motes = []
        for kind, count, color, dim in MOTES.get(world.mapdef.theme, []):
            for _ in range(count):
                self.motes.append(Mote(self, kind, color, dim, self.rng))
        t = C.TILE
        self.fires = [((c + 0.5) * t, (r + 0.5) * t) for kind, c, r in world.map.decor
                      if kind == "firebarrel"]
        self.ember_t = 0.0

    def update(self, dt):
        self.t += dt
        rng = self.rng
        for m in self.motes:
            m.update(dt, self.t, rng)
        self.ember_t -= dt
        if self.ember_t <= 0:
            self.ember_t = self.EMBER_RATE
            fx = self.world.effects
            camp = self.world.camp
            sources = [(camp.x, camp.y - 6)] + [(x, y - 4) for x, y in self.fires]
            x, y = rng.choice(sources)
            fx.particle(x + rng.uniform(-5, 5), y, rng.uniform(-12, 12), rng.uniform(-70, -40),
                        rng.choice(("#ffb030", "#ff7a20", "#ffe080")), rng.uniform(0.6, 1.1),
                        2, 0.6)

    def render(self):
        for m in self.motes:
            m.render(self.t)
