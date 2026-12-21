"""Options: music / sound volume, screen shake and FPS counter."""
from .. import config as C
from ..engine.scene import Scene
from ..engine.ui import Text, Panel, Menu, MenuItem, Bar, dim_image


class OptionsScene(Scene):
    transparent = True

    def enter(self):
        tags = self.tags()
        self.image(0, 0, dim_image(235, (12, 16, 30)))
        cx = C.SCREEN_W // 2
        Panel(self.canvas, tags, cx - 330, 140, 660, 470)
        Text(self.canvas, tags, cx, 166, "OPTIONS", C.UI_GOLD, 5, "n", gradient=True)
        self.menu = Menu(self, cx - 280, 260, [
            MenuItem("MUSIC", lambda: self.change(1)),
            MenuItem("SOUND FX", lambda: self.change(1)),
            MenuItem("SCREEN SHAKE", lambda: self.change(1)),
            MenuItem("SHOW FPS", lambda: self.change(1)),
            MenuItem("BACK", self.back),
        ], spacing=56, scale=3)
        self.bars = [Bar(self.canvas, tags, cx + 20, 266, 200, 16, "#60b0ff", "#0a1a30"),
                     Bar(self.canvas, tags, cx + 20, 322, 200, 16, "#60e060", "#0a300a")]
        self.vals = [Text(self.canvas, tags, cx + 240, 262, "", C.UI_TEXT, 2),
                     Text(self.canvas, tags, cx + 240, 318, "", C.UI_TEXT, 2),
                     Text(self.canvas, tags, cx + 20, 372, "", C.UI_TEXT, 3),
                     Text(self.canvas, tags, cx + 20, 428, "", C.UI_TEXT, 3)]
        Text(self.canvas, tags, cx, 560, "A/D OR ENTER: CHANGE    ESC: BACK", C.UI_DIM, 2, "n")
        self.refresh()

    def refresh(self):
        s = self.app.settings
        self.bars[0].set(s["music"] / 10.0)
        self.bars[1].set(s["sfx"] / 10.0)
        self.vals[0].set("%d" % s["music"])
        self.vals[1].set("%d" % s["sfx"])
        self.vals[2].set("ON" if s["shake"] else "OFF", C.UI_GREEN if s["shake"] else C.UI_DIM)
        self.vals[3].set("ON" if s["show_fps"] else "OFF",
                         C.UI_GREEN if s["show_fps"] else C.UI_DIM)

    def change(self, step):
        s = self.app.settings
        i = self.menu.index
        if i == 0:
            s["music"] = max(0, min(10, s["music"] + step))
        elif i == 1:
            s["sfx"] = max(0, min(10, s["sfx"] + step))
            self.app.apply_settings()
            self.audio.sfx("coin")
        elif i == 2:
            s["shake"] = not s["shake"]
        elif i == 3:
            s["show_fps"] = not s["show_fps"]
        self.app.apply_settings()
        self.refresh()

    def back(self):
        self.app.settings.save()
        self.app.pop()

    def update(self, dt):
        inp = self.input
        if inp.hit("escape"):
            self.back()
            return
        if self.menu.index < 4:
            if inp.typed_any("left", "a"):
                self.change(-1)
            elif inp.typed_any("right", "d"):
                self.change(1)
        self.menu.update()
