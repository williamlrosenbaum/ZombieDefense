"""Arcade mode screens: pick a map (all open, with its high scores) and the
end-of-run screen with the top-5 table."""
from .. import config as C
from ..content.maps import MAPS
from ..engine.scene import Scene
from ..engine.ui import Text, Panel, Menu, MenuItem, backdrop
from .results import heading_scale

NO_NAME = "---"


def row_name(row):
    """The name on a score. Runs from before names, or where it was skipped, have none."""
    return str(row.get("name") or NO_NAME)


class NameEntry:
    """A one-line box for the player's name. `done` gets the name, or "" if it was skipped."""

    MAX = 10
    GRACE = 0.6             # seconds to let go of the fight's keys and mouse before it listens

    def __init__(self, scene, cx, y, name, done, title="YOU MADE THE LIST! TYPE YOUR NAME",
                 save="ENTER: SAVE"):
        self.scene, self.done = scene, done
        self.name = name[:self.MAX]
        self.wait = self.GRACE
        self.tag = scene.tag + "name"
        c, tags = scene.canvas, scene.tags(self.tag)
        Text(c, tags, cx, y, title, C.UI_GOLD, 2, "n")
        scene.rect(cx - 124, y + 32, 248, 46, "#080a18", C.UI_BORDER, 2, self.tag)
        self.text = Text(c, tags, cx - 108, y + 44, "", C.UI_TEXT, 3)
        self.save = Text(c, tags, cx - 124, y + 98, save, C.UI_GREEN, 2)
        self.skip = Text(c, tags, cx + 124, y + 98, "ESC: SKIP", C.UI_DIM, 2, "ne")

    def _over(self, text):
        w, h = text.size()
        x = text.x - (w if text.anchor == "ne" else 0)
        mx, my = self.scene.input.mouse
        return x - 10 <= mx <= x + w + 10 and text.y - 10 <= my <= text.y + h + 10

    def finish(self, name):
        self.scene.audio.sfx("menu_select")
        self.scene.canvas.delete(self.tag)
        self.done(name.strip())

    def update(self, dt):
        if self.wait > 0:
            self.wait -= dt
            return
        inp = self.scene.input
        before = self.name
        for key in inp.typed:                       # in the order they were typed
            if key == "backspace":
                self.name = self.name[:-1]
                continue
            if key not in inp.pressed:              # a held key repeats: only its first press counts
                continue
            ch = {"space": " ", "minus": "-"}.get(key, key)
            if len(ch) == 1 and (ch.isascii() and ch.isalnum() or ch in "- "):
                if len(self.name) < self.MAX and (self.name or ch != " "):
                    self.name += ch.upper()
        if self.name != before:
            self.scene.audio.sfx("menu_move")
        click = inp.mouse_hit(1)
        if inp.hit("return", "kp_enter") or click and self._over(self.save):
            self.finish(self.name)
        elif inp.hit("escape") or click and self._over(self.skip):
            self.finish("")

    def render(self):
        full = len(self.name) >= self.MAX
        self.text.set(self.name + ("_" if not full and self.scene.time % 1.0 < 0.6 else ""))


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
        for i, m in enumerate(MAPS):
            x = self.cards.card_x[i]
            Text(self.canvas, tags, x + w // 2, y + 214, m.name, C.UI_TEXT, 3, "n")
            diff = ["NORMAL", "HARD", "BRUTAL"][i]
            Text(self.canvas, tags, x + w // 2, y + 252, diff,
                 [C.UI_GREEN, C.UI_GOLD, C.UI_RED][i], 2, "n")
        self.draw_scores()
        self.cards.finish()
        Text(self.canvas, tags, cx, 712, "A/D OR MOUSE: CHOOSE    ENTER: PLAY    ESC: BACK",
             C.UI_DIM, 2, "n")
        self.highlight()

    def draw_scores(self):
        """The top three on each card. Can be called again when the scores have changed."""
        tag = self.tag + "scores"
        self.canvas.delete(tag)
        tags = self.tags(tag)
        w, y = self.cards.W, self.cards.Y
        for i, x in enumerate(self.cards.card_x):
            rows = self.app.highscores.top(i)[:3]
            Text(self.canvas, tags, x + w // 2, y + 286, self.scores_heading(), C.UI_DIM, 2, "n")
            if not rows:
                Text(self.canvas, tags, x + w // 2, y + 314, "- NONE YET -", C.UI_DIM, 2, "n")
            for r, row in enumerate(rows):
                yy = y + 314 + r * 28
                Text(self.canvas, tags, x + 24, yy, "%d. %s" % (r + 1, row_name(row)),
                     C.UI_GOLD if r == 0 else C.UI_TEXT, 2)
                Text(self.canvas, tags, x + w - 24, yy, "%d XP" % row["xp"], C.UI_DIM, 2, "ne")
        self.cards.raise_top()

    def scores_heading(self):
        return "HIGH SCORES"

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
    """End of an arcade run: the score, and where it lands in the map's top 5.
    A run that makes the list can be given a name before the menu comes up."""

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
        Text(self.canvas, tags, cx, 266, self.table_heading(), C.UI_GOLD, 3, "n")
        rows = self.app.highscores.top(self.map_index)
        for r, row in enumerate(rows):
            y = 306 + r * 30
            col = C.UI_GOLD if self.place == r + 1 else C.UI_TEXT
            mark = ">" if self.place == r + 1 else " "
            Text(self.canvas, tags, x + 22, y, "%s%d." % (mark, r + 1), col, 2)
            name = Text(self.canvas, tags, x + 74, y, row_name(row), col, 2)
            if self.place == r + 1:
                self.name_text = name
            Text(self.canvas, tags, x + 330, y, "%d XP" % row["xp"], col, 2, "ne")
            Text(self.canvas, tags, x + w - 22, y, "%d KILLS" % row["kills"], col, 2, "ne")
        if self.place is None:
            Text(self.canvas, tags, cx, 306 + 5 * 30 + 6, self.missed_text(), C.UI_DIM, 2, "n")
        self.menu = self.entry = None
        if self.wants_name():
            self.entry = NameEntry(self, cx, 490, self.app.settings["name"], self.named)
        else:
            self.show_menu()

    def table_heading(self):
        return "TOP 5"

    def missed_text(self):
        return "NOT IN THE TOP 5 THIS TIME."

    def wants_name(self):
        return self.place and self.stats.get("xp", 0) > 0

    def named(self, name):
        self.entry = None
        if name:
            self.app.highscores.set_name(self.map_index, self.place, name)
            self.app.settings["name"] = name            # filled in for them next time
            self.app.settings.save()
            self.name_text.set(name)
        self.show_menu()

    def show_menu(self):
        self.menu = Menu(self, 630, 520, [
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
        if self.entry:
            self.entry.update(dt)
        else:
            self.menu.update()

    def render(self):
        if self.entry:
            self.entry.render()
