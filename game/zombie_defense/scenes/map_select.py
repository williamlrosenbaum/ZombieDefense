"""Pick a map. Maps unlock in order; a run in progress can be resumed."""
from .. import config as C
from ..content.maps import MAPS
from ..engine.scene import Scene
from ..engine.ui import Text, Panel, dim_image, select_frame, backdrop


class CardRow:
    """Three framed map cards with a painted postcard on each, the chosen one marked
    with brass brackets and the others dimmed. Shared by map select and arcade select."""

    W, H, Y = 300, 440, 150

    def __init__(self, scene, height=440):
        self.scene = scene
        self.H = height
        c, tags = scene.canvas, scene.tags()
        gap = 32
        total = len(MAPS) * self.W + (len(MAPS) - 1) * gap
        x0 = C.SCREEN_W // 2 - total // 2
        self.card_x = [x0 + i * (self.W + gap) for i in range(len(MAPS))]
        self.shades = []
        for i, x in enumerate(self.card_x):
            Panel(c, tags, x - 10, self.Y - 10, self.W + 20, self.H + 20)
            px, py = x + (self.W - 256) // 2, self.Y + 8
            c.create_rectangle(px - 3, py - 3, px + 258, py + 194, fill="#05060c", outline="#8a7040",
                               width=2, tags=tags)
            scene.image(px, py, scene.app.assets.scene_image("card%d" % i))

    def finish(self):
        """Call after adding the card text: puts the dimming and the brackets on top."""
        c, tags = self.scene.canvas, self.scene.tags()
        for x in self.card_x:
            self.shades.append(self.scene.image(x - 10, self.Y - 10,
                                                dim_image(120, (0, 0, 0), self.W + 20, self.H + 20)))
        self.frame = self.scene.image(0, 0, select_frame(self.W + 36, self.H + 36))

    def raise_top(self):
        """Call after changing the card text later on: the same two go back on top."""
        for item in self.shades:
            self.scene.canvas.tag_raise(item)
        if self.shades:
            self.scene.canvas.tag_raise(self.frame)

    def select(self, index):
        for i, item in enumerate(self.shades):
            self.scene.canvas.itemconfigure(item, state="hidden" if i == index else "normal")
        self.scene.canvas.coords(self.frame, self.card_x[index] - 18, self.Y - 18)

    def pulse(self, t):
        self.scene.canvas.itemconfigure(self.frame, image=select_frame(self.W + 36, self.H + 36,
                                                                       int(t * 2.5) % 2 == 0))

    def hit(self, mx, my):
        for i, x in enumerate(self.card_x):
            if x - 10 <= mx <= x + self.W + 10 and self.Y - 10 <= my <= self.Y + self.H + 10:
                return i
        return None


class MapSelectScene(Scene):
    music = "menu"

    def enter(self):
        tags = self.tags()
        backdrop(self)
        cx = C.SCREEN_W // 2
        Text(self.canvas, tags, cx, 34, "SELECT A MAP", C.UI_GOLD, 5, "n", gradient=True,
             outline=(0, 0, 0))
        slot = self.app.slot
        Text(self.canvas, tags, cx, 100, "SLOT %d" % (slot.index + 1), C.UI_DIM, 2, "n")
        self.index = 0
        if slot.run:
            self.index = slot.run["map"]
        else:
            self.index = min(slot.unlocked, len(MAPS)) - 1
        self.cards = CardRow(self, 430)
        w, y = CardRow.W, CardRow.Y
        for i, m in enumerate(MAPS):
            x = self.cards.card_x[i]
            mid = x + w // 2
            if i + 1 > slot.unlocked:
                self.image(x + (w - 256) // 2, y + 8, dim_image(190, (0, 0, 0), 256, 192))
                Text(self.canvas, tags, mid, y + 90, "LOCKED", C.UI_RED, 3, "n", outline=(0, 0, 0))
            Text(self.canvas, tags, mid, y + 216, m.name, C.UI_TEXT, 3, "n")
            sub = m.subtitle if len(m.subtitle) < 26 else m.subtitle[:m.subtitle.index(".") + 1]
            Text(self.canvas, tags, mid, y + 254, sub, C.UI_DIM, 2, "n")
            best = slot.best_wave[i]
            Text(self.canvas, tags, mid, y + 292, "BEST: WAVE %d/%d" % (best, m.waves),
                 C.UI_TEXT, 2, "n")
            diff = ["NORMAL", "HARD", "BRUTAL"][i]
            Text(self.canvas, tags, mid, y + 318, "DIFFICULTY: " + diff,
                 [C.UI_GREEN, C.UI_GOLD, C.UI_RED][i], 2, "n")
            if slot.cleared[i]:
                Text(self.canvas, tags, mid, y + 348, "* CLEARED *", C.UI_GOLD, 2, "n")
            if slot.run and slot.run["map"] == i:
                Text(self.canvas, tags, mid, y + 380, "RESUME WAVE %d" % slot.run["wave"],
                     C.UI_GREEN, 2, "n")
        self.cards.finish()
        self.info = Text(self.canvas, tags, cx, 622, "", C.UI_RED, 2, "n", outline=(0, 0, 0))
        Text(self.canvas, tags, cx, 704, "A/D OR MOUSE: CHOOSE    ENTER: PLAY    ESC: BACK",
             C.UI_DIM, 2, "n")
        self.confirm = None
        self.highlight()

    def render(self):
        self.cards.pulse(self.time)

    def highlight(self):
        self.cards.select(self.index)
        self.info.set("")
        self.confirm = None

    def start(self):
        slot = self.app.slot
        i = self.index
        if i + 1 > slot.unlocked:
            self.info.set("CLEAR %s TO UNLOCK THIS MAP." % MAPS[i - 1].name)
            self.audio.sfx("denied")
            return
        from .gameplay import GameplayScene
        if slot.run and slot.run["map"] == i:
            self.app.reset(GameplayScene(self.app, i, resume=slot.run))
            return
        if slot.run and self.confirm != i:
            self.confirm = i
            self.info.set("THIS ENDS YOUR RUN ON %s (WAVE %d). ENTER AGAIN TO CONFIRM."
                          % (MAPS[slot.run["map"]].name, slot.run["wave"]))
            return
        slot.run = None
        self.audio.sfx("menu_select")
        from .story import play_map
        play_map(self.app, i)

    def update(self, dt):
        inp = self.input
        if inp.hit("escape"):
            self.app.pop()
            return
        if inp.typed_any("left", "a"):
            self.index = (self.index - 1) % len(MAPS)
            self.audio.sfx("menu_move")
            self.highlight()
        elif inp.typed_any("right", "d"):
            self.index = (self.index + 1) % len(MAPS)
            self.audio.sfx("menu_move")
            self.highlight()
        if inp.mouse_moved or inp.mouse_hit(1):
            i = self.cards.hit(inp.mouse_x, inp.mouse_y)
            if i is not None:
                if i != self.index:
                    self.index = i
                    self.audio.sfx("menu_move")
                    self.highlight()
                if inp.mouse_hit(1):
                    self.start()
        if inp.hit("return", "space", "kp_enter"):
            self.start()
