"""Two survivors in one Arcade game. The game's own code is written for one player, and it stays
that way: World.player is simply whoever is acting right now. Each survivor moves, shoots and builds
in turn, and each zombie or bullet goes for the survivor closest to it (see CoopWorld.focus).

The co-op rules: one pot of coins, one level that picks its upgrades by itself, and four lives
between the two. Everything else is the web version's own Arcade."""
import math
import random
import time
from contextlib import contextmanager

import web_main                                                 # noqa: F401  (switches the web rules on)
import web_hardened
import web_levels
import web_lives
import web_maps
import web_waves
from zombie_defense import config as C
from zombie_defense.engine.audio import AudioEngine, _SilentBackend
from zombie_defense.engine.font import FONT
from zombie_defense.engine.input import Input
from zombie_defense.engine.scene import Scene
from zombie_defense.engine.ui import Panel, Text
from zombie_defense.game import world as world_module
from zombie_defense.game.entity import SpriteItem
from zombie_defense.game.hud import RED, WHITE
from zombie_defense.scenes import gameplay
from zombie_defense.scenes.shop import ShopOverlay

from netcanvas import NetCanvas

LIVES = 4                       # shared
LEVEL_TIME = 5.0                # seconds that a new upgrade stays on screen
# more zombies than for one player, while both are there
SPAWN_GAP = 0.65                # time between them
COLORS = [("#5a9cf0", (120, 180, 255)), ("#ff9a30", (255, 180, 90))]    # each survivor's ring, name
SIDE = 26                       # how far left and right of the camp fire they start

web_lives.LIVES = LIVES         # the row of hearts


class CoopDirector(web_waves.WaveDirector):
    SIZE_FIRST, SIZE_STEP, SIZE_MAX = 76, 14, 150
    GAP = (1.35, 0.035)
    NEXT_MAX = 22
    HEAVY_MAX = (6, 11)
    CROWD_START = 32
    BOSSES_MAX = 4
    BOSS_HEALTH = (1.4, 0.25)
    # a harder late game than for one player
    HEALTH = 1.12
    BOSSES_LATE = 8
    HARD = (0.12, 0.6)

    def gap_mult(self):
        both = sum(not p.gone for p in self.world.players) > 1
        return super().gap_mult() * (SPAWN_GAP if both else 1.0)


# ---------------------------------------------------------------- the upgrades
SHARED = {"doctor", "mend", "overdrive", "shock"}       # these work on the camp and the defenses


class CoopUpgrades(web_levels.Upgrades):
    """Both survivors have the same upgrades. The ones that work on something they share must not
    count twice, so those run once for the pair, and the rest once for each survivor."""

    part = None                                         # "own", "shared", or None for all

    def has(self, key):
        return key in self.keys and (self.part is None or (key in SHARED) == (self.part == "shared"))

    def update(self, dt, part="own"):
        self.part, before = part, (self.calm, self.wind_left)
        super().update(dt)
        self.part = None
        if part == "shared":
            self.calm, self.wind_left = before


class CoopPlayer(world_module.Player):
    index = 0
    name = ""
    gone = False                                        # left the game

    def __init__(self, world, x, y):
        super().__init__(world, x, y)
        self.upgrades = CoopUpgrades(self)
        self.own = {"prompt": None, "progress": None, "build_target": None, "build_progress": 0.0,
                    "build_lock": False, "build_tick": 0.0}     # World's notes on who builds what

    def dress(self, index, name, side):
        """A ring in the survivor's own colour, and their name."""
        self.index, self.name, self.side = index, name, side
        ring, text = COLORS[index]
        self.step_aside()
        self.ring = self.world.new_item("oval", "decal", fill="", outline=ring, width=2)
        self.label = SpriteItem(self.world, "overlay")
        self.label.set(FONT.render(name, text, 2), 0, 0)

    @property
    def items(self):
        """What moves along with them on screen."""
        return [self.sprite.item, self.vest.item, self.ring, self.label.item, self.laser, self.laser_dot]

    @property
    def lives(self):
        return self.world.lives

    @lives.setter
    def lives(self, n):
        self.world.lives = n

    @property
    def alive_player(self):
        return self.respawn_left <= 0 and not self.gone

    def die(self):
        before = self.lives
        super().die()
        if self.lives < before:
            self.world.events.append(("down", self))

    def respawn(self):
        super().respawn()
        self.step_aside()

    def step_aside(self):
        """To their own side of the camp fire, but not into a tent."""
        self.x, self.y = self.world.map.resolve_circle(self.x + self.side, self.y, self.radius)

    def leave(self):
        self.gone = True
        self.hide()

    def come_back(self):
        self.gone = False
        if self.lives > 0:
            self.respawn()

    def render(self):
        super().render()
        c = self.world.canvas
        if not self.alive_player:
            c.coords(self.ring, -30, -30, -20, -20)
            self.label.hide()
            return
        c.coords(self.ring, self.x - 15, self.y - 9, self.x + 15, self.y + 17)
        self.label.set(self.label.img, self.x, self.y - 27)


world_module.Player = CoopPlayer
world_module.ArcadeDirector = CoopDirector


# ---------------------------------------------------------------- the world
class CoopWorld(world_module.World):
    shooting = None                                     # the survivor who is moving and shooting now

    def __init__(self, scene, mapdef, names):
        self.lives = LIVES
        super().__init__(scene, mapdef, None, "arcade")
        first = self.player
        self.players = [first, CoopPlayer(self, first.x, first.y)]
        self.lives = LIVES
        for i, (p, name) in enumerate(zip(self.players, names)):
            p.dress(i, name, SIDE * (2 * i - 1))
        self.shake_enabled = False                      # the browser shakes the picture itself

    @contextmanager
    def focus(self, p):
        """While this lasts, `p` is the player as far as the game's own code can tell."""
        was = self.player, self.input
        self.player, self.input = p, self.scene.inputs[p.index]
        try:
            yield p
        finally:
            self.player, self.input = was

    def closest(self, e):
        """The survivor `e` goes for."""
        a, b = self.players
        if a.alive_player != b.alive_player:
            return a if a.alive_player else b
        return a if (a.x - e.x) ** 2 + (a.y - e.y) ** 2 <= (b.x - e.x) ** 2 + (b.y - e.y) ** 2 else b

    def add_shake(self, amount):
        """A survivor's own gun shakes only their own screen, and anything else shakes both. Shakes
        don't add up: two guns at once would shake faster than it can wear off."""
        shake = self.scene.shake
        for p in [self.shooting] if self.shooting else self.players:
            shake[p.index] = max(shake[p.index], amount)

    def explode(self, x, y, radius, damage, hurt_player=False, source=None, visual=True):
        super().explode(x, y, radius, damage, False, source, visual)
        if not hurt_player:
            return
        for p in self.players:
            d = math.hypot(p.x - x, p.y - y)
            if p.alive_player and d < radius + p.radius:
                with self.focus(p):
                    p.hurt(damage * 0.6 * (1.0 - 0.5 * min(1.0, d / radius)))

    def interact(self, p, dt):
        """update_interaction() for one survivor, with their own prompt and building progress."""
        for key, value in p.own.items():
            setattr(self, key, value)
        before = [(s.level, s.damaged) for s in self.spots]
        self.update_interaction(dt)
        for key in p.own:
            p.own[key] = getattr(self, key)
        mate = self.players[1 - p.index]
        target = mate.own["build_target"]
        if target and (target.level, target.damaged) != before[self.spots.index(target)]:
            mate.own.update(build_target=None, build_lock=True)     # it's done: don't pay for more
        return [s for s in self.spots if s.highlight]

    def update(self, dt):
        if self.tunnel and self.tunnel.cutscene:
            self.add_shake(4)
            super().update(dt)
            for p in self.players:
                p.own["prompt"] = p.own["progress"] = None
            return
        self.stats["time"] += dt
        if self.tunnel:
            self.tunnel.update(dt)
        lit = []
        for p in self.players:
            if not p.gone:
                with self.focus(p):
                    self.shooting = p
                    p.update(dt)
                    self.shooting = None
                    lit += self.interact(p, dt)
        for s in lit:
            s.highlight = True
        self.player.upgrades.update(dt, "shared")
        self.waves.update(dt)
        for group in (self.zombies, self.spots, self.projectiles, self.enemy_projectiles, self.orbs,
                      self.pickups):
            for e in group:
                if group is self.spots or e.alive:
                    with self.focus(self.closest(e)):
                        e.update(dt)
        self.camp.update(dt)
        self.camp.resupply_state = ""                   # arcade guns never need more ammo
        self.ambience.update(dt)
        self.effects.update(dt)
        for name in ("zombies", "projectiles", "enemy_projectiles", "orbs", "pickups"):
            setattr(self, name, [e for e in getattr(self, name) if e.alive])

    def render(self):
        super().render()                                # draws self.player, the first survivor
        with self.focus(self.players[1]) as p:
            p.render()

    # ------------------------------------------------------------ levels
    def level_up(self):
        """The pair goes one step down a tree. Which tree, and which way, is up to chance."""
        ups = self.player.upgrades
        trees = [t for t in web_levels.TREES if ups.next_steps(t)]
        if trees:
            card = random.choice(ups.next_steps(random.choice(trees)))
        else:                                           # every tree climbed: something to use now
            card = random.choice([s for s in web_levels.SUPPLIES if s.useful(self.player)])
        for p in self.players:
            with self.focus(p):
                if isinstance(card, web_levels.Supply) and card.key in ("coins", "camp", "fix") and p.index:
                    p.upgrades.picks += 1               # one lot is for both
                else:
                    p.upgrades.take(card)
        return card


# ---------------------------------------------------------------- stand-ins for the App
class _Window:
    def bind(self, *_a):
        pass


class _Key:
    def __init__(self, keysym="", x=0, y=0, num=0, delta=0):
        self.keysym, self.x, self.y, self.num, self.delta = keysym, x, y, num, delta


class RemoteInput(Input):
    """The keys and mouse of somebody's browser."""

    def __init__(self):
        super().__init__(_Window(), _Window())

    def receive(self, events):
        """"+w" key down, "-w" key up, "!1" button down, "?1" button up, "~" let go of everything."""
        for e in events:
            what, name = e[:1], e[1:]
            if what == "+":
                self._key_down(_Key(name))
            elif what == "-":
                self._key_up(_Key(name))
            elif what in "!?" and name in ("1", "2", "3"):
                button = _Key(num=int(name), x=self.mouse_x, y=self.mouse_y)
                (self._button_down if what == "!" else self._button_up)(button)
            elif what == "~":
                self._focus_lost(None)

    def point(self, x, y):
        if (x, y) != (self.mouse_x, self.mouse_y):
            self._motion(_Key(x=x, y=y))


class Speaker(_SilentBackend):
    """Notes down what should be heard, for the browsers to play."""
    name, available = "net", True

    def __init__(self):
        self.said = []

    def music_play(self, name, loop, volume):
        self.said.append(["play", name, loop])

    def music_stop(self, name):
        self.said.append(["stop", name])

    def music_volume(self, name, level):
        self.said.append(["volume", name, round(level, 2)])


class NetAudio(AudioEngine):
    def __init__(self):
        self.speaker = Speaker()
        super().__init__(self.speaker)
        self.last = {}
        for name in web_main.WebAudio.index["music"]:
            self.add_music(name, name)

    def sfx(self, name):
        info = web_main.WebAudio.index["sounds"].get(name)
        now = time.perf_counter()
        if info and now - self.last.get(name, -1.0) >= info[3]:
            self.last[name] = now
            self.speaker.said.append(["sfx", name, round(self._bus_volume(info[2]), 2)])

    def heard(self):
        said, self.speaker.said = self.speaker.said, []
        return said

    def playing(self):
        """For somebody who just got here."""
        m = self.music
        return [["volume", m.current, round(m.volume, 2)], ["play", m.current, m.loop]] if m.current else []


class Desk:
    """The part of App that scenes use."""
    fps = 0

    def __init__(self, canvas, inp, audio, assets):
        self.canvas, self.input, self.audio, self.assets = canvas, inp, audio, assets
        self.settings = {"shake": False, "show_fps": False}


class CoopHUD(gameplay.HUD):
    def __init__(self, scene, world):
        super().__init__(scene, world)
        for i, item in enumerate(self.life_icons):      # room for a fourth heart
            self.canvas.coords(item, 74 + i * 17, 57)
        self.levels = []                                # (level, card) to show, one after the other
        self.level_t = 0.0                              # seconds left for the first of them
        self.level_parts = []                           # kept, or they would vanish from the screen

    def show_level(self, level, card):
        """What the pair just got. It has a place of its own at the top, so that no banner (a boss,
        somebody down) can take it away before it was read."""
        self.levels.append((level, card))
        if len(self.levels) == 1:
            self.next_level()

    def next_level(self):
        self.level_t = LEVEL_TIME
        self.draw_level()

    def draw_level(self):
        """New items every time, because the newest are on top: the shop must not hide it."""
        c, tag = self.canvas, self.scene.tag + "_level"
        c.delete(tag)
        self.level_parts = []
        if not self.levels:
            return
        level, card = self.levels[0]
        tree = None if isinstance(card, web_levels.Supply) else web_levels.tree_of(card)
        w = max(320, FONT.measure(card.does, 2)[0] + 124)
        x, y, tags = (C.SCREEN_W - w) // 2, 64, (self.scene.tag, tag)
        icon = card.icon().to_photo(3)
        self.level_parts = [Panel(c, tags, x, y, w, 96), icon]
        c.create_image(x + 50, y + 48, anchor="center", image=icon, tags=tags)
        mid = x + 90 + (w - 110) // 2
        for dy, text, color, scale in (
                (12, "LEVEL %d" % level, C.UI_GOLD, 2),
                (34, card.name, web_levels.COLORS[tree.key] if tree else WHITE, 3),
                (66, card.does, WHITE, 2)):
            self.level_parts.append(Text(c, tags, mid, y + dy, text, color, scale, "n"))

    def update(self, dt):
        super().update(dt)
        if self.levels:
            self.level_t -= dt
            if self.level_t <= 0:
                self.levels.pop(0)
                self.next_level()


class Screen(Scene):
    """What only one of the two sees: their HUD, and the shop."""

    def __init__(self, game, player):
        self.net = NetCanvas((player.index + 1) * 10_000_000)
        super().__init__(Desk(self.net, game.inputs[player.index], NetAudio(), game.app.assets))
        self.world, self.player, self.shop = game.world, player, None
        with self.world.focus(player):
            self.hud = CoopHUD(self, self.world)

    def toggle_shop(self):
        p = self.player
        if self.shop:
            self.shop.close()
            self.shop = None
            p.controls_locked = False
        elif p.alive_player and self.world.camp.contains(p):
            self.shop = ShopOverlay(self)
            self.hud.draw_level()
            p.controls_locked = True

    def update(self, dt, ending):
        """Before the world moves. Called with the focus on this player."""
        self.time += dt
        if self.player.gone or ending:
            return
        inp = self.input
        if self.shop:
            if inp.hit("escape", "b") or not self.player.alive_player:
                self.toggle_shop()
            else:
                self.shop.update()
        elif inp.hit("b"):
            self.toggle_shop()
        elif inp.hit("return", "kp_enter"):
            self.world.waves.skip_build()

    def render(self):
        w, own = self.world, self.player.own
        with w.focus(self.player):
            w.prompt, w.progress = own["prompt"], own["progress"]
            self.hud.render()


# ---------------------------------------------------------------- the whole game
class CoopGame(Scene):
    def __init__(self, names, assets, mapdef=web_maps.FROZEN_PASS):
        self.inputs = [RemoteInput(), RemoteInput()]
        self.net = NetCanvas()
        super().__init__(Desk(self.net, self.inputs[0], NetAudio(), assets))
        self.shake = [0.0, 0.0]                         # on each one's screen, since the last update
        self.mapdef = mapdef
        self.world = CoopWorld(self, self.mapdef, names)
        self.screens = [Screen(self, p) for p in self.world.players]
        self.music = gameplay.MusicDirector(self)
        self.ending = None                              # seconds left of the end banner
        self.final = None                               # the numbers of the run, once it is over
        self.taken = []                                 # names of the upgrades so far
        self.banner(self.mapdef.name, "%d LIVES BETWEEN YOU" % LIVES, time=3.5)

    @property
    def over(self):
        return self.ending is not None and self.ending <= 0

    def banner(self, text, sub="", color=WHITE, time=2.6):
        for s in self.screens:
            s.hud.show_banner(text, sub, color, time)

    def update(self, dt):
        w = self.world
        for s in self.screens:
            with w.focus(s.player):
                s.update(dt, self.ending is not None)
        w.update(dt)
        for s in self.screens:
            s.hud.update(dt)
        cutscene = w.tunnel and w.tunnel.cutscene
        if self.ending is None and w.player.upgrades.due and not cutscene:
            self.level_up()
        self.handle_events()
        if self.ending is not None:
            self.ending -= dt
        else:
            self.music.update(dt)
        self.app.audio.update(dt)
        for inp in self.inputs:
            inp.end_step()

    def level_up(self):
        card = self.world.level_up()
        self.taken.append(card.name)
        self.app.audio.sfx("sting_clear")
        for screen in self.screens:
            screen.hud.show_level(self.world.player.upgrades.picks + 1, card)

    def handle_events(self):
        w = self.world
        for name, data in w.events:
            if name == "arcade_start":
                self.banner("HERE THEY COME", "STAY TOGETHER", (255, 120, 100))
                self.music.sting("sting_wave", 1.6)
            elif name == "boss" and data == "queen":
                self.banner("BROOD QUEEN", "SHOOT DOWN HER ORBS - HIDE BEHIND WALLS", (150, 230, 120))
                self.audio.sfx("queen_roar")
            elif name == "boss":
                self.banner("ABOMINATION", "HIT THE GLOWING WEAK SPOT", (230, 120, 230))
                self.audio.sfx("boss_roar")
            elif name == "hardened":
                self.banner(*web_hardened.BANNER)
            elif name == "tunnel_rumble":
                self.banner("THE GROUND IS SHAKING", "SOMETHING IS DIGGING TOWARD THE CAMP",
                            (230, 170, 90))
                self.audio.music.stop()
                self.music.hold = 5.0
            elif name == "tunnel_open":
                self.banner("A TUNNEL HAS OPENED!", "ZOMBIES WILL CRAWL OUT OF IT NOW", RED, 3.0)
                self.audio.sfx("boss_roar")
            elif name == "camp_destroyed" and self.ending is None:
                self.end("THE CAMP HAS FALLEN")
                self.audio.sfx("camp_destroyed")
            elif name == "player_dead":
                for s in self.screens:
                    if data:
                        s.hud.show_coin_loss(data)
            elif name == "down" and self.ending is None:
                self.down(data)
        w.events.clear()

    def down(self, player):
        lives = self.world.lives
        if lives <= 0:
            self.end("OUT OF LIVES")
            return
        left = "%d LIVES LEFT BETWEEN YOU" % lives if lives > 1 else "THE NEXT ONE TO GO DOWN ENDS IT"
        for s in self.screens:
            who = "YOU ARE DOWN" if s.player is player else "%s IS DOWN" % player.name
            s.hud.show_banner(who, left, RED, 2.5)

    def end(self, why):
        w = self.world
        for s in self.screens:
            if s.shop:
                s.toggle_shop()
            s.player.controls_locked = True
        self.ending = 2.5
        self.final = {"why": why, "xp": w.stats["xp"], "kills": w.stats["kills"],
                      "time": int(w.waves.elapsed), "level": w.player.upgrades.picks + 1}
        self.banner(why, "", RED, 3.0)
        self.audio.stop_music()

    def render(self):
        self.world.render()
        for s in self.screens:
            s.render()

    # ------------------------------------------------------------ for the browser's own guesswork
    def me(self, index):
        """Where this survivor is and how fast they can walk, so their browser can move them
        right away instead of waiting for the server. The last one is their sprite, or ""."""
        p = self.world.players[index]
        w = self.world
        frozen = p.controls_locked or not p.alive_player or (w.tunnel and w.tunnel.cutscene)
        speed = 0 if frozen else round(p.pace, 1)
        frame = int(p.step_t * 9) % 4 if p.moving else 0
        return [round(p.x, 1), round(p.y, 1), speed,
                "player_%s_%d" % (p.weapon.key, frame) if p.alive_player and not p.controls_locked else ""]
