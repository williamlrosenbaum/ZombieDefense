"""Arcade mode screens: pick a map (all open, with its high scores) and the
end-of-run screen with the top-5 table."""
from .. import config as C
from ..content.maps import MAPS
from ..engine.scene import Scene
from ..engine.ui import Text, Panel, Menu, MenuItem, backdrop
from .results import heading_scale



class ArcadeSelectScene(Scene):
    """Every map is open in arcade mode. Cards show the top three scores."""

    music = "menu"
    heading, heading_size = "ARCADE", 5          # the web demo puts its own words here
    tagline = "NO WAVES. IT ONLY GETS HARDER. YOUR XP IS YOUR SCORE."

    def enter(self):
        from .map_select import CardRow
        tags = self.tags()
        backdrop(self)
        cx = C.SCREEN_W // 2
        Text(self.canvas, tags, cx, 30, self.heading, (150, 190, 255), self.heading_size, "n",
             gradient=True, outline=(0, 0, 0))
        Text(self.canvas, tags, cx, 96, self.tagline, C.UI_DIM, 2, "n")
        self.index = 0
        self.cards = CardRow(self, 440)
        w, y = CardRow.W, CardRow.Y
        scores = self.app.highscores
        for i, m in enumerate(MAPS):
            x = self.cards.card_x[i]
            Text(self.canvas, tags, x + w // 2, y + 214, m.name, C.UI_TEXT, 3, "n")
            diff = ["NORMAL", "HARD", "BRUTAL"][i]
            Text(self.canvas, tags, x + w // 2, y + 252, diff,
                 [C.UI_GREEN, C.UI_GOLD, C.UI_RED][i], 2, "n")
            Text(self.canvas, tags, x + w // 2, y + 286, "HIGH SCORES", C.UI_DIM, 2, "n")
            rows = scores.top(i)[:3]
            if not rows:
                Text(self.canvas, tags, x + w // 2, y + 314, "- NONE YET -", C.UI_DIM, 2, "n")
            for r, row in enumerate(rows):
                yy = y + 314 + r * 28
                Text(self.canvas, tags, x + 30, yy, "%d. %d XP" % (r + 1, row["xp"]),
                     C.UI_GOLD if r == 0 else C.UI_TEXT, 2)
                Text(self.canvas, tags, x + w - 30, yy, "%d KILLS" % row["kills"],
                     C.UI_DIM, 2, "ne")
        self.cards.finish()
        Text(self.canvas, tags, cx, 712, "A/D OR MOUSE: CHOOSE    ENTER: PLAY    ESC: BACK",
             C.UI_DIM, 2, "n")
        self.highlight()

    def render(self):
        self.cards.pulse(self.time)

    def highlight(self):
        self.cards.select(self.index)

    def start(self):
        from .gameplay import GameplayScene
        self.audio.sfx("menu_select")
        self.app.reset(GameplayScene(self.app, self.index, mode="arcade"))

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
                    return
        if inp.hit("return", "space", "kp_enter"):
            self.start()


class ArcadeOverScene(Scene):
    """End of an arcade run: the score, and where it lands in the map's top 5."""

    music = "gameover"
    music_loop = False

    def __init__(self, app, map_index, stats, place=None):
        super().__init__(app)
        self.map_index = map_index
        self.stats = stats
        self.place = place

    def enter(self):
        tags = self.tags()
        new_best = self.place == 1
        self.image(0, 0, self.app.assets.scene_image("victory" if new_best else "gameover"))
        x, w = 520, 480                      # framed window on the right, painting on the left
        cx = x + w // 2
        Panel(self.canvas, tags, x, 36, w, 696, alpha=225)
        head = "NEW HIGH SCORE!" if new_best else "GAME OVER"
        Text(self.canvas, tags, cx, 64, head, C.UI_GOLD if new_best else (240, 80, 70),
             heading_scale(head, w - 48), "n", gradient=True, outline=(0, 0, 0))
        Text(self.canvas, tags, cx, 124, "ARCADE - " + MAPS[self.map_index].name, C.UI_DIM, 2, "n")
        Text(self.canvas, tags, cx, 156, "%d XP" % self.stats.get("xp", 0), (150, 190, 255), 6, "n",
             gradient=True)
        line = "%d ZOMBIES KILLED" % self.stats.get("kills", 0)
        Text(self.canvas, tags, cx, 222, line, C.UI_TEXT, 2, "n")
        Text(self.canvas, tags, cx, 266, "TOP 5", C.UI_GOLD, 3, "n")
        rows = self.app.highscores.top(self.map_index)
        for r, row in enumerate(rows):
            y = 306 + r * 30
            col = C.UI_GOLD if self.place == r + 1 else C.UI_TEXT
            mark = ">" if self.place == r + 1 else " "
            Text(self.canvas, tags, x + 22, y, "%s%d." % (mark, r + 1), col, 2)
            Text(self.canvas, tags, x + 74, y, "%d XP" % row["xp"], col, 2)
            Text(self.canvas, tags, x + 310, y, "%d KILLS" % row["kills"], col, 2, "ne")
            Text(self.canvas, tags, x + w - 22, y, row.get("date", ""), C.UI_DIM, 2, "ne")
        if self.place is None:
            Text(self.canvas, tags, cx, 306 + 5 * 30 + 6, "NOT IN THE TOP 5 THIS TIME.", C.UI_DIM,
                 2, "n")
        self.menu = Menu(self, x + 110, 520, [
            MenuItem("PLAY AGAIN", self.again),
            MenuItem("CHOOSE MAP", self.choose),
            MenuItem("TITLE", self.title),
        ], spacing=44, scale=3)

    def again(self):
        from .gameplay import GameplayScene
        self.app.reset(GameplayScene(self.app, self.map_index, mode="arcade"))

    def choose(self):
        from .title import TitleScene
        self.app.reset(TitleScene(self.app))
        self.app.push(ArcadeSelectScene(self.app))

    def title(self):
        from .title import TitleScene
        self.app.reset(TitleScene(self.app))

    def update(self, dt):
        self.menu.update()
