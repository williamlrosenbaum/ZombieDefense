"""The demo's upgrade trees. At set amounts of XP the game holds still and the player moves one
step outward in a tree: first a tree, then one of its two branches, then one of two upgrades, and
at the end the branch's special ability. Every choice locks the others for the rest of the run.
T shows all the trees (web_tree.py). Importing this file switches it on; the desktop game has none.

To change what a step gives: its words are in TREES, and has("its key") is checked where it works."""
import math
import random

from zombie_defense import config as C
from zombie_defense.content import art_items as AI
from zombie_defense.engine.pixels import PixelBuffer
from zombie_defense.engine.scene import Scene
from zombie_defense.engine.ui import Panel, Text, dim_image, select_frame, wrap
from zombie_defense.game import world as world_module
from zombie_defense.game.defenses import DefenseSpot, ShotgunTrap, Turret
from zombie_defense.game.hud import DIM, GREEN, WHITE, Gauge
from zombie_defense.game.pickups import BandagePickup, CoinPickup
from zombie_defense.game.projectiles import Bullet
from zombie_defense.game.weapons import WEAPON_CLASSES, Knife
from zombie_defense.game.world import World
from zombie_defense.game.zombies import Zombie
from zombie_defense.scenes import gameplay

STEPS = [1000, 5000, 12000, 30000]      # the XP for the tree, branch, upgrade and special ability

LUCKY = 0.15                    # chance of double damage
SPIKES, SPIKES_REACH = 40, 45   # damage to a zombie that hits your armor, if it is this close
DRAIN = 4                       # health per knife kill
BLAST = 4                       # every 4th bullet explodes ...
BLAST_RADIUS, BLAST_DAMAGE = 45, 1.5    # ... for this many times its damage
SHOCK_RADIUS, SHOCK_DAMAGE, SHOCK_SLOW = 70, 8, 0.75    # damage a second, and speed next to it
REGROW, REGROW_WAIT = 5, 4.0    # armor a second, after this many seconds without a hit
SECOND_WIND = 180.0             # seconds before it works again
MEND_SPOT, MEND_CAMP = 4, 1     # health a second


# ---------------------------------------------------------------- the trees
def _drawing(rows, colors):
    b = PixelBuffer(len(rows[0]) + 2, len(rows) + 2)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in colors:
                b.set(x + 1, y + 1, colors[ch])
    return b.outline("#14100e")


def _boot():
    return _drawing(["..####....", "..####....", "..#+##....", "..####....", "..#####...", "..#######.",
                     "..########", "..========"], {"#": "#8a5a30", "+": "#c08a50", "=": "#3a2818"})


def _magazine():
    return _drawing([".oooo.", ".====.", "######", "#+####", "#+####", "#+####", "#+####", "#+####",
                     "######"], {"o": "#e8c060", "=": "#b08030", "#": "#4a5260", "+": "#7a8494"})


def _turret():
    b = AI.turret_base(4)
    head = AI.turret_head(4)
    b.blit(head, (b.w - head.w) // 2, (b.h - head.h) // 2)
    return b


def _shield():
    return _drawing(["bbbbbbbbb", "bwwwbbbbb", "bwwbbbbdb", "bwbbbbbdb", "bbbbbbbdb", ".bbbbbdb.", "..bbbdb..",
                     "...bbb...", "....b...."], {"b": "#4a86d0", "w": "#c4dcfa", "d": "#2c5a94"})


def _arrows():
    return _drawing(["..y...y..", ".yy...yy.", "yyyyyyyyy", ".yy...yy.", "..y...y.."], {"y": "#ffd860"})


def _bolt():
    return _drawing(["...yyy", "..yyy.", ".yyy..", "yyyyyy", "..yyy.", ".yyy..", "yy...."], {"y": "#7ad0ff"})


def _wrench():
    return _drawing(["ss..ss...", "ss..ss...", "ssssss...", ".ssss....", "..sss....", "...sss...",
                     "....sss..", ".....sss.", "......ss."], {"s": "#a8b0bc"})


def _swirl():
    return _drawing(["..wwwww..", ".w.....w.", "w..www..w", "w.w...w.w", "w.w.w.w.w", "w.w..ww..",
                     "w..w.....", ".w.....w.", "..wwwww.."], {"w": "#e8f0ff"})


def _plus_heart():
    b = AI.heart()
    b.rect(4, 2, 1, 3, "#ffffff")
    b.rect(3, 3, 3, 1, "#ffffff")
    return b


class Node:
    """One step in a tree. `kids` are the steps it opens up."""

    def __init__(self, key, name, gives, about, icon, *kids):
        self.key, self.name, self.gives, self.about = key, name, gives, about
        self.icon, self.kids = icon, kids


class Branch(Node):
    """`ability` comes after either of its two upgrades."""

    def __init__(self, key, name, gives, about, icon, ability, *kids):
        super().__init__(key, name, gives, about, icon, *kids)
        self.ability = ability


def _gun(key):
    return lambda: AI.weapon_icon(key)


TREES = [
    Node("gunner", "GUNNER", "+15% DAMAGE", "FOR EVERY GUN YOU CARRY", _gun("rifle"),
         Branch("rapid", "RAPID FIRE", "+15% FIRE RATE", "FOR EVERY GUN YOU CARRY", _gun("lmg"),
                Node("storm", "BULLET STORM", "NO RELOADING", "YOUR GUNS NEVER RUN DRY", _gun("smg")),
                Node("drum", "DRUM MAG", "+40% BULLETS", "IN EVERY MAGAZINE", _magazine),
                Node("hands", "QUICK HANDS", "35% FASTER", "RELOADING", _arrows)),
         Branch("marksman", "MARKSMAN", "+1 ZOMBIE", "EVERY BULLET GOES THROUGH ONE MORE",
                _gun("sniper"),
                Node("blast", "BLAST ROUNDS", "EXPLOSIONS", "EVERY 4TH BULLET BLOWS UP WHERE IT HITS",
                     lambda: AI.grenade()),
                Node("lucky", "LUCKY SHOT", "2X DAMAGE", "FOR 15 BULLETS IN 100", lambda: AI.crit_spot(0)),
                Node("barrel", "LONG BARREL", "+30% RANGE", "FOR EVERY GUN YOU CARRY", AI.bullet_icon))),
    Node("engineer", "ENGINEER", "+20% DAMAGE", "FOR YOUR TRAPS AND TURRETS", _turret,
         Branch("expert", "TURRET EXPERT", "+25% FIRE RATE", "FOR YOUR TURRETS",
                lambda: AI.turret_head(4),
                Node("overdrive", "OVERDRIVE", "NON-STOP FIRE", "TURRETS AND TRAPS NEVER RELOAD", _bolt),
                Node("eagle", "EAGLE EYE", "+25% RANGE", "FOR YOUR TURRETS", lambda: AI.crit_spot(0)),
                Node("shells", "HOT SHELLS", "+1 ZOMBIE", "TURRET SHOTS GO THROUGH ONE MORE",
                     AI.bullet_icon)),
         Branch("fortifier", "FORTIFIER", "+50% HEALTH", "FOR YOUR TRAPS AND TURRETS",
                lambda: AI.turret_base(5),
                Node("shock", "SHOCK FIELD", "ZAP AND SLOW", "ZOMBIES NEAR YOUR TRAPS AND TURRETS",
                     _bolt),
                Node("scrapper", "SCRAPPER", "+20% COINS", "AND THEY FLY TO YOU FROM FURTHER AWAY",
                     lambda: AI.coin(0)),
                Node("mend", "SELF-REPAIR", "SLOW REPAIRS", "TRAPS AND TURRETS FIX THEMSELVES UNLESS BROKEN",
                     _wrench))),
    Node("survivor", "SURVIVOR", "+25 HEALTH", "MORE MAX HEALTH", AI.heart,
         Branch("juggernaut", "JUGGERNAUT", "+50 ARMOR", "MORE MAX ARMOR, AND 50 RIGHT NOW", AI.vest,
                Node("living", "LIVING ARMOR", "IT GROWS BACK", "ONCE NOTHING HITS YOU FOR 4 SECONDS", _shield),
                Node("spikes", "SPIKED ARMOR", "HITS BACK", "HURTS ZOMBIES THAT HIT YOUR ARMOR", AI.vest),
                Node("plates", "HARD PLATES", "-20% DAMAGE", "WHILE YOU WEAR ARMOR", _shield)),
         Branch("medic", "MEDIC", "+1 MEDKIT", "CARRY ONE MORE, AND BANDAGES HEAL 40", AI.medkit,
                Node("wind", "SECOND WIND", "GET BACK UP", "AT FULL HEALTH, ONCE EVERY 3 MINUTES. COSTS NO LIFE",
                     _plus_heart),
                Node("feet", "FAST FEET", "+10% SPEED", "OUTRUN MORE OF THEM", _boot),
                Node("doctor", "CAMP DOCTOR", "CAMP HEALS", "SLOWLY, ALL THE TIME", AI.tent_icon))),
    Node("brawler", "BRAWLER", "+75% KNIFE", "MORE KNIFE DAMAGE. F OR RIGHT CLICK", _gun("knife"),
         Branch("berserker", "BERSERKER", "+40% SWINGS", "SWING THE KNIFE FASTER", _arrows,
                Node("whirl", "WHIRLWIND", "HIT THEM ALL", "EVERY SWING GOES ALL AROUND YOU", _swirl),
                Node("blade", "LONG BLADE", "+35% REACH", "FOR THE KNIFE", _gun("knife")),
                Node("sprint", "SPRINTER", "+12% SPEED", "CLOSE IN FASTER", _boot)),
         Branch("thirst", "BLOODTHIRST", "+%d HEALTH" % DRAIN, "FOR EVERY KNIFE KILL", AI.heart,
                Node("execute", "EXECUTIONER", "FINISH THEM", "THE KNIFE KILLS ANYTHING UNDER HALF HEALTH, BAR BOSSES",
                     AI.skull_icon),
                Node("skin", "THICK SKIN", "+30 HEALTH", "MORE MAX HEALTH", _plus_heart),
                Node("knockout", "KNOCKOUT", "BIG KNOCKBACK", "THE KNIFE SENDS ZOMBIES FLYING", _swirl))),
]
COLORS = {"gunner": (255, 150, 140), "engineer": (120, 205, 245), "survivor": (150, 225, 120),
          "brawler": (255, 215, 100)}


class Upgrades:
    """The path the player has taken in this run."""

    def __init__(self, player):
        self.player, self.world = player, player.world
        self.path = []
        self.keys = set()
        self.spare_coins = 0.0          # parts of a coin, kept until they make a whole one
        self.shots = 0
        self.calm = 0.0                 # seconds since something last hurt you
        self.wind_left = 0.0
        self.shock_t = 0.0

    def has(self, key):
        return key in self.keys

    @property
    def due(self):
        return len(self.path) < len(STEPS) and self.world.stats["xp"] >= STEPS[len(self.path)]

    @property
    def progress(self):
        """How far it is to the next step, 0 to 1."""
        done = len(self.path)
        if done == len(STEPS):
            return 1.0
        last = STEPS[done - 1] if done else 0
        return (self.world.stats["xp"] - last) / (STEPS[done] - last)

    def offer(self):
        """The steps that are open now."""
        done = len(self.path)
        if done == 0:
            return TREES
        if done < 3:
            return self.path[-1].kids
        return [self.path[1].ability] if done == 3 else []

    def take(self, node):
        self.path.append(node)
        self.keys.add(node.key)
        key, p = node.key, self.player
        if key in ("survivor", "skin"):
            more = 25 if key == "survivor" else 30
            p.max_hp += more
            p.hp += more
        elif key == "juggernaut":
            p.max_armor += 50
            p.armor += 50
        elif key == "medic":
            p.max_medkits += 1
            p.medkits += 1
        elif key == "feet":
            p.speed = type(p).speed * 1.1
        elif key == "sprint":
            p.speed = type(p).speed * 1.12
        elif key == "brawler":
            p.knife.damage = Knife.damage * 1.75
        elif key == "berserker":
            p.knife.cooldown_time = Knife.cooldown_time / 1.4
        elif key == "blade":
            p.knife.reach = Knife.reach * 1.35
        elif key == "whirl":
            p.knife.arc = math.pi
        for gun in [p.pistol] + p.mains():
            self.tune_gun(gun)
        for spot in self.world.spots:
            if spot.defense:
                part = spot.hp / spot.max_hp
                self.tune_defense(spot.defense)
                spot.hp = spot.max_hp * part

    # both start from the class's own numbers, so running them again changes nothing
    def tune_gun(self, gun):
        cls, has = WEAPON_CLASSES[gun.key], self.has
        gun.damage = cls.damage * (1.15 if has("gunner") else 1)
        gun.fire_delay = cls.fire_delay / (1.15 if has("rapid") else 1)
        gun.mag_size = round(cls.mag_size * (1.4 if has("drum") else 1))
        gun.reload_time = cls.reload_time * (0.65 if has("hands") else 1)
        gun.pierce = cls.pierce + has("marksman")
        gun.range = cls.range * (1.3 if has("barrel") else 1)

    def tune_defense(self, defense):
        cls, has = type(defense), self.has
        defense.damage = cls.damage * (1.2 if has("engineer") else 1)
        defense.max_hp = cls.max_hp * (1.5 if has("fortifier") else 1)
        if isinstance(defense, Turret):
            defense.fire_delay = cls.fire_delay / (1.25 if has("expert") else 1)
            defense.reach = cls.reach * (1.25 if has("eagle") else 1)
        elif has("overdrive") and not isinstance(defense, ShotgunTrap):
            defense.cooldown_time = 1.0         # a claymore still needs a moment between blasts

    # ------------------------------------------------------------ what works over time
    def update(self, dt):
        p, w, has = self.player, self.world, self.has
        self.calm += dt
        self.wind_left = max(0.0, self.wind_left - dt)
        if has("storm"):
            for gun in [p.pistol] + p.mains():
                gun.mag, gun.reload_left = gun.mag_size, 0.0
        if has("living") and self.calm >= REGROW_WAIT and p.alive_player:
            p.armor = min(p.max_armor, p.armor + REGROW * dt)
        if has("doctor") and 0 < w.camp.hp:
            w.camp.repair(MEND_CAMP * dt)
        if has("mend"):
            for spot in w.spots:
                if spot.damaged and not spot.broken:
                    spot.hp = min(spot.max_hp, spot.hp + MEND_SPOT * dt)
        if has("overdrive"):
            for spot in w.spots:
                d = spot.defense
                if isinstance(d, Turret):
                    d.ammo, d.reload_left = d.mag_size, 0.0
                elif isinstance(d, ShotgunTrap):
                    d.charges, d.reload_left = 2, 0.0
        if has("shock"):
            self.shock_t -= dt
            if self.shock_t <= 0:
                self.shock_t += 0.25
                self.shock(0.25)

    def shock(self, seconds):
        spots = [s for s in self.world.spots if s.defense and not s.broken]
        for z in list(self.world.zombies):
            if not z.alive:
                continue
            near = any(z.dist_to(s) < SHOCK_RADIUS for s in spots)
            if near != getattr(z, "shocked", False):
                z.shocked = near
                z.speed *= SHOCK_SLOW if near else 1 / SHOCK_SLOW
            if near:
                if random.random() < 0.25:
                    self.world.effects.sparks(z.x, z.y, 2, "#7ad0ff")
                z.hp -= SHOCK_DAMAGE * seconds          # goes past armor, without the noise of a hit
                if z.hp <= 0:
                    z.kill()


# ---------------------------------------------------------------- where they work
class TreePlayer(world_module.Player):
    def __init__(self, world, x, y):
        super().__init__(world, x, y)
        self.upgrades = Upgrades(self)

    def update(self, dt):
        super().update(dt)
        self.upgrades.update(dt)

    def give_weapon(self, key, state=None):
        old = super().give_weapon(key, state)
        self.upgrades.tune_gun(self.weapon)
        return old

    def hurt(self, amount):
        ups, before = self.upgrades, self.armor
        if before > 0 and ups.has("plates"):
            amount *= 0.8
        ups.calm = 0.0
        super().hurt(amount)
        if self.armor < before and ups.has("spikes"):
            near = [z for z in self.world.zombies if z.alive
                    and self.dist_to(z) < SPIKES_REACH + z.radius]
            if near:
                z = min(near, key=self.dist_to)
                z.take_damage(SPIKES, self.angle_to(z), 6.0, "spikes")

    def die(self):
        ups = self.upgrades
        if ups.has("wind") and ups.wind_left <= 0:
            ups.wind_left = SECOND_WIND
            self.hp = self.max_hp
            self.safe_left = 3.0                # web_lives.py: nothing can hurt you while you blink
            self.world.audio.sfx("heal")
            self.world.effects.text(self.x - 66, self.y - 40, "SECOND WIND!", (150, 225, 120), 1.6)
            return
        super().die()


world_module.Player = TreePlayer

_upgrade, _render_spot, _bandage = DefenseSpot.upgrade, DefenseSpot.render, BandagePickup.collect
_reach, _coins, _spawn_bullet = CoinPickup.magnet_radius, World.add_coins, World.spawn_bullet
_melee, _swing, _damage = World.melee, Knife.swing, Zombie.take_damage
_fly, _fire = Bullet.update, Turret.fire


def upgrade(self, silent=False):
    _upgrade(self, silent)
    self.world.player.upgrades.tune_defense(self.defense)
    self.hp = float(self.max_hp)


def render_spot(self):
    """A faint ring shows how far the shock field reaches."""
    _render_spot(self)
    if self.defense and self.world.player.upgrades.has("shock"):
        if not hasattr(self, "ring"):
            self.ring = self.world.new_item("oval", "ground", fill="", outline="#3f7fa8", width=1)
        r = SHOCK_RADIUS if not self.broken else -100
        x, y = self.x + self.world.ox, self.y + self.world.oy
        self.world.canvas.coords(self.ring, *((x - r, y - r, x + r, y + r) if r > 0 else (-10,) * 4))


def collect_bandage(self, player):
    self.heal = BandagePickup.heal + 15 * player.upgrades.has("medic")
    return _bandage(self, player)


def coin_reach(self):
    return _reach * (1.75 if self.world.player.upgrades.has("scrapper") else 1)


def add_coins(self, amount):
    ups = self.player.upgrades
    ups.spare_coins += amount * 0.2 * ups.has("scrapper")
    extra = int(ups.spare_coins)
    ups.spare_coins -= extra
    _coins(self, amount + extra)


def spawn_bullet(self, x, y, angle, weapon, owner="player"):
    _spawn_bullet(self, x, y, angle, weapon, owner)
    ups, bullet = self.player.upgrades, self.projectiles[-1]
    if ups.has("lucky") and random.random() < LUCKY:
        bullet.damage *= 2
    if ups.has("blast"):
        ups.shots += 1
        bullet.blast = ups.shots % BLAST == 0


def fly(self, dt):
    _fly(self, dt)
    if self.blast and self.hit_set:
        self.blast = False
        w = self.world
        w.effects.anim(self.x, self.y, "explosion", 5, fps=18)
        w.explode(self.x, self.y, BLAST_RADIUS, self.damage * BLAST_DAMAGE, visual=False)


def fire(self, target_dist):
    shots = len(self.world.projectiles)
    _fire(self, target_dist)
    if len(self.world.projectiles) > shots and self.world.player.upgrades.has("shells"):
        self.world.projectiles[-1].pierce += 1


def melee(self, *args):
    before = self.stats["kills"]
    hit = _melee(self, *args)
    p, kills = self.player, self.stats["kills"] - before
    if kills and p.upgrades.has("thirst") and p.alive_player:
        p.hp = min(p.max_hp, p.hp + DRAIN * kills)
    return hit


def swing(self, shooter):
    done = _swing(self, shooter)
    if done and shooter.upgrades.has("whirl"):
        w = shooter.world
        for turn in (0.5, 1.0, 1.5):
            a = shooter.aim + math.pi * turn
            w.effects.anim_frames(shooter.x + math.cos(a) * 4, shooter.y + math.sin(a) * 4,
                                  [w.assets.rot("slash_%d" % i, a) for i in range(3)], fps=20)
    return done


def take_damage(self, amount, from_angle=None, knock=0.0, kind="bullet", pierce_armor=False):
    ups = self.world.player.upgrades
    if kind == "melee" and ups.has("knockout"):
        knock *= 4
    _damage(self, amount, from_angle, knock, kind, pierce_armor)
    if (kind == "melee" and ups.has("execute") and self.alive and not self.is_boss
            and self.hp + self.armor_hp < self.max_hp / 2):
        self.kill()


DefenseSpot.upgrade, DefenseSpot.render, BandagePickup.collect = upgrade, render_spot, collect_bandage
CoinPickup.magnet_radius = property(coin_reach)
World.add_coins, World.spawn_bullet, World.melee = add_coins, spawn_bullet, melee
Bullet.blast, Bullet.update, Turret.fire = False, fly, fire
Knife.swing, Zombie.take_damage = swing, take_damage


# ---------------------------------------------------------------- on screen
class TreeHUD(gameplay.HUD):
    """Under the XP: how many steps you have taken, and a bar that fills up to the next one."""

    xp_plate_h = 46

    def __init__(self, scene, world):
        super().__init__(scene, world)
        c, tags, y = self.canvas, scene.tags("hud"), C.SCREEN_H - 28
        self.level_text = Text(c, tags, 16, y, "", WHITE, 2)
        self.level_bar = Gauge(c, tags, 92, y + 3, 92, 8, "#5a9cf0", segments=0, trail=False)

    def render(self):
        super().render()
        ups = self.world.player.upgrades
        done = len(ups.path)
        self.level_text.set("LVL %d" % (done + 1) if done < len(STEPS) else "MAX",
                            COLORS[ups.path[0].key] if done else WHITE)
        self.level_bar.set(ups.progress)


class StepScene(Scene):
    """The steps that are open now, as cards over the frozen game. One has to be picked."""

    transparent = True
    LOCK = 0.5                  # seconds before a card can be picked, so a stray shot doesn't
    WIDTHS = {4: 236, 2: 300, 1: 340}
    H, GAP, Y = 276, 14, 262
    HEADINGS = ["CHOOSE A TREE", "CHOOSE A BRANCH", "CHOOSE AN UPGRADE", "SPECIAL ABILITY"]
    WARNINGS = ["THE OTHER THREE LOCK FOR THIS RUN", "THE OTHER ONE LOCKS FOR THIS RUN",
                "THE OTHER ONE LOCKS FOR THIS RUN", "YOU REACHED THE END OF THE TREE"]

    def __init__(self, app, game):
        super().__init__(app)
        self.upgrades = game.world.player.upgrades

    def enter(self):
        self.audio.music.set_volume(self.audio.music_volume * 0.4)
        self.audio.sfx("sting_clear")
        self.image(0, 0, dim_image(150))
        cx, tags, step = C.SCREEN_W // 2, self.tags(), len(self.upgrades.path)
        Text(self.canvas, tags, cx, 150, self.HEADINGS[step], C.UI_GOLD, 5, "n", gradient=True)
        Text(self.canvas, tags, cx, 212, self.WARNINGS[step], WHITE, 2, "n")
        self.offer = self.upgrades.offer()
        n = len(self.offer)
        self.w = self.WIDTHS[n]
        left = cx - (n * self.w + (n - 1) * self.GAP) // 2
        self.xs = [left + i * (self.w + self.GAP) for i in range(n)]
        self.icons = [node.icon().to_photo(3) for node in self.offer]
        for i, node in enumerate(self.offer):
            self.draw_card(self.xs[i], i, node)
        self.frame = self.image(0, 0, select_frame(self.w + 12, self.H + 12))
        keys = "ENTER OR CLICK: TAKE IT" if n == 1 else "CLICK A CARD, OR PRESS %s OR %d" % (
            ", ".join(str(i) for i in range(1, n)), n)
        Text(self.canvas, tags, cx, self.Y + self.H + 22, keys + "     T: SEE ALL THE TREES", DIM, 2, "n")
        self.index = 0
        self.point(0)

    def draw_card(self, x, i, node):
        c, tags, mid, y = self.canvas, self.tags(), x + self.w // 2, self.Y
        color = COLORS[(self.upgrades.path or [node])[0].key]
        Panel(c, tags, x, y, self.w, self.H)
        if len(self.offer) > 1:
            Text(c, tags, x + 22, y + 18, str(i + 1), DIM, 2)
        self.image(mid, y + 54, self.icons[i], "center")
        Text(c, tags, mid, y + 92, node.name, color, 3, "n")
        Text(c, tags, mid, y + 122, node.gives, GREEN, 2 if len(node.gives) * 18 > self.w - 36 else 3, "n")
        for n, line in enumerate(wrap(node.about, 2, self.w - 36).split("\n")):
            Text(c, tags, mid, y + 152 + n * 18, line, WHITE, 2, "n")
        ends = [node.ability] if isinstance(node, Branch) else [b.ability for b in node.kids]
        if ends:
            Text(c, tags, mid, y + 206, "LEADS TO", DIM, 2, "n")
            for n, end in enumerate(ends):
                Text(c, tags, mid, y + 224 + n * 16, end.name, C.UI_GOLD, 2, "n")

    def exit(self):
        self.audio.music.set_volume(self.audio.music_volume)
        super().exit()

    def point(self, i):
        if i != self.index:
            self.audio.sfx("menu_move")
        self.index = i
        self.canvas.coords(self.frame, self.xs[i] - 6, self.Y - 6)

    def update(self, dt):
        inp, n = self.input, len(self.offer)
        mx, my = inp.mouse
        over = next((i for i, x in enumerate(self.xs)
                     if x <= mx < x + self.w and self.Y <= my < self.Y + self.H), None)
        if over is not None and (inp.mouse_moved or inp.mouse_hit(1)):
            self.point(over)
        if inp.hit("left", "a"):
            self.point((self.index - 1) % n)
        if inp.hit("right", "d"):
            self.point((self.index + 1) % n)
        if inp.hit("t"):
            self.app.push(TreeScene(self.app, self.upgrades))
            return
        if self.time < self.LOCK:
            return
        for i in range(n):
            if inp.hit(str(i + 1)):
                self.point(i)
                self.pick()
                return
        if inp.hit("return", "kp_enter", "space") or over is not None and inp.mouse_hit(1):
            self.pick()

    def pick(self):
        self.upgrades.take(self.offer[self.index])
        self.audio.sfx("menu_select")
        self.app.pop()


class TreeGameplayScene(gameplay.GameplayScene):
    def update(self, dt):
        w = self.world
        if self.ending is None and not self.shop and not (w.tunnel and w.tunnel.cutscene):
            if w.player.upgrades.due and w.player.alive_player:
                self.app.push(StepScene(self.app, self))
                return
            if self.input.hit("t"):
                self.app.push(TreeScene(self.app, w.player.upgrades))
                return
        super().update(dt)


gameplay.HUD = TreeHUD
gameplay.GameplayScene = TreeGameplayScene

from web_tree import TreeScene                                  # noqa: E402  (it needs TREES)
