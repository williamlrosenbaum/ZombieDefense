"""The demo's start screen: four maps, each with Single player and Co-op. The chosen map shows the
two buttons, and the best scores of whichever one is lit. Co-op is a page of its own (web/coop/).

Importing this file switches it on. It comes before web_scores.py, which adds the shared scores and
the name box to it; the desktop game keeps its own map select."""
import tkweb

from zombie_defense import config as C
from zombie_defense.content.maps import MAPS
from zombie_defense.engine.ui import Panel, Text, backdrop, dim_image, select_frame
from zombie_defense.scenes import arcade

SINGLE, COOP = 0, 1
MODES = ("SINGLE PLAYER", "CO-OP")
DARK = (26, 18, 6)


class MapMenu(arcade.ArcadeSelectScene):
    heading, heading_size = "ZOMBIE DEFENSE", 7
    tagline = "DEMO VERSION OF ZOMBIE DEFENSE BUILT FOR THE WEB."
    W, H, GAP, Y = 220, 470, 28, 150
    BUTTONS, BUTTON_H = 390, 37             # where on the card the first one is, and how far to the next
    mode = SINGLE

    def enter(self):
        c, tags, cx = self.canvas, self.tags(), C.SCREEN_W // 2
        backdrop(self)
        Text(c, tags, cx, 28, self.heading, (150, 190, 255), self.heading_size, "n", gradient=True,
             outline=(0, 0, 0))
        Text(c, tags, cx, 94, self.tagline, C.UI_DIM, 2, "n")
        left = cx - (len(MAPS) * (self.W + self.GAP) - self.GAP) // 2
        self.xs = [left + i * (self.W + self.GAP) for i in range(len(MAPS))]
        self.index = 0
        for i, x in enumerate(self.xs):
            mid = x + self.W // 2
            Panel(c, tags, x - 8, self.Y - 8, self.W + 16, self.H + 16)
            c.create_rectangle(mid - 107, self.Y + 5, mid + 106, self.Y + 202, fill="#05060c",
                               outline="#8a7040", width=2, tags=tags)
            self.image(mid - 104, self.Y + 8, self.app.assets.scene_image("card%d" % i))
            Text(c, tags, mid, self.Y + 214, MAPS[i].name, C.UI_TEXT, 3, "n")
        self.shades = [self.image(x - 8, self.Y - 8, dim_image(120, (0, 0, 0), self.W + 16, self.H + 16))
                       for x in self.xs]
        self.frame = self.image(0, 0, select_frame(self.W + 32, self.H + 32))
        Text(c, tags, cx, 706, "CLICK A MODE, OR USE WASD AND ENTER", C.UI_DIM, 2, "n")
        self.draw_scores()
        self.highlight()

    # ------------------------------------------------------------ the scores on the cards
    def draw_scores(self):
        """Can be called again when the scores have changed."""
        for i in range(len(MAPS)):
            self.draw_board(i)

    def draw_board(self, i):
        coop = self.mode == COOP and i == self.index
        tag = self.tag + "scores%d" % i
        self.canvas.delete(tag)
        tags = self.tags(tag)
        x, y = self.xs[i], self.Y + 250
        rows = self.app.highscores.coop_top(i) if coop else self.app.highscores.top(i)
        Text(self.canvas, tags, x + self.W // 2, y, "TOP PAIRS" if coop else self.scores_heading(), C.UI_DIM,
             2, "n")
        if not rows:
            Text(self.canvas, tags, x + self.W // 2, y + 26, "- NONE YET -", C.UI_DIM, 2, "n")
        y += 24
        for place, row in enumerate(rows[:3 if coop else 5]):
            color = C.UI_GOLD if place == 0 else C.UI_TEXT
            Text(self.canvas, tags, x + self.W - 12, y, str(row["xp"]), C.UI_DIM, 2, "ne")
            if coop:
                first, second = row["names"]
                Text(self.canvas, tags, x + 12, y, first, color, 2)
                Text(self.canvas, tags, x + 12, y + 17, "+ " + second, color, 2)
                y += 38
            else:
                Text(self.canvas, tags, x + 12, y, arcade.row_name(row), color, 2)
                y += 22
        self.canvas.tag_raise(self.shades[i])

    # ------------------------------------------------------------ choosing
    def highlight(self):
        """Light up the chosen map, and its chosen button."""
        for i, shade in enumerate(self.shades):
            self.canvas.itemconfigure(shade, state="hidden" if i == self.index else "normal")
        x = self.xs[self.index]
        self.canvas.coords(self.frame, x - 16, self.Y - 16)
        tag = self.tag + "modes"
        self.canvas.delete(tag)
        for mode, name in enumerate(MODES):
            lit, y = mode == self.mode, self.Y + self.BUTTONS + mode * self.BUTTON_H
            self.rect(x + 10, y, self.W - 20, 32, "#e0b050" if lit else "#1c2450",
                      "#ffe09a" if lit else "#5a6cae", 2, tag)
            Text(self.canvas, self.tags(tag), x + self.W // 2, y + 9, name, DARK if lit else C.UI_TEXT, 2,
                 "n", shadow=not lit)

    def choose(self, index, mode):
        if (index, mode) == (self.index, self.mode):
            return
        before, self.index, self.mode = self.index, index, mode
        self.audio.sfx("menu_move")
        self.highlight()
        for i in {before, index}:
            self.draw_board(i)

    def under(self, mx, my):
        """(map, mode) under the mouse. The mode is None next to the buttons."""
        for i, x in enumerate(self.xs):
            if x - 8 <= mx < x + self.W + 8 and self.Y - 8 <= my < self.Y + self.H + 8:
                mode, off = divmod(my - self.Y - self.BUTTONS, self.BUTTON_H)
                on = mode in (SINGLE, COOP) and off < 32 and x + 10 <= mx < x + self.W - 10
                return i, mode if on else None
        return None, None

    def start(self):
        if self.mode == SINGLE:
            super().start()
            return
        self.audio.sfx("menu_select")
        tkweb.bridge.goTo("coop/?map=%d" % self.index)

    def update(self, dt):
        inp, index, mode = self.input, self.index, self.mode
        if inp.typed_any("left", "a"):
            index = (index - 1) % len(MAPS)
        elif inp.typed_any("right", "d"):
            index = (index + 1) % len(MAPS)
        if inp.typed_any("up", "w", "down", "s"):
            mode = 1 - mode
        clicked = inp.mouse_hit(1)
        if inp.mouse_moved or clicked:
            over, button = self.under(inp.mouse_x, inp.mouse_y)
            index = index if over is None else over
            mode = mode if button is None else button
            clicked = clicked and button is not None
        self.choose(index, mode)
        if clicked or inp.hit("return", "space", "kp_enter"):
            self.start()

    def render(self):
        self.canvas.itemconfigure(self.frame, image=select_frame(self.W + 32, self.H + 32,
                                                                 int(self.time * 2.5) % 2 == 0))


arcade.ArcadeSelectScene = MapMenu
