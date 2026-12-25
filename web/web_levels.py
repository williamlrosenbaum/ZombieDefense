"""The demo's level-ups. At set amounts of XP the game holds still and the player picks one of
three upgrades, which last for the whole run. Importing this file switches it on; the desktop
game has no levels.

To add an upgrade: put a line in UPGRADES, and use player.upgrades.count("its key") where it works."""
import random

from zombie_defense import config as C
from zombie_defense.content import art_items as AI
from zombie_defense.engine.pixels import PixelBuffer
from zombie_defense.engine.scene import Scene
from zombie_defense.engine.ui import Panel, Text, dim_image, select_frame, wrap
from zombie_defense.game import world as world_module
from zombie_defense.game.defenses import DefenseSpot
from zombie_defense.game.hud import BLUE, DIM, GREEN, WHITE, Gauge
from zombie_defense.game.pickups import BandagePickup, CoinPickup
from zombie_defense.game.weapons import WEAPON_CLASSES, Knife
from zombie_defense.game.world import World
from zombie_defense.scenes import gameplay

# the XP that brings each level, and how far apart they are after the last of these
LEVELS = [500, 1250, 2500, 4500, 7000, 10000, 14000, 18500, 24000, 30000]
LEVEL_STEP = 10000
CHOICES = 3
RARE_LEVEL = 6                  # rare upgrades can come up from this level on ...
RARE_CHANCE = 0.35              # ... this often, and then only one of them

REPAIR = 150                    # camp health
LUCKY = 0.1                     # chance of double damage
SPIKES = 40                     # damage to a zombie that hits your armor ...
SPIKES_REACH = 45               # ... if it is this close
DRAIN = 3                       # health per knife kill


def level_xp(level):
    """The XP at which `level` is reached. You start at level 1."""
    if level < 2:
        return 0
    past = level - 1 - len(LEVELS)
    return LEVELS[-1] + LEVEL_STEP * past if past > 0 else LEVELS[level - 2]


# ---------------------------------------------------------------- the upgrades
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


class Upgrade:
    def __init__(self, key, name, gives, about, icon, most, rare=False):
        self.key, self.name, self.gives, self.about = key, name, gives, about
        self.icon, self.most, self.rare = icon, most, rare      # `most`: times you can take it


UPGRADES = [
    Upgrade("damage", "GUN DAMAGE", "+10%", "EVERY GUN YOU CARRY", lambda: AI.weapon_icon("rifle"), 5),
    Upgrade("rate", "FIRE RATE", "+8%", "EVERY GUN YOU CARRY", lambda: AI.weapon_icon("lmg"), 4),
    Upgrade("reload", "RELOAD", "15% FASTER", "EVERY GUN YOU CARRY", _magazine, 4),
    Upgrade("magazine", "MAGAZINE", "+20%", "MORE SHOTS BEFORE A RELOAD", _magazine, 3),
    Upgrade("knife", "KNIFE", "+40% DAMAGE", "F OR RIGHT CLICK TO SWING",
            lambda: AI.weapon_icon("knife"), 4),
    Upgrade("health", "MAX HEALTH", "+15", "HEALS YOU FOR 15 TOO", AI.heart, 5),
    Upgrade("armor", "MAX ARMOR", "+25", "PUTS 25 ARMOR ON YOU TOO", AI.vest, 4),
    Upgrade("speed", "MOVE SPEED", "+5%", "OUTRUN MORE OF THEM", _boot, 3),
    Upgrade("medkits", "MEDKITS", "CARRY +1", "AND ONE MEDKIT RIGHT NOW", AI.medkit, 2),
    Upgrade("bandages", "BANDAGES", "+15 HEALTH", "EACH ONE HEALS YOU FOR MORE", AI.bandage, 2),
    Upgrade("turrets", "TURRETS", "+10% DAMAGE", "TRAPS HIT HARDER TOO", _turret, 5),
    Upgrade("sturdy", "DEFENSES", "+25% HEALTH", "TRAPS AND TURRETS LAST LONGER",
            lambda: AI.turret_base(5), 3),
    Upgrade("coins", "COINS", "+15%", "FROM EVERYTHING ZOMBIES DROP", AI.coin_bag, 3),
    Upgrade("magnet", "COIN MAGNET", "+50% REACH", "COINS FLY TO YOU FROM FURTHER AWAY",
            lambda: AI.coin(0), 3),
    Upgrade("builder", "BUILDER", "10% CHEAPER", "UPGRADES AND REPAIRS TOO",
            lambda: AI.defense_pad(True), 3),
    Upgrade("repair", "CAMP REPAIR", "+%d" % REPAIR, "CAMP HEALTH, RIGHT NOW", AI.tent_icon, 999),
    Upgrade("pierce", "PIERCING", "+1 ZOMBIE", "BULLETS GO THROUGH ONE MORE", AI.bullet_icon, 1, True),
    Upgrade("lucky", "LUCKY SHOT", "2X DAMAGE", "ONE BULLET IN TEN", lambda: AI.crit_spot(0), 1, True),
    Upgrade("drain", "BLOODTHIRST", "+%d HEALTH" % DRAIN, "FOR EVERY KNIFE KILL",
            lambda: AI.weapon_icon("knife"), 1, True),
    Upgrade("spikes", "SPIKED ARMOR", "HITS BACK", "HURTS ZOMBIES THAT HIT YOUR ARMOR", AI.vest, 1, True),
]


class Upgrades:
    """What the player has picked in this run, and the level they are at."""

    def __init__(self, player):
        self.player, self.world = player, player.world
        self.level = 1
        self.taken = {}
        self.spare_coins = 0.0          # parts of a coin, kept until they make a whole one

    def count(self, key):
        return self.taken.get(key, 0)

    @property
    def due(self):
        return self.world.stats["xp"] >= level_xp(self.level + 1)

    @property
    def progress(self):
        """How far it is to the next level, 0 to 1."""
        last, following = level_xp(self.level), level_xp(self.level + 1)
        return (self.world.stats["xp"] - last) / (following - last)

    def offer(self):
        """Three different upgrades that can still be taken."""
        camp = self.world.camp
        open_ = [u for u in UPGRADES if self.count(u.key) < u.most
                 and not (u.key == "repair" and camp.hp > camp.max_hp - REPAIR)]
        picks = random.sample([u for u in open_ if not u.rare], CHOICES)
        rare = [u for u in open_ if u.rare]
        if rare and self.level + 1 >= RARE_LEVEL and random.random() < RARE_CHANCE:
            picks[random.randrange(CHOICES)] = random.choice(rare)
        return picks

    def take(self, upgrade):
        key, p = upgrade.key, self.player
        self.level += 1
        self.taken[key] = self.count(key) + 1
        if key == "health":
            p.max_hp += 15
            p.hp += 15
        elif key == "armor":
            p.max_armor += 25
            p.armor += 25
        elif key == "speed":
            p.speed = type(p).speed * (1 + 0.05 * self.count(key))
        elif key == "medkits":
            p.max_medkits += 1
            p.medkits += 1
        elif key == "knife":
            p.knife.damage = Knife.damage * (1 + 0.4 * self.count(key))
        elif key == "repair":
            self.world.camp.repair(REPAIR)
        for gun in [p.pistol] + p.mains():
            self.tune_gun(gun)
        for spot in self.world.spots:
            if spot.defense:
                lost = spot.max_hp - spot.hp
                broken = spot.broken
                self.tune_defense(spot.defense)
                spot.hp = 0.0 if broken else spot.max_hp - lost

    # each of these starts from the class's own numbers, so running it again changes nothing
    def tune_gun(self, gun):
        cls = WEAPON_CLASSES[gun.key]
        gun.damage = cls.damage * (1 + 0.1 * self.count("damage"))
        gun.fire_delay = cls.fire_delay / (1 + 0.08 * self.count("rate"))
        gun.reload_time = cls.reload_time * 0.85 ** self.count("reload")
        gun.mag_size = round(cls.mag_size * (1 + 0.2 * self.count("magazine")))
        gun.pierce = cls.pierce + self.count("pierce")

    def tune_defense(self, defense):
        cls = type(defense)
        defense.damage = cls.damage * (1 + 0.1 * self.count("turrets"))
        defense.max_hp = cls.max_hp * (1 + 0.25 * self.count("sturdy"))


# ---------------------------------------------------------------- where they work
class LevelPlayer(world_module.Player):
    def __init__(self, world, x, y):
        super().__init__(world, x, y)
        self.upgrades = Upgrades(self)

    def give_weapon(self, key, state=None):
        old = super().give_weapon(key, state)
        self.upgrades.tune_gun(self.weapon)
        return old

    def hurt(self, amount):
        before = self.armor
        super().hurt(amount)
        if self.armor < before and self.upgrades.count("spikes"):
            near = [z for z in self.world.zombies if z.alive
                    and self.dist_to(z) < SPIKES_REACH + z.radius]
            if near:
                z = min(near, key=self.dist_to)
                z.take_damage(SPIKES, self.angle_to(z), 6.0, "spikes")


world_module.Player = LevelPlayer

_upgrade, _bandage = DefenseSpot.upgrade, BandagePickup.collect
_reach = CoinPickup.magnet_radius
_melee, _bullet = World.melee, World.spawn_bullet
_coins, _cost = World.add_coins, World.build_cost


def upgrade(self, silent=False):
    _upgrade(self, silent)
    self.world.player.upgrades.tune_defense(self.defense)
    self.hp = float(self.max_hp)


def collect_bandage(self, player):
    self.heal = BandagePickup.heal + 15 * player.upgrades.count("bandages")
    return _bandage(self, player)


def coin_reach(self):
    return _reach * (1 + 0.5 * self.world.player.upgrades.count("magnet"))


def melee(self, *args):
    before = self.stats["kills"]
    hit = _melee(self, *args)
    p, kills = self.player, self.stats["kills"] - before
    if kills and p.upgrades.count("drain") and p.alive_player:
        p.hp = min(p.max_hp, p.hp + DRAIN * kills)
    return hit


def spawn_bullet(self, x, y, angle, weapon, owner="player"):
    _bullet(self, x, y, angle, weapon, owner)
    if owner == "player" and self.player.upgrades.count("lucky") and random.random() < LUCKY:
        self.projectiles[-1].damage *= 2


def add_coins(self, amount):
    ups = self.player.upgrades
    ups.spare_coins += amount * 0.15 * ups.count("coins")
    extra = int(ups.spare_coins)
    ups.spare_coins -= extra
    _coins(self, amount + extra)


def build_cost(self, spot):
    return round(_cost(self, spot) * (1 - 0.1 * self.player.upgrades.count("builder")))


DefenseSpot.upgrade, BandagePickup.collect = upgrade, collect_bandage
CoinPickup.magnet_radius = property(coin_reach)
World.melee, World.spawn_bullet = melee, spawn_bullet
World.add_coins, World.build_cost = add_coins, build_cost


# ---------------------------------------------------------------- on screen
class LevelHUD(gameplay.HUD):
    """Your level, and a bar that fills up to the next one, under the XP."""

    xp_plate_h = 46

    def __init__(self, scene, world):
        super().__init__(scene, world)
        c, tags, y = self.canvas, scene.tags("hud"), C.SCREEN_H - 28
        self.level_text = Text(c, tags, 16, y, "", WHITE, 2)
        self.level_bar = Gauge(c, tags, 92, y + 3, 92, 8, "#5a9cf0", segments=0, trail=False)

    def render(self):
        super().render()
        ups = self.world.player.upgrades
        self.level_text.set("LVL %d" % ups.level)
        self.level_bar.set(ups.progress)


class LevelUpScene(Scene):
    """Three cards over the frozen game. There is no way out but to pick one."""

    transparent = True
    LOCK = 0.5                  # seconds before a card can be picked, so a stray shot doesn't
    W, H, GAP, Y = 250, 236, 24, 268

    def __init__(self, app, game):
        super().__init__(app)
        self.upgrades = game.world.player.upgrades

    def enter(self):
        self.audio.music.set_volume(self.audio.music_volume * 0.4)
        self.audio.sfx("sting_clear")
        self.image(0, 0, dim_image(150))
        cx, tags = C.SCREEN_W // 2, self.tags()
        Text(self.canvas, tags, cx, 158, "LEVEL %d" % (self.upgrades.level + 1), C.UI_GOLD, 6, "n",
             gradient=True)
        Text(self.canvas, tags, cx, 222, "CHOOSE AN UPGRADE", WHITE, 3, "n")
        self.offer = self.upgrades.offer()
        left = cx - (CHOICES * self.W + (CHOICES - 1) * self.GAP) // 2
        self.xs = [left + i * (self.W + self.GAP) for i in range(CHOICES)]
        self.icons = [up.icon().to_photo(3) for up in self.offer]
        for i, up in enumerate(self.offer):
            self.draw_card(self.xs[i], i, up)
        self.frame = self.image(0, 0, select_frame(self.W + 12, self.H + 12))
        Text(self.canvas, tags, cx, self.Y + self.H + 22, "CLICK A CARD, OR PRESS 1, 2 OR 3", DIM, 2, "n")
        self.index = 1
        self.point(1)

    def draw_card(self, x, i, up):
        c, tags, mid, y = self.canvas, self.tags(), x + self.W // 2, self.Y
        Panel(c, tags, x, y, self.W, self.H)
        Text(c, tags, x + 22, y + 18, str(i + 1), DIM, 2)
        self.image(mid, y + 54, self.icons[i], "center")
        Text(c, tags, mid, y + 92, up.name, BLUE if up.rare else C.UI_GOLD, 3, "n")
        Text(c, tags, mid, y + 122, up.gives, GREEN, 3, "n")
        for n, line in enumerate(wrap(up.about, 2, self.W - 36).split("\n")):
            Text(c, tags, mid, y + 156 + n * 18, line, WHITE, 2, "n")
        have = self.upgrades.count(up.key)
        note = "RARE" if up.rare else "HAVE %d OF %d" % (have, up.most) if up.most < 100 else ""
        Text(c, tags, mid, y + 204, note, BLUE if up.rare else DIM, 2, "n")

    def exit(self):
        self.audio.music.set_volume(self.audio.music_volume)
        super().exit()

    def point(self, i):
        if i != self.index:
            self.audio.sfx("menu_move")
        self.index = i
        self.canvas.coords(self.frame, self.xs[i] - 6, self.Y - 6)

    def update(self, dt):
        inp = self.input
        mx, my = inp.mouse
        over = next((i for i, x in enumerate(self.xs)
                     if x <= mx < x + self.W and self.Y <= my < self.Y + self.H), None)
        if over is not None and (inp.mouse_moved or inp.mouse_hit(1)):
            self.point(over)
        if inp.hit("left", "a"):
            self.point((self.index - 1) % CHOICES)
        if inp.hit("right", "d"):
            self.point((self.index + 1) % CHOICES)
        if self.time < self.LOCK:
            return
        for i in range(CHOICES):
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


class LevelGameplayScene(gameplay.GameplayScene):
    def update(self, dt):
        w = self.world
        if (w.player.upgrades.due and w.player.alive_player and self.ending is None
                and not self.shop and not (w.tunnel and w.tunnel.cutscene)):
            self.app.push(LevelUpScene(self.app, self))
            return
        super().update(dt)


gameplay.HUD = LevelHUD
gameplay.GameplayScene = LevelGameplayScene
