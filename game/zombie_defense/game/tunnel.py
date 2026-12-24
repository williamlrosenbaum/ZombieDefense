"""The zombie tunnel on the Forest and the Wasteland.

It sits boarded up beside an old dirt trail until the later waves. Then a short
cutscene plays: the game freezes, the ground shakes, a red marker points at the
tunnel, and it bursts open. After that, small groups of zombies crawl out of it
every wave and walk the trail to the road, joining it about halfway to the camp.
"""
import math
import random

from .entity import SpriteItem

RUMBLE_TIME = 2.6           # shaking before it bursts
CUTSCENE_TIME = 5.0         # whole cutscene, including a beat to read the banner
MARK_TIME = 8.0             # the red marker keeps pulsing a little after it ends


class Tunnel:
    def __init__(self, world):
        self.world = world
        gm = world.map
        c, r = gm.tunnel_mouth
        from .. import config as C
        self.x, self.y = (c + 0.5) * C.TILE, (r + 0.5) * C.TILE
        self.theme = "wasteland" if world.mapdef.theme == "wasteland" else "forest"
        self.state = "sealed"       # sealed -> waiting -> opening -> open
        self.delay = 0.0
        self.t = 0.0
        self.mark_t = 0.0
        self.sprite = SpriteItem(world, "ground")
        self.ring = world.new_item("oval", "overlay", outline="#ff3030", width=3)
        self.arrow = world.new_item("line", "overlay", fill="#ff3030", width=4, arrow="last",
                                    arrowshape=(12, 14, 6))

    # ------------------------------------------------------------ control
    def schedule(self, delay):
        """Start the cutscene after `delay` seconds of normal play."""
        if self.state == "sealed":
            self.state = "waiting"
            self.delay = delay

    def open_now(self):
        """Already open (loading a save from after it broke open)."""
        self.state = "open"

    @property
    def cutscene(self):
        return self.state == "opening"

    def puff(self):
        """Dust when zombies climb out."""
        for _ in range(6):
            a = random.uniform(0, math.tau)
            sp = random.uniform(20, 60)
            self.world.effects.particle(self.x, self.y, math.cos(a) * sp, math.sin(a) * sp,
                                        "#8a6a48", 0.6, 3, 2.0)

    # ------------------------------------------------------------ update
    def update(self, dt):
        """Normal-play update (the world is running)."""
        if self.state == "waiting":
            self.delay -= dt
            if self.delay <= 0:
                self.state = "opening"
                self.t = 0.0
                w = self.world
                w.audio.sfx("rumble")
                w.events.append(("tunnel_rumble", None))
        if self.mark_t > 0:
            self.mark_t -= dt

    def update_cutscene(self, dt):
        """Runs while everything else is frozen."""
        w = self.world
        before = self.t
        self.t += dt
        if self.t < RUMBLE_TIME:
            w.shake = min(10.0, max(w.shake, 1.5 + 4.0 * self.t / RUMBLE_TIME)) \
                if w.shake_enabled else 0.0
            if random.random() < 0.5:                         # dust and pebbles
                a = random.uniform(0, math.tau)
                w.effects.particle(self.x + math.cos(a) * 14, self.y + math.sin(a) * 10,
                                   random.uniform(-30, 30), random.uniform(-50, -10),
                                   random.choice(("#8a6a48", "#6a6a66", "#a08060")), 0.5, 2, 1.5)
            if before < 1.3 <= self.t:
                w.audio.sfx("rumble")
        elif before < RUMBLE_TIME:
            self.burst()
        if self.t >= CUTSCENE_TIME:
            self.state = "open"
            self.mark_t = MARK_TIME - CUTSCENE_TIME

    def burst(self):
        w = self.world
        self.state = "opening"
        w.effects.anim(self.x, self.y, "bigboom", 5, fps=12)
        w.audio.sfx("tunnel_burst")
        w.add_shake(10)
        for _ in range(26):                                   # rocks and broken boards
            a = random.uniform(0, math.tau)
            sp = random.uniform(90, 260)
            w.effects.particle(self.x, self.y, math.cos(a) * sp, math.sin(a) * sp,
                               random.choice(("#6a4424", "#8a6034", "#6a6a66", "#9a9a92")),
                               random.uniform(0.5, 0.9), random.choice((3, 4)), 3.0)
        w.events.append(("tunnel_open", None))

    # ------------------------------------------------------------ drawing
    def render(self):
        w = self.world
        opened = int(self.state == "open" or (self.cutscene and self.t >= RUMBLE_TIME))
        self.sprite.set(w.assets.img("tunnel_%s_%d" % (self.theme, opened)), self.x, self.y)
        c = w.canvas
        show_mark = self.cutscene or self.mark_t > 0
        if not show_mark:
            c.coords(self.ring, -10, -10, -10, -10)
            c.coords(self.arrow, -10, -10, -10, -10)
            return
        clock = self.t if self.cutscene else MARK_TIME - self.mark_t
        pulse = 34 + 6 * math.sin(clock * 8)
        x, y = self.x + w.ox, self.y + w.oy
        c.coords(self.ring, x - pulse, y - pulse * 0.8, x + pulse, y + pulse * 0.8)
        # arrow points at the tunnel from the side nearest the middle of the screen
        dx = 1 if self.x < w.map.width / 2 else -1
        dy = 1 if self.y < w.map.height / 2 else -1
        bob = 6 * math.sin(clock * 6)
        tip = (x + dx * (pulse + 6), y + dy * (pulse * 0.8 + 6))
        c.coords(self.arrow, tip[0] + dx * (60 + bob), tip[1] + dy * (60 + bob), tip[0], tip[1])
        visible = int(clock * 4) % 2 == 0 or self.cutscene
        c.itemconfigure(self.ring, state="normal" if visible else "hidden")
        c.itemconfigure(self.arrow, state="normal" if visible else "hidden")
