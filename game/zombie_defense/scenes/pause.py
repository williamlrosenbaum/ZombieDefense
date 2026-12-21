"""Pause menu drawn over the frozen game."""
from .. import config as C
from ..engine.scene import Scene
from ..engine.ui import Text, Panel, Menu, MenuItem, dim_image


class PauseScene(Scene):
    transparent = True
    note = ("PROGRESS IS SAVED AT THE START", "OF EVERY BUILD PHASE.")   # the web demo has its own

    def __init__(self, app, game):
        super().__init__(app)
        self.game = game

    def enter(self):
        self.audio.music.set_volume(self.audio.music_volume * 0.4)
        tags = self.tags()
        self.image(0, 0, dim_image(150))
        cx = C.SCREEN_W // 2
        Panel(self.canvas, tags, cx - 230, 170, 460, 400)
        Text(self.canvas, tags, cx, 196, "PAUSED", C.UI_GOLD, 5, "n", gradient=True)
        self.menu = Menu(self, cx - 150, 280, [
            MenuItem("RESUME", self.app.pop),
            MenuItem("INSTRUCTIONS", self.manual),
            MenuItem("OPTIONS", self.options),
            MenuItem("QUIT TO TITLE", self.quit_title),
        ], spacing=48, scale=3)
        Text(self.canvas, tags, cx, 500, self.note[0], C.UI_DIM, 2, "n")
        Text(self.canvas, tags, cx, 520, self.note[1], C.UI_DIM, 2, "n")

    def exit(self):
        self.audio.music.set_volume(self.audio.music_volume)
        super().exit()

    def manual(self):
        from .manual import ManualScene
        self.app.push(ManualScene(self.app))

    def options(self):
        from .options import OptionsScene
        self.app.push(OptionsScene(self.app))

    def quit_title(self):
        from .title import TitleScene
        self.app.reset(TitleScene(self.app))

    def resume(self):
        pass

    def update(self, dt):
        if self.input.hit("escape"):
            self.app.pop()
            return
        self.menu.update()
