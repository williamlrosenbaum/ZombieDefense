"""Title screen: a painted night scene (the camp on the hill, the horde coming up the
road) with drifting fog, a flickering fire, twinkling stars and the menu in a frame."""
import math
import random

from .. import config as C
from ..content import art_scenes as S
from ..engine.scene import Scene
from ..engine.ui import Text, Menu, MenuItem, Panel

SKY_H = 300                     # stars twinkle above this line (screen pixels)


class TitleScene(Scene):
    music = "title"

    def enter(self):
        tags = self.tags()
        a = self.app.assets
        parts = a.title_parts()
        sc = C.SCALE
        self.image(0, 0, a.scene_image("title"))
        rng = random.Random()
        # twinkling stars (small squares that brighten now and then)
        self.stars = []
        while len(self.stars) < 16:
            x, y = rng.randrange(0, C.SCREEN_W), rng.randrange(8, SKY_H)
            if math.hypot(x - 840, y - 152) < 90:         # not on the moon
                continue
            item = self.canvas.create_rectangle(x, y, x + 2, y + 2, fill="#c8d0f0", outline="",
                                                tags=tags)
            self.stars.append([item, rng.uniform(0, 6.28), rng.uniform(1.0, 3.0)])
        self.meteor = self.canvas.create_line(0, 0, 0, 0, fill="#e8ecff", width=2, tags=tags,
                                              state="hidden")
        self.meteor_t = rng.uniform(4, 9)
        self.meteor_path = None
        # back fog strip, the camp fire, the horde, front fog strip
        self.fog = []
        for k, (img, y, speed) in enumerate(((parts["fog"][0], 286 * sc, 7.0),
                                             (parts["fog"][1], 352 * sc, 13.0))):
            pair = [self.image(0, y, img), self.image(C.SCREEN_W, y, img)]
            self.fog.append((pair, speed))
            if k == 0:
                self.flames = parts["flames"]
                self.fire = self.image(S.FIRE[0] * sc, (S.FIRE[1] + 1) * sc, self.flames[0], "s")
                self.horde = []
                for i, (img0, x, y0) in enumerate(parts["horde"][0]):
                    item = self.image(x * sc, y0 * sc, img0)
                    self.horde.append((item, x * sc, y0 * sc, rng.uniform(0, 6.28),
                                       rng.uniform(0.5, 0.9)))
        self.horde_frames = parts["horde"]
        self.embers = []
        # the logo and the menu window
        cx = C.SCREEN_W // 2
        self.logo1 = self.image(cx, 52, parts["logo1"], "n")
        self.logo2 = self.image(cx, 150, parts["logo2"], "n")
        Text(self.canvas, tags, cx, 246, "HOLD THE CAMP.  SURVIVE THE NIGHT.", (190, 196, 220), 2,
             "n", outline=(0, 0, 0))
        Panel(self.canvas, tags, cx - 196, 286, 392, 372, alpha=200)
        has_save = self.app.saves.most_recent() is not None
        self.menu = Menu(self, cx - 128, 316, [
            MenuItem("NEW GAME", self.new_game),
            MenuItem("CONTINUE", self.continue_game, enabled=has_save),
            MenuItem("LOAD GAME", self.load_game, enabled=has_save),
            MenuItem("ARCADE", self.arcade),
            MenuItem("INSTRUCTIONS", self.manual),
            MenuItem("OPTIONS", self.options),
            MenuItem("CREDITS", self.credits),
            MenuItem("QUIT", self.app.quit),
        ], spacing=42, scale=3)
        Text(self.canvas, tags, 16, C.SCREEN_H - 28, "V%s" % C.VERSION, C.UI_DIM, 2)
        Text(self.canvas, tags, C.SCREEN_W - 16, C.SCREEN_H - 28,
             "W/S + ENTER OR MOUSE", C.UI_DIM, 2, "ne")

    def resume(self):
        super().resume()
        has_save = self.app.saves.most_recent() is not None
        self.menu.items[1].enabled = has_save
        self.menu.items[2].enabled = has_save
        self.menu.refresh()

    # ------------------------------------------------------------ actions
    def new_game(self):
        from .slots import SlotScene
        self.app.push(SlotScene(self.app, "new"))

    def continue_game(self):
        slot = self.app.saves.most_recent()
        if slot is None:
            return
        self.app.slot = slot
        if slot.run:
            from .gameplay import GameplayScene
            self.app.reset(GameplayScene(self.app, slot.run["map"], resume=slot.run))
        else:
            from .map_select import MapSelectScene
            self.app.push(MapSelectScene(self.app))

    def load_game(self):
        from .slots import SlotScene
        self.app.push(SlotScene(self.app, "load"))

    def arcade(self):
        from .arcade import ArcadeSelectScene
        self.app.push(ArcadeSelectScene(self.app))

    def manual(self):
        from .manual import ManualScene
        self.app.push(ManualScene(self.app))

    def options(self):
        from .options import OptionsScene
        self.app.push(OptionsScene(self.app))

    def credits(self):
        from .credits import CreditsScene
        self.app.push(CreditsScene(self.app))

    # ------------------------------------------------------------ loop
    def update(self, dt):
        self.menu.update()
        # embers drifting up from the fire
        fx, fy = S.FIRE[0] * C.SCALE, (S.FIRE[1] - 6) * C.SCALE
        if random.random() < dt * 9 and len(self.embers) < 14:
            item = self.canvas.create_rectangle(0, 0, 2, 2, fill="#ffb040", outline="",
                                                tags=self.tags())
            self.embers.append([item, fx + random.uniform(-8, 8), fy, random.uniform(-14, 14),
                                random.uniform(30, 60), random.uniform(1.0, 2.2)])
        for e in self.embers[:]:
            e[1] += (e[3] + math.sin(self.time * 3 + e[4]) * 10) * dt
            e[2] -= e[4] * dt
            e[5] -= dt
            if e[5] <= 0:
                self.canvas.delete(e[0])
                self.embers.remove(e)
        # an occasional shooting star
        self.meteor_t -= dt
        if self.meteor_t <= 0 and self.meteor_path is None:
            x = random.uniform(120, C.SCREEN_W - 260)
            self.meteor_path = [x, random.uniform(20, 140), 0.0]
        if self.meteor_path is not None:
            self.meteor_path[2] += dt
            if self.meteor_path[2] > 0.7:
                self.meteor_path = None
                self.meteor_t = random.uniform(6, 14)

    def render(self):
        t = self.time
        if self._hidden:
            return
        c = self.canvas
        bob = int(math.sin(t * 2.0) * 3)
        c.coords(self.logo1, C.SCREEN_W // 2, 52 + bob)
        c.coords(self.logo2, C.SCREEN_W // 2, 150 - bob)
        c.itemconfigure(self.fire, image=self.flames[int(t * 10) % len(self.flames)])
        for pair, speed in self.fog:
            off = int(t * speed) % C.SCREEN_W
            off -= off % C.SCALE
            y = c.coords(pair[0])[1]
            c.coords(pair[0], -off, y)
            c.coords(pair[1], C.SCREEN_W - off, y)
        for i, (item, x, y, phase, rate) in enumerate(self.horde):
            frame = int(t * rate + phase) % 2
            c.itemconfigure(item, image=self.horde_frames[frame][i][0])
            c.coords(item, x, y + (C.SCALE if math.sin(t * rate * 3 + phase) > 0.6 else 0))
        for star in self.stars:
            v = math.sin(t * star[2] + star[1])
            c.itemconfigure(star[0], state="normal" if v > 0.2 else "hidden",
                            fill="#ffffff" if v > 0.85 else "#a8b0d8")
        for e in self.embers:
            life = e[5]
            c.coords(e[0], e[1], e[2], e[1] + 2, e[2] + 2)
            c.itemconfigure(e[0], fill="#ffd070" if life > 1.2 else ("#ff8030" if life > 0.5 else "#a03010"))
        if self.meteor_path is not None:
            x, y, k = self.meteor_path
            hx, hy = x + k * 420, y + k * 160
            c.coords(self.meteor, hx - 60, hy - 23, hx, hy)
            c.itemconfigure(self.meteor, state="normal")
        else:
            c.itemconfigure(self.meteor, state="hidden")
