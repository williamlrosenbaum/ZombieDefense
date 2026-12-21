"""Story cinematics (the intro and the ending): painted panels that drift slowly
across the screen, with captions typed out underneath.

ENTER / SPACE / click: finish the line, or go to the next one.  ESC: skip it all.
"""
from .. import config as C
from ..content import art_scenes as A
from ..engine.scene import Scene
from ..engine.ui import Text, dim_image, wrap

TOP = 40                    # the picture sits under a thin black bar
PAN = 64                    # screen pixels each picture drifts while it is shown
TYPE_SPEED = 36             # characters per second
FADE = 0.6
ROWS = 3                    # caption rows that fit under the picture


def play_map(app, index):
    """Start a fresh campaign run on a map. The first time a save reaches the Forest or the
    Wasteland, the short story scene of the trip there plays first."""
    from ..content.story import INTERLUDES
    from .gameplay import GameplayScene
    slot = app.slot
    seen = slot is not None and (slot.cleared[index] or slot.best_wave[index] > 0)

    def go():
        app.reset(GameplayScene(app, index))
    if index in INTERLUDES and not seen:
        app.reset(StoryScene(app, INTERLUDES[index], "story", go))
    else:
        go()


class StoryScene(Scene):
    def __init__(self, app, panels, music, on_done):
        super().__init__(app)
        self.panels = panels
        self.music = music
        self.on_done = on_done

    def enter(self):
        c, tags = self.canvas, self.tags()
        self.pan_tag = self.tag + "_pan"
        c.create_rectangle(0, 0, C.SCREEN_W, C.SCREEN_H, fill="#000000", outline="", tags=tags)
        self.picture = c.create_image(0, TOP, anchor="nw", tags=tags + (self.pan_tag,))
        self.fire = c.create_image(0, 0, anchor="s", state="hidden", tags=tags + (self.pan_tag,))
        self.rotor = c.create_line(0, 0, 0, 0, fill="#2a1c20", width=2, state="hidden",
                                   tags=tags + (self.pan_tag,))
        self.card = Text(c, tags, C.SCREEN_W // 2, 250, "", (255, 220, 120), 8, "n",
                         gradient=True, outline=(0, 0, 0))
        self.caption = Text(c, tags, C.SCREEN_W // 2, TOP + 576 + 26, "", (232, 232, 240), 3, "n")
        Text(c, tags, C.SCREEN_W - 16, C.SCREEN_H - 24, "ENTER: NEXT    ESC: SKIP", (90, 96, 116), 2,
             "ne")
        self.fade = c.create_image(0, 0, anchor="nw", image=dim_image(255), tags=tags)
        parts = self.app.assets.parts
        if "story_flames" not in parts:
            parts["story_flames"] = [b.to_photo() for b in A.flame_frames(4, 16, seed=120)]
        self.flames = parts["story_flames"]
        self.index = -1
        self.done = False
        self.next_panel()

    # ------------------------------------------------------------ panels
    def next_panel(self):
        self.index += 1
        if self.index >= len(self.panels):
            self.finish()
            return
        p = self.panels[self.index]
        c = self.canvas
        self.dir = p.get("pan", 1)
        start = 0 if self.dir > 0 else -PAN
        if p["art"]:
            c.itemconfigure(self.picture, image=self.app.assets.scene_image(p["art"]), state="normal")
            self.card.set("")
        else:
            c.itemconfigure(self.picture, state="hidden")
            self.card.set(p.get("title", ""))
        c.coords(self.picture, start, TOP)
        if p.get("fire"):                       # True = the meadow camp fire, or an (x, y) at 1x
            fx, fy = A.CAMP_FIRE if p["fire"] is True else p["fire"]
            c.coords(self.fire, start + fx * C.SCALE, TOP + (fy + 3) * C.SCALE)
            c.itemconfigure(self.fire, state="normal")
        else:
            c.itemconfigure(self.fire, state="hidden")
        if p.get("rotor"):
            hx, hy, span = A.HELI if p["rotor"] == "end2" else A.HELI3
            x0 = start + (hx - span / 2) * C.SCALE
            c.coords(self.rotor, x0, TOP + hy * C.SCALE, x0 + span * C.SCALE, TOP + hy * C.SCALE)
            c.itemconfigure(self.rotor, state="normal")
        else:
            c.itemconfigure(self.rotor, state="hidden")
        self.pan_x = start
        self.pan_origin = start
        # captions too long for three rows go on as extra pages; a music cue stays on
        # the first part of its caption
        self.pages, self.cue_at = [], {}
        for i, t in enumerate(p["pages"]):
            rows = wrap(t, 3, C.SCREEN_W - 120).split("\n")
            if i in p.get("cues", {}):
                self.cue_at[len(self.pages)] = p["cues"][i]
            for k in range(0, len(rows), ROWS):
                self.pages.append("\n".join(rows[k:k + ROWS]))
        self.page = -1
        self.panel_t = 0.0
        # how long the panel will stay up, so the drift ends about when it does
        self.panel_len = FADE * 2 + sum(len(t) / TYPE_SPEED + self.hold_time(t) for t in self.pages)
        self.state = "fade_in"
        self.t = 0.0
        self.caption.set("")

    @staticmethod
    def hold_time(text):
        return max(2.4, len(text) / 16.0)

    def next_page(self):
        self.page += 1
        if self.page >= len(self.pages):
            self.state, self.t = "fade_out", 0.0
            return
        self.state, self.t = "typing", 0.0
        self.shown = 0.0
        self.caption.set("")
        self.cue(self.cue_at.get(self.page))

    def cue(self, what):
        """Music that follows the story (see INTRO in content/story.py)."""
        if what == "hush":                      # the music dies away
            self.audio.stop_music(fade=2.5)
        elif what == "scare":                   # a sudden hit, then the dread music at once
            self.audio.sfx("sting_scare")
            self.audio.play_music("story_dread", fade=0)

    def finish(self):
        if not self.done:
            self.done = True
            self.on_done()

    # ------------------------------------------------------------ loop
    def update(self, dt):
        if self.done:
            return
        inp = self.input
        if inp.hit("escape"):
            self.finish()
            return
        advance = inp.hit("return", "space", "kp_enter") or inp.mouse_hit(1)
        self.t += dt
        self.panel_t += dt
        if self.state == "fade_in":
            if self.t >= FADE or advance:
                self.next_page()
        elif self.state == "typing":
            text = self.pages[self.page]
            before = int(self.shown)
            self.shown = min(len(text), self.shown + TYPE_SPEED * dt)
            if advance:
                self.shown = len(text)
            now = int(self.shown)
            if now > before and now % 3 == 0 and text[now - 1] not in " \n":
                self.audio.sfx("type")
            self.caption.set(text[:now])
            if now >= len(text):
                self.state, self.t = "reading", 0.0
        elif self.state == "reading":
            if advance or self.t >= self.hold_time(self.pages[self.page]):
                self.next_page()
        elif self.state == "fade_out":
            if self.t >= FADE:
                self.next_panel()

    def render(self):
        if self.done or self.index >= len(self.panels):
            return
        c = self.canvas
        # slow drift
        k = min(1.0, self.panel_t / max(1.0, self.panel_len))
        target = int(self.pan_origin - self.dir * PAN * k) // C.SCALE * C.SCALE
        if target != self.pan_x:
            c.move(self.pan_tag, target - self.pan_x, 0)
            self.pan_x = target
        c.itemconfigure(self.fire, image=self.flames[int(self.time * 10) % len(self.flames)])
        c.itemconfigure(self.rotor, state="normal" if self.panels[self.index].get("rotor")
                        and int(self.time * 24) % 2 else "hidden")
        # fades to and from black
        if self.state == "fade_in":
            alpha = 1 - self.t / FADE
        elif self.state == "fade_out":
            alpha = self.t / FADE
        else:
            alpha = 0
        alpha = max(0, min(255, int(alpha * 8) * 32))
        if alpha:
            c.itemconfigure(self.fade, image=dim_image(min(255, alpha)), state="normal")
        else:
            c.itemconfigure(self.fade, state="hidden")
