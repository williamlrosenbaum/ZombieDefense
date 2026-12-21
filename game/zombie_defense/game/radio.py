"""Ranger Kate on the radio: a small box at the bottom of the screen with her
portrait, where her lines are typed out. It never pauses the game or takes
any keys; lines queue up and play one after another.

A short beep when she comes on and goes off; while she talks her mouth moves
and the signal meter in the corner jumps."""
import random

from .. import config as C
from ..content import story as ST
from ..content.art_scenes import kate_portrait
from ..engine.ui import Text, Panel, wrap

X, Y, W, H = 266, C.SCREEN_H - 118, 436, 112   # between the wave box and the ammo box
TEXT_X = 102                                   # text starts right of the portrait
TEXT_W = W - TEXT_X - 24                       # and keeps clear of the frame on the right
TYPE_SPEED = 40
HOLD = 2.8                                     # seconds a finished line stays up
ROWS = 3                                       # rows of text that fit the box
BARS_X = X + W - 56                           # the signal meter, top right of the box


class Radio:
    def __init__(self, scene):
        self.scene = scene
        c = self.canvas = scene.canvas
        tags = scene.tags("hud")
        parts = scene.app.assets.parts
        if "kate" not in parts:
            parts["kate"] = [kate_portrait(False).to_photo(), kate_portrait(True).to_photo()]
        self.faces = parts["kate"]
        self.panel = Panel(c, tags, X, Y, W, H, alpha=225)
        self.face = c.create_image(X + 18, Y + 20, anchor="nw", image=self.faces[0], tags=tags)
        self.name = Text(c, tags, X + TEXT_X, Y + 16, ST.RADIO_NAME, (255, 210, 70), 2)
        self.text = Text(c, tags, X + TEXT_X, Y + 38, "", (220, 236, 220), 2)
        self.bars = [c.create_rectangle(BARS_X + i * 8, Y + 32 - 4 - 4 * i, BARS_X + i * 8 + 5, Y + 32,
                                        fill="#20402a", outline="#0a140c", tags=tags) for i in range(4)]
        self.items = self.panel.items + [self.face, self.name.item, self.text.item] + self.bars
        self.queue = []
        self.line = None
        self.shown = 0.0
        self.hold = 0.0
        self.delay = 0.0
        self._lit = -1                 # bars lit on the signal meter
        self.cooldowns = {}
        self._visible = True
        self.show(False)

    def show(self, flag):
        if flag != self._visible:
            self._visible = flag
            for item in self.items:
                self.canvas.itemconfigure(item, state="normal" if flag else "hidden")

    # ------------------------------------------------------------ talking
    def say(self, lines, delay=0.0):
        if not self.queue and self.line is None:
            self.delay = max(self.delay, delay)
        self.queue.extend(lines)

    def say_once_in(self, key, seconds, lines, chance=1.0):
        """Say one of `lines` unless the same kind of line was said in the last `seconds`."""
        if not lines or self.cooldowns.get(key, 0) > 0 or random.random() > chance:
            return
        self.cooldowns[key] = seconds
        self.say([random.choice(lines)])

    @property
    def busy(self):
        return self.line is not None or bool(self.queue)

    def update(self, dt):
        for k in list(self.cooldowns):
            self.cooldowns[k] -= dt
        if self.line is None:
            if not self.queue:
                return
            if self.delay > 0:
                self.delay -= dt
                return
            rows = wrap(self.queue.pop(0), 2, TEXT_W).split("\n")
            if len(rows) > ROWS:                # too long for the box: the rest comes next
                self.queue.insert(0, " ".join(rows[ROWS:]))
            self.line = "\n".join(rows[:ROWS])
            self.shown = 0.0
            self.hold = HOLD + len(self.line) / 30.0
            if not self._visible:
                self.show(True)
                self.scene.audio.sfx("radio_on")
            self.text.set("")
            return
        if self.shown < len(self.line):
            self.shown = min(len(self.line), self.shown + TYPE_SPEED * dt)
            self.text.set(self.line[:int(self.shown)])
            return
        self.hold -= dt
        if self.hold <= 0:
            self.line = None
            if not self.queue:
                self.show(False)
                self.scene.audio.sfx("radio_off")

    def render(self, t):
        if not self._visible:
            return
        c = self.canvas
        typing = self.line is not None and self.shown < len(self.line)
        c.itemconfigure(self.face, image=self.faces[1 if typing and int(t * 9) % 2 else 0])
        # signal meter: lively while she talks, steady while she waits
        if typing:
            lit = (3, 2, 4, 3, 4, 2, 3)[int(t * 8) % 7]
        else:
            lit = 3
        if lit != self._lit:
            self._lit = lit
            for i, bar in enumerate(self.bars):
                c.itemconfigure(bar, fill="#60e070" if i < lit else "#20402a")
