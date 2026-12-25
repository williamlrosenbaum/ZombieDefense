"""The demo's upgrade trees. At set amounts of XP the game holds still and the player picks one of
three cards: the next step in two different trees, or something to use right away. Every tree can
be climbed to its third step, but only one of them to its end, the special ability. Inside a tree,
taking one of two steps locks the other. T shows all the trees (web_tree.py). Importing this file
switches it on; the desktop game has none.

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
from zombie_defense.game.hud import DIM, GREEN, RED, WHITE, Gauge
from zombie_defense.game.pickups import BandagePickup, CoinPickup, GrenadePickup
from zombie_defense.game.projectiles import Bullet
from zombie_defense.game.weapons import WEAPON_CLASSES, Knife
from zombie_defense.game.world import World
from zombie_defense.game.zombies import Zombie
from zombie_defense.scenes import gameplay

CHOICES = [1000, 5000, 12000, 20000, 30000]     # the XP for each choice ...
CHOICE_STEP = 10000                             # ... and after those, one every this many
END = 4                                         # steps in a tree; the last is the special ability

LUCKY = 0.15                    # chance of double damage
SPIKES, SPIKES_REACH = 40, 45   # damage to a zombie that hits your armor, if it is this close
DRAIN = 4                       # health per knife kill
BLAST = 4                       # every 4th bullet explodes ...
BLAST_RADIUS, BLAST_DAMAGE = 45, 1.5    # ... for this many times its damage
SHOCK_RADIUS, SHOCK_DAMAGE, SHOCK_SLOW = 70, 8, 0.75    # damage a second, and speed next to it
REGROW, REGROW_WAIT = 5, 4.0    # armor a second, after this many seconds without a hit
SECOND_WIND = 180.0             # seconds before it works again
MEND_SPOT, MEND_CAMP = 4, 1     # health a second
COIN_CARD, CAMP_CARD = 400, 250 # what the cards you use right away give


def choice_xp(n):
    """The XP for choice number n, counted from 0."""
    past = n - len(CHOICES) + 1
    return CHOICES[-1] + CHOICE_STEP * past if past > 0 else CHOICES[n]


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


def steps_of(tree):
    return [tree] + [n for b in tree.kids for n in (b, *b.kids, b.ability)]


def tree_of(node):
    return next(t for t in TREES if node in steps_of(t))


def rival(node):
    """The step that locks when this one is taken, or None."""
    for parent in steps_of(tree_of(node)):
        if node in parent.kids:
            return next(k for k in parent.kids if k is not node)
    return None


COLORS = {"gunner": (255, 150, 140), "engineer": (120, 205, 245), "survivor": (150, 225, 120),
          "brawler": (255, 215, 100)}


class Supply:
    """A card to use right away. `useful` says if it would do anything now."""

    def __init__(self, key, name, gives, about, icon, useful, use):
        self.key, self.name, self.gives, self.about = key, name, gives, about
        self.icon, self.useful, self.use = icon, useful, use


def _heal(p):
    p.hp = p.max_hp


def _armor(p):
    p.armor = p.max_armor


def _medkits(p):
    p.medkits = p.max_medkits


def _grenades(p):
    p.grenades = GrenadePickup.MAX


def _coin_card(p):
    p.world.coins += COIN_CARD


def _fix_all(p):
    for spot in p.world.spots:
        if spot.damaged:
            spot.repair()


SUPPLIES = [
    Supply("coins", "COINS", "+%d COINS" % COIN_CARD, "TO SPEND RIGHT NOW", lambda: AI.coin(0),
           lambda p: True, _coin_card),
    Supply("health", "PATCH UP", "FULL HEALTH", "RIGHT NOW", AI.heart,
           lambda p: p.hp <= p.max_hp * 0.7, _heal),
    Supply("armor", "FRESH VEST", "FULL ARMOR", "RIGHT NOW", AI.vest,
           lambda p: p.armor <= p.max_armor * 0.6, _armor),
    Supply("medkits", "MEDICAL BAG", "FULL MEDKITS", "AS MANY AS YOU CAN CARRY", AI.medkit,
           lambda p: p.medkits < p.max_medkits, _medkits),
    Supply("grenades", "GRENADE BOX", "%d GRENADES" % GrenadePickup.MAX, "AS MANY AS YOU CAN CARRY",
           AI.grenade, lambda p: p.grenades < GrenadePickup.MAX - 1, _grenades),
    Supply("camp", "CAMP REPAIR", "+%d CAMP" % CAMP_CARD, "FIXES UP THE CAMP RIGHT NOW", AI.tent_icon,
           lambda p: p.world.camp.hp <= p.world.camp.max_hp - 100,
           lambda p: p.world.camp.repair(CAMP_CARD)),
    Supply("fix", "REPAIR CREW", "FIX DEFENSES", "EVERY TRAP AND TURRET, BROKEN ONES TOO", _wrench,
           lambda p: sum(s.damaged for s in p.world.spots) >= 2, _fix_all),
]


class Upgrades:
    """What the player has picked in this run."""

    def __init__(self, player):
        self.player, self.world = player, player.world
        self.picks = 0                          # choices made, supplies too
        self.paths = {tree.key: [] for tree in TREES}
        self.keys = set()
        self.last_tree = None                   # the tree that was climbed last
        self.cards = []                         # the three to choose from now
        self.passed = set()                     # keys of tree cards offered last time but not taken
        self.spare_coins = 0.0                  # parts of a coin, kept until they make a whole one
        self.shots = 0
        self.calm = 0.0                         # seconds since something last hurt you
        self.wind_left = 0.0
        self.shock_t = 0.0

    def has(self, key):
        return key in self.keys

    @property
    def due(self):
        return self.world.stats["xp"] >= choice_xp(self.picks)

    @property
    def progress(self):
        """How far it is to the next choice, 0 to 1."""
        last = choice_xp(self.picks - 1) if self.picks else 0
        return (self.world.stats["xp"] - last) / (choice_xp(self.picks) - last)

    @property
    def finished(self):
        """The tree whose end was reached, or None."""
        return next((t for t in TREES if len(self.paths[t.key]) == END), None)

    @property
    def main_tree(self):
        """The tree climbed furthest, or None."""
        best = max(TREES, key=lambda t: (len(self.paths[t.key]), t is self.last_tree))
        return best if self.paths[best.key] else None

    def next_steps(self, tree):
        """The steps that can be taken in this tree now."""
        path = self.paths[tree.key]
        if not path:
            return [tree]
        if len(path) < END - 1:
            return path[-1].kids
        return [path[1].ability] if len(path) == END - 1 and not self.finished else []

    def offer(self):
        """Three cards: the next step in two trees, one of them the tree climbed furthest, and a
        supply. They stay the same until one is taken."""
        if not self.cards:
            trees = [t for t in TREES if self.next_steps(t)]
            random.shuffle(trees)
            trees.sort(key=lambda t: (len(self.paths[t.key]), t is self.last_tree), reverse=True)
            rest = trees[1:]
            random.shuffle(rest)
            for tree in trees[:1] + rest[:1]:
                steps = self.next_steps(tree)
                # of two steps, the one that was not on the last cards comes first
                self.cards.append(min(steps, key=lambda s: (s.key in self.passed, random.random())))
            useful = [s for s in SUPPLIES if s.useful(self.player)]
            self.cards += random.sample(useful, min(3 - len(self.cards), len(useful)))
        return self.cards

    def take(self, card):
        self.passed = {c.key for c in self.cards if c is not card}
        self.cards = []
        self.picks += 1
        if isinstance(card, Supply):
            card.use(self.player)
            return
        tree = tree_of(card)
        self.paths[tree.key].append(card)
        self.last_tree = tree
        self.keys.add(card.key)
        key, p, has = card.key, self.player, self.has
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
        elif key == "whirl":
            p.knife.arc = math.pi
        p.speed = type(p).speed * (1.1 if has("feet") else 1) * (1.12 if has("sprint") else 1)
        p.knife.damage = Knife.damage * (1.75 if has("brawler") else 1)
        p.knife.cooldown_time = Knife.cooldown_time / (1.4 if has("berserker") else 1)
        p.knife.reach = Knife.reach * (1.35 if has("blade") else 1)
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
World.xp_milestone = lambda self, mark: None        # the cards replace the loot box every 2500 XP
Bullet.blast, Bullet.update, Turret.fire = False, fly, fire
Knife.swing, Zombie.take_damage = swing, take_damage


# ---------------------------------------------------------------- on screen
class TreeHUD(gameplay.HUD):
    """Under the XP: how many choices you have made, and a bar that fills up to the next one."""

    xp_plate_h = 46

    def __init__(self, scene, world):
        super().__init__(scene, world)
        c, tags, y = self.canvas, scene.tags("hud"), C.SCREEN_H - 28
        self.level_text = Text(c, tags, 16, y, "", WHITE, 2)
        self.level_bar = Gauge(c, tags, 92, y + 3, 92, 8, "#5a9cf0", segments=0, trail=False)

    def render(self):
        super().render()
        ups = self.world.player.upgrades
        tree = ups.main_tree
        self.level_text.set("LVL %d" % (ups.picks + 1), COLORS[tree.key] if tree else WHITE)
        self.level_bar.set(ups.progress)


class ChoiceScene(Scene):
    """Three cards over the frozen game. One has to be picked."""

    transparent = True
    LOCK = 0.5                  # seconds before a card can be picked, so a stray shot doesn't
    W, H, GAP, Y = 300, 286, 22, 256

    def __init__(self, app, game):
        super().__init__(app)
        self.upgrades = game.world.player.upgrades

    def enter(self):
        self.audio.music.set_volume(self.audio.music_volume * 0.4)
        self.audio.sfx("sting_clear")
        self.image(0, 0, dim_image(150))
        cx, tags = C.SCREEN_W // 2, self.tags()
        Text(self.canvas, tags, cx, 144, "LEVEL %d" % (self.upgrades.picks + 2), C.UI_GOLD, 5, "n",
             gradient=True)
        self.offer = self.upgrades.offer()
        n = len(self.offer)
        Text(self.canvas, tags, cx, 208, "CLIMB A TREE, OR TAKE SOMETHING TO USE NOW", WHITE, 2, "n")
        left = cx - (n * self.W + (n - 1) * self.GAP) // 2
        self.xs = [left + i * (self.W + self.GAP) for i in range(n)]
        self.icons = [card.icon().to_photo(3) for card in self.offer]
        for i, card in enumerate(self.offer):
            self.draw_card(self.xs[i], i, card)
        self.frame = self.image(0, 0, select_frame(self.W + 12, self.H + 12))
        Text(self.canvas, tags, cx, self.Y + self.H + 22,
             "CLICK A CARD, OR PRESS ITS NUMBER     T: SEE ALL THE TREES", DIM, 2, "n")
        self.index = 0
        self.point(0)

    def draw_card(self, x, i, card):
        c, tags, mid, y = self.canvas, self.tags(), x + self.W // 2, self.Y
        Panel(c, tags, x, y, self.W, self.H)
        Text(c, tags, x + 22, y + 18, str(i + 1), DIM, 2)
        supply = isinstance(card, Supply)
        if supply:
            color, tag = WHITE, "USE IT NOW"
        else:
            tree = tree_of(card)
            color = COLORS[tree.key]
            tag = "%s %d/%d" % (tree.name, len(self.upgrades.paths[tree.key]) + 1, END)
        Text(c, tags, mid, y + 18, tag, DIM, 2, "n")
        self.image(mid, y + 64, self.icons[i], "center")
        Text(c, tags, mid, y + 98, card.name, color, 3, "n")
        Text(c, tags, mid, y + 128, card.gives, GREEN, 3, "n")
        for n, line in enumerate(wrap(card.about, 2, self.W - 36).split("\n")):
            Text(c, tags, mid, y + 158 + n * 18, line, WHITE, 2, "n")
        if supply:
            return
        ends = [card.ability] if isinstance(card, Branch) else [b.ability for b in card.kids]
        lines = [("LEADS TO " if not n else "OR ") + end.name for n, end in enumerate(ends)]
        for n, line in enumerate(lines):
            Text(c, tags, mid, y + 216 + n * 18, line, C.UI_GOLD, 2, "n")
        other = rival(card)
        if other:
            Text(c, tags, mid, y + 252, "LOCKS " + other.name, RED, 2, "n")
        elif not card.kids:
            Text(c, tags, mid, y + 234, "SPECIAL ABILITY", C.UI_GOLD, 2, "n")
            Text(c, tags, mid, y + 252, "LOCKS THE OTHER ENDS", RED, 2, "n")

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
                     if x <= mx < x + self.W and self.Y <= my < self.Y + self.H), None)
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
                self.app.push(ChoiceScene(self.app, self))
                return
            if self.input.hit("t"):
                self.app.push(TreeScene(self.app, w.player.upgrades))
                return
        super().update(dt)


gameplay.HUD = TreeHUD
gameplay.GameplayScene = TreeGameplayScene

from web_tree import TreeScene                                  # noqa: E402  (it needs TREES)
