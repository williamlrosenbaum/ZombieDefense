"""Heads-up display. Small plates in the corners, so the map stays in view: health and armor
(top-left), camp (top-centre) with the bosses under it, coins (top-right), wave or XP
(bottom-left), weapons and items (bottom-right). Prompts and banners go in the middle.

The plates are drawn in content/art_hud.py, in the same look as the menu windows. Ranger
Kate's radio box (game/radio.py) fills the gap between the two at the bottom."""
import math

from .. import config as C
from ..content import art_hud as HA
from ..engine.ui import Text

BUILD_TIPS = [
    "STAND ON A YELLOW PAD AND HOLD E TO BUILD",
    "STAY IN CAMP FOR 5 SECONDS TO REFILL AMMO",
    "PRESS B IN CAMP TO BUY WEAPONS",
    "COINS VANISH AFTER A WHILE - GO GRAB THEM",
    "PRESS ENTER WHEN YOU ARE READY FOR THE NEXT WAVE",
]

GOLD = (255, 210, 70)
WHITE = (240, 240, 240)
DIM = (150, 160, 180)
RED = (240, 80, 70)
GREEN = (140, 230, 110)
ARMOR = (138, 180, 232)
BLUE = (150, 190, 255)

HP_COL, HP_LOW = "#d83040", "#ff5a5a"
ARMOR_COL = "#5a9cf0"
CAMP_COL = "#e0aa30"
MAG_COL, RELOAD_COL = "#e8c060", "#5aa8ff"
BOSS_COLS = {"queen": ("#70c040", (150, 230, 120))}         # bar, name
BOSS_COL = ("#b040c0", (230, 120, 230))


def _hex_shade(color, f):
    r, g, b = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
    return "#%02x%02x%02x" % (min(255, int(r * f)), min(255, int(g * f)), min(255, int(b * f)))


def _hex_tint(color, t):
    """Blend toward a warm white: the pale "just lost" part of a gauge."""
    r, g, b = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
    return "#%02x%02x%02x" % (int(r + (255 - r) * t), int(g + (240 - g) * t), int(b + (220 - b) * t))


class Gauge:
    """A framed bar with a dithered track, a lit fill, segment notches and (optionally)
    a pale "damage trail" that lingers for a moment and then drains down to the new value."""

    def __init__(self, canvas, tags, x, y, w, h, color, segments=10, trail=True):
        self.c = canvas
        self.x, self.y, self.w, self.h = x, y, w, h
        self.has_trail = trail
        self.color = None
        self.frac = None
        self.trail_frac = 0.0
        self.trail_hold = 0.0
        self.segments = segments
        c = canvas
        self.items = [c.create_image(x - 4, y - 4, anchor="nw", image=HA.gauge_frame(w, h), tags=tags)]
        self.track = c.create_image(x, y, anchor="nw", image=HA.gauge_track(w, h, color), tags=tags)
        self.trail = c.create_rectangle(x, y, x, y + h, fill="#f6ead2", outline="", tags=tags)
        self.fill = c.create_rectangle(x, y, x, y + h, outline="", tags=tags)
        self.hi = c.create_rectangle(x, y, x, y + 2, outline="", tags=tags)
        self.lo = c.create_rectangle(x, y + h - 2, x, y + h, outline="", tags=tags)
        self.glass = c.create_image(x, y, anchor="nw", image=HA.gauge_glass(w, h, segments), tags=tags)
        self.items += [self.track, self.trail, self.fill, self.hi, self.lo, self.glass]
        self.set(1.0, color)
        self.frac = None                            # the first real value skips the trail

    def set(self, frac, color=None):
        frac = max(0.0, min(1.0, frac))
        if color and color != self.color:
            self.color = color
            self.c.itemconfigure(self.fill, fill=color)
            self.c.itemconfigure(self.hi, fill=_hex_shade(color, 1.35))
            self.c.itemconfigure(self.lo, fill=_hex_shade(color, 0.65))
            self.c.itemconfigure(self.trail, fill=_hex_tint(color, 0.55))
        if frac == self.frac:
            return
        if self.frac is None or not self.has_trail:
            self.trail_frac = frac
        elif frac < self.frac:
            self.trail_hold = 0.45                  # hold the pale part, then let it drain
        if frac > self.trail_frac:
            self.trail_frac = frac
        self.frac = frac
        x, y, h = self.x, self.y, self.h
        fx = x + int(self.w * frac) // 2 * 2         # whole art pixels
        self.c.coords(self.fill, x, y, fx, y + h)
        self.c.coords(self.hi, x, y, fx, y + 2)
        self.c.coords(self.lo, x, y + h - 2, fx, y + h)
        self._place_trail()

    def set_segments(self, n):
        if n != self.segments:
            self.segments = n
            self.c.itemconfigure(self.glass, image=HA.gauge_glass(self.w, self.h, n))

    def _place_trail(self):
        tx = self.x + int(self.w * self.trail_frac) // 2 * 2
        self.c.coords(self.trail, self.x, self.y, tx, self.y + self.h)

    def update(self, dt):
        if self.frac is not None and self.trail_frac > self.frac:
            if self.trail_hold > 0:
                self.trail_hold -= dt
            else:
                self.trail_frac = max(self.frac, self.trail_frac - dt * 0.6)
                self._place_trail()

    def move_to(self, x, y):
        dx, dy = x - self.x, y - self.y
        if dx or dy:
            for item in self.items:
                self.c.move(item, dx, dy)
            self.x, self.y = x, y

    def delete(self):
        for item in self.items:
            self.c.delete(item)

    def visible(self, flag):
        state = "normal" if flag else "hidden"
        for item in self.items:
            self.c.itemconfigure(item, state=state)


class HUD:
    xp_plate_h = 26                 # arcade: room for the XP
    BOSSES_MAX = 4                  # health bars that fit in the strip

    def __init__(self, scene, world):
        self.scene = scene
        self.world = world
        self.canvas = c = scene.canvas
        self.assets = a = scene.app.assets
        tags = scene.tags("hud")
        W, H = C.SCREEN_W, C.SCREEN_H
        if "heart_big" not in a.images:
            a.images["heart_big"] = a.buffers["heart"].to_photo(3)
        # damage flash and the low-health heartbeat: a red glow at the screen edges
        self.hurt = c.create_image(0, 0, anchor="nw", image=HA.vignette(170), state="hidden", tags=tags)
        self.low = c.create_image(0, 0, anchor="nw", image=HA.vignette(80), state="hidden", tags=tags)

        def img(x, y, image, anchor="nw"):
            return c.create_image(x, y, anchor=anchor, image=image, tags=tags)

        # ---- top-left: health, and armor under it
        img(6, 6, HA.plate(196, 44))
        self.heart = img(22, 19, a.img("heart"), "center")
        self.hp_bar = Gauge(c, tags, 40, 15, 112, 8, HP_COL)
        self.hp_text = Text(c, tags, 196, 12, "100", WHITE, 2, "ne")
        self.shield = img(22, 37, HA.shield(False), "center")
        self.armor_bar = Gauge(c, tags, 40, 33, 112, 8, ARMOR_COL, segments=8)
        self.armor_text = Text(c, tags, 196, 30, "0", DIM, 2, "ne")
        # ---- top-centre: camp, and one strip under it that all bosses share
        cx = W // 2
        img(cx - 105, 6, HA.plate(210, 26))
        img(cx - 88, 19, a.img("tent_icon"), "center")
        self.camp_bar = Gauge(c, tags, cx - 68, 15, 120, 8, CAMP_COL)
        self.camp_text = Text(c, tags, cx + 99, 12, "500", WHITE, 2, "ne")
        self.status = Text(c, tags, cx, 40, "", WHITE, 2, "n")
        self.boss_x = cx - 160
        self.boss_plate = img(self.boss_x, 34, HA.plate(320, 26))
        c.itemconfigure(self.boss_plate, state="hidden")
        self.boss_label = Text(c, tags, self.boss_x + 10, 40, "", BOSS_COL[1], 2)
        self.boss_bars = []
        # ---- top-right: coins
        img(W - 112, 6, HA.plate(106, 26))
        self.coin_icon = img(W - 96, 19, a.img("coin_0"), "center")
        self.coin_text = Text(c, tags, W - 14, 12, "0", GOLD, 2, "ne")
        self.coins_seen = None
        self.coin_spin = 0.0
        self.coin_loss = Text(c, tags, W - 14, 40, "", RED, 2, "ne")   # -X after going down
        self.coin_loss_t = 0.0
        self.fps = Text(c, tags, W - 14, 60, "", DIM, 2, "ne")
        # ---- bottom-left: wave, or XP in arcade
        self.pips = []
        self.pip_state = []
        if world.mode == "arcade":
            img(6, H - 6 - self.xp_plate_h, HA.plate(190, self.xp_plate_h))
            self.wave_text = Text(c, tags, 16, H - self.xp_plate_h, "", WHITE, 2)
        else:
            img(6, H - 52, HA.plate(250, 46))
            self.wave_text = Text(c, tags, 16, H - 46, "", WHITE, 2)
            self.left_text = Text(c, tags, 246, H - 46, "", DIM, 2, "ne")
            n = world.mapdef.waves
            step = min(16, 230 // n)
            self.boss_waves = set(world.mapdef.bosses)
            for i in range(n):
                self.pips.append(img(16 + i * step, H - 24, HA.pip("next", i + 1 in self.boss_waves)))
                self.pip_state.append(None)
        # ---- bottom-right: weapon slots, items, ammo
        x, y = W - 264, H - 82
        img(x, y, HA.plate(258, 76))
        self.sockets, self.slot_icons, self.slot_keys = [], [], []
        for i, key in enumerate(("1", "2", "3", "F")):
            sx = x + 6 + i * 62
            self.sockets.append(img(sx, y + 6, HA.socket(60, 30)))
            self.slot_icons.append(img(sx + 30, y + 22, None, "center"))
            self.slot_keys.append(Text(c, tags, sx + 4, y + 7, key, DIM, 2))
        c.itemconfigure(self.slot_icons[3], image=a.img("wicon_dim_knife"))
        self.slot_lit = [None] * 4
        self.items = []                             # (icon, count, picture) for medkits, grenades
        for i, (key, name) in enumerate((("H", "medkit"), ("G", "grenade"))):
            ix = x + 10 + i * 62
            Text(c, tags, ix, y + 42, key, DIM, 2)
            self.items.append((img(ix + 25, y + 49, None, "center"),
                               Text(c, tags, ix + 40, y + 42, "", WHITE, 2), name))
        self.ammo_text = Text(c, tags, x + 250, y + 42, "", WHITE, 2, "ne")
        self.mag_bar = Gauge(c, tags, x + 10, y + 62, 238, 6, MAG_COL, segments=15, trail=False)
        # ---- centre: prompts, progress and banners
        self.prompt = Text(c, tags, W // 2, H - 150, "", GOLD, 2, "n")
        self.tip = Text(c, tags, W // 2, H - 176, "", DIM, 2, "n")
        self.progress = Gauge(c, tags, 0, 0, 60, 8, "#70e060", segments=0, trail=False)
        self.progress.visible(False)
        self.progress_label = Text(c, tags, 0, 0, "", WHITE, 2, "s")
        self.band = img(W // 2, H // 2 - 62, HA.banner_band(800, 128), "center")
        c.itemconfigure(self.band, state="hidden")
        self.banner = Text(c, tags, W // 2, H // 2 - 90, "", WHITE, 6, "center",
                           gradient=True, outline=(0, 0, 0))
        self.banner_sub = Text(c, tags, W // 2, H // 2 - 30, "", WHITE, 3, "center")
        self.banner_t = 0.0
        self.dead_text = Text(c, tags, W // 2, H // 2 + 30, "", RED, 3, "center")
        self.ammo_warn = Text(c, tags, W // 2, H // 2 + 80, "", RED, 3, "center")
        self.was_low = False

    def show_banner(self, text, sub="", color=WHITE, time=2.6):
        self.banner.set(text, color)
        self.banner_sub.set(sub, DIM if color == WHITE else color)
        self.banner_t = time
        self.canvas.itemconfigure(self.band, state="normal" if text else "hidden")

    def show_coin_loss(self, amount):
        self.coin_loss.set("-%d" % amount, RED)
        self.coin_loss_t = 3.0

    def update(self, dt):
        if self.coin_loss_t > 0:
            self.coin_loss_t -= dt
            if self.coin_loss_t <= 0:
                self.coin_loss.set("")
        if self.banner_t > 0:
            self.banner_t -= dt
            if self.banner_t <= 0:
                self.banner.set("")
                self.banner_sub.set("")
                self.canvas.itemconfigure(self.band, state="hidden")
        if self.coin_spin > 0:
            self.coin_spin -= dt
        for g in (self.hp_bar, self.armor_bar, self.camp_bar, *self.boss_bars):
            g.update(dt)

    def render(self):
        w = self.world
        p = w.player
        a = self.assets
        c = self.canvas
        t = self.scene.time
        # health, with a heartbeat when it is low
        low = p.alive_player and p.hp <= 30
        self.hp_bar.set(p.hp / p.max_hp, HP_LOW if low else HP_COL)
        self.hp_text.set("%d" % p.hp, RED if low else WHITE)
        worn = p.armor > 0
        self.armor_bar.set(p.armor / p.max_armor)
        self.armor_text.set("%d" % math.ceil(p.armor), ARMOR if worn else DIM)
        c.itemconfigure(self.shield, image=HA.shield(worn))
        beat = low and (t % 0.8) < 0.12
        c.itemconfigure(self.heart, image=a.img("heart_big" if beat else "heart"))
        c.itemconfigure(self.low, state="normal" if low and (t % 0.8) < 0.3 else "hidden")
        c.itemconfigure(self.hurt, state="normal" if p.hurt_flash > 0 else "hidden")
        for (icon, count, name), have in zip(self.items, (p.medkits, p.grenades)):
            c.itemconfigure(icon, image=a.img(name if have else name + "_dim"))
            count.set("%d" % have, WHITE if have else DIM)
        if not p.alive_player:
            self.dead_text.set(self.down_text(p))
        else:
            self.dead_text.set("")
        # camp
        frac = w.camp.hp / w.camp.max_hp
        col = CAMP_COL if frac > 0.3 else ("#ff4040" if int(w.camp.t * 4) % 2 else "#a02020")
        self.camp_bar.set(frac, col)
        self.camp_text.set("%d" % w.camp.hp, WHITE if frac > 0.3 else RED)
        # wave status line
        wm = w.waves
        if wm.state == "build":
            what = "ZOMBIES ARRIVE" if w.mode == "arcade" else "NEXT WAVE"
            self.status.set("%s IN %d   -   ENTER TO START NOW" % (what, int(wm.timer) + 1), GREEN)
            tip = BUILD_TIPS[(int(w.stats["time"] / 6) + wm.wave - 1) % len(BUILD_TIPS)]
            self.tip.set("TIP: " + tip if wm.wave <= 5 else "")
        elif wm.state == "active":
            self.status.set("")
            self.tip.set("")
        self.render_bosses([z for z in w.zombies if z.is_boss and z.alive])
        self.render_ammo_warning(p)
        # coins: the coin spins when you pick some up
        if self.coins_seen is not None and w.coins > self.coins_seen:
            self.coin_spin = 0.5
        self.coins_seen = w.coins
        frame = int(t * 16) % 4 if self.coin_spin > 0 else 0
        c.itemconfigure(self.coin_icon, image=a.img("coin_%d" % frame))
        self.coin_text.set("%d" % w.coins, WHITE if self.coin_spin > 0.35 else GOLD)
        self.fps.set("FPS %d" % self.scene.app.fps if self.scene.app.settings["show_fps"] else "")
        # wave (campaign) or XP (arcade)
        if w.mode == "arcade":                       # XP only: no timer, no levels on screen
            self.wave_text.set("XP %d" % w.stats["xp"], BLUE)
        else:
            self.wave_text.set("WAVE %d/%d" % (wm.wave, w.mapdef.waves))
            if wm.state == "active":
                self.left_text.set("%d LEFT" % wm.remaining, DIM)
            elif wm.state == "build":
                self.left_text.set("BUILD", GREEN)
            else:
                self.left_text.set("ALL CLEAR", GOLD)
            self.render_pips(wm, t)
        self.render_weapons(p, a, c)
        # prompt + progress above the player
        if w.prompt:
            self.prompt.set(w.prompt[0], w.prompt[1])
        else:
            self.prompt.set("")
        if w.progress and p.alive_player:
            frac, label = w.progress
            x, y = p.x + w.ox - 30, p.y + w.oy - 34
            self.progress.move_to(int(x) // 2 * 2, int(y) // 2 * 2)
            self.progress.visible(True)
            self.progress.set(frac)
            self.progress_label.move_to(int(p.x + w.ox), int(y - 6))
            self.progress_label.set(label)
        else:
            self.progress.visible(False)
            self.progress_label.set("")

    def render_bosses(self, bosses):
        """Every boss on the map shares one strip, so two or three take no more room than one."""
        c, n = self.canvas, min(len(bosses), self.BOSSES_MAX)
        if n != len(self.boss_bars):
            for bar in self.boss_bars:
                bar.delete()
            c.itemconfigure(self.boss_plate, state="normal" if n else "hidden")
            label_w = 146 if n == 1 else 116        # the name, or how many there are
            each = (320 - label_w - 4) // max(1, n)
            self.boss_bars = [Gauge(c, self.scene.tags("hud"), self.boss_x + label_w + i * each, 43,
                                    (each - 12) // 2 * 2, 8, BOSS_COL[0], segments=12 // n)
                              for i in range(n)]
        for boss, bar in zip(bosses, self.boss_bars):
            bar.set(boss.hp / boss.max_hp, BOSS_COLS.get(boss.kind, BOSS_COL)[0])
        if n == 1:
            self.boss_label.set(bosses[0].title, BOSS_COLS.get(bosses[0].kind, BOSS_COL)[1])
        else:
            self.boss_label.set("%d BOSSES" % len(bosses) if n else "", WHITE)

    def down_text(self, p):
        return "YOU ARE DOWN - BACK IN %d" % (int(p.respawn_left) + 1)

    def render_pips(self, wm, t):
        """One marker per wave: cleared waves green, the current one gold (blinking while
        it is being fought), boss waves as diamonds."""
        for i, item in enumerate(self.pips):
            n = i + 1
            if n < wm.wave or (n == wm.wave and wm.state not in ("build", "active")):
                state = "done"
            elif n == wm.wave:
                state = "now" if wm.state == "build" or (t % 0.8) < 0.55 else "next"
            else:
                state = "next"
            if state != self.pip_state[i]:
                self.pip_state[i] = state
                self.canvas.itemconfigure(item, image=HA.pip(state, n in self.boss_waves))

    def render_weapons(self, p, a, c):
        icons = [("pistol", 1), (p.main.key if p.main else None, 2),
                 (p.main2.key if p.main2 else None, 3)]
        for i, (key, slot) in enumerate(icons):
            on = p.slot == slot
            if key:
                c.itemconfigure(self.slot_icons[i], image=a.img(("wicon_" if on else "wicon_dim_") + key))
            else:
                c.itemconfigure(self.slot_icons[i], image="")
            have = key is not None or (slot == 3 and p.holster)
            lit = on and key is not None
            if lit != self.slot_lit[i]:
                self.slot_lit[i] = lit
                c.itemconfigure(self.sockets[i], image=HA.socket(60, 30, lit))
            self.slot_keys[i].set(str(slot) if have else "", GOLD if on else DIM)
        wpn = p.weapon
        reserve = "∞" if wpn.infinite else "%d" % wpn.reserve
        self.ammo_text.set("%d / %s" % (wpn.mag, reserve), RED if wpn.mag == 0 else WHITE)
        if wpn.reloading:
            self.mag_bar.set_segments(0)
            self.mag_bar.set(wpn.reload_progress, RELOAD_COL)
        else:
            self.mag_bar.set_segments(wpn.mag_size if wpn.mag_size <= 20 else 10)
            self.mag_bar.set(wpn.mag / max(1, wpn.mag_size),
                             MAG_COL if wpn.mag > max(1, wpn.mag_size // 4) else HP_LOW)

    def render_ammo_warning(self, p):
        """Blinking reminder in the middle of the screen when the gun runs low."""
        wpn = p.weapon
        text = ""
        if p.alive_player and not wpn.reloading:
            if wpn.mag == 0 and not wpn.has_any_ammo():
                text = "OUT OF AMMO"
            elif wpn.mag <= max(1, wpn.mag_size // 4):
                text = "LOW AMMO - PRESS R"
        low = bool(text)
        if low and not self.was_low:
            self.scene.audio.sfx("low_ammo")
        self.was_low = low
        blink = (self.scene.time % 1.2) < 0.9          # slow pulse: 0.9 s on, 0.3 s off
        self.ammo_warn.set(text if blink else "", RED if "OUT" in text else GOLD)
