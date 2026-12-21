"""Credits screen."""
from .. import config as C
from ..engine.scene import Scene
from ..engine.ui import Text, backdrop

LINES = [
    ("ZOMBIE DEFENSE", (130, 230, 90), 5),
    ("", None, 2),
    ("GAME DESIGN", C.UI_GOLD, 3),
    (C.DESIGNER_NAME.upper(), C.UI_TEXT, 3),
    ("", None, 2),
    ("CODE, PIXEL ART, MUSIC AND SOUND", C.UI_GOLD, 3),
    ("WRITTEN IN PYTHON WITH AI ASSISTANCE", C.UI_TEXT, 2),
    ("EVERY SPRITE IS DRAWN BY CODE.", C.UI_DIM, 2),
    ("EVERY NOTE IS SYNTHESIZED BY CODE.", C.UI_DIM, 2),
    ("", None, 2),
    ("BUILT WITH", C.UI_GOLD, 3),
    ("PYTHON + TKINTER. NO PYGAME.", C.UI_TEXT, 2),
    ("", None, 2),
    ("THANKS FOR PLAYING!", (230, 70, 50), 4),
]


class CreditsScene(Scene):
    def enter(self):
        tags = self.tags()
        backdrop(self, 200)
        self.texts = []
        y = C.SCREEN_H + 20
        for text, color, scale in LINES:
            if text:
                self.texts.append((Text(self.canvas, tags, C.SCREEN_W // 2, y, text, color, scale,
                                        "n", gradient=scale >= 4), y))
            y += 18 * scale // 2 + 24
        self.height = y - C.SCREEN_H
        Text(self.canvas, tags, C.SCREEN_W - 20, 16, "ESC: BACK", C.UI_DIM, 2, "ne")
        self.offset = 0.0

    def update(self, dt):
        if self.input.hit("escape", "return", "space") or self.input.mouse_hit(1):
            self.app.pop()
            return
        stop = C.SCREEN_H - (C.SCREEN_H - self.height) // 2     # block ends up centred
        self.offset = min(stop, self.offset + 60 * dt)

    def render(self):
        for t, y in self.texts:
            t.move_to(C.SCREEN_W // 2, int(y - self.offset))
