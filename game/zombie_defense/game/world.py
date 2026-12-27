"""The World owns every entity on a map and the rules that connect them."""
import math
import random

from .ambience import Ambience
from .camp import Camp
from .defenses import DefenseSpot
from .effects import EffectSystem
from .entity import LAYERS, angle_diff
from .pickups import (CoinPickup, AmmoPickup, BandagePickup, GrenadePickup, LootBoxPickup,
                      VestPickup, WeaponPickup)
from .player import Player
from .projectiles import Bullet, HomingOrb
from .tilemap import GameMap
from .tunnel import Tunnel
from .waves import WaveManager, ArcadeDirector, XP
from .zombies import ZOMBIE_CLASSES, RiotZombie

START_COINS = 100
BANDAGE_CHANCE = 0.03
GRENADE_CHANCE = 0.02          # every zombie; tough ones use their weapon-drop chance
DEATH_COIN_SHARE = 0.25         # share of your coins dropped when you go down
DEATH_COIN_TIME = 30.0          # seconds after respawning before they vanish
LOOT_CHANCE = 0.012             # loot box from an ordinary zombie
LOOT_CHANCE_TOUGH = 0.04        # from Bombers, Bloaters, Brutes and Riots (bosses: always)
VEST_CHANCE = 0.05              # body armor, only from the tough ones and bosses
TOUGH = ("bomber", "bloater", "beefy", "riot")
# arcade rewards: richer drops, and a loot box at your feet every XP_MILESTONE XP
ARCADE_COIN_MULT = 1.5
ARCADE_LOOT_MULT = 2.0
XP_MILESTONE = 2500
REPAIR_COST = 50                # fixing a damaged or broken defense
REPAIR_TIME = 2.0

# which guns a zombie can drop, by how tough it is
DROP_TABLE = {
    "boss": {"sniper": 3, "rifle": 3, "shotgun": 2, "smg": 1, "lmg": 1},     # LMG: rare
    "default": {"smg": 3, "shotgun": 3, "rifle": 2, "sniper": 1},
}


class World:
    def __init__(self, scene, mapdef, run=None, mode="campaign"):
        self.scene = scene
        self.app = scene.app
        self.canvas = scene.canvas
        self.assets = scene.app.assets
        self.audio = scene.app.audio
        self.input = scene.app.input
        self.tag = scene.tag
        self.mapdef = mapdef
        self.mode = mode                # "campaign" or "arcade"
        self.map = GameMap(mapdef)
        self.ox = self.oy = 0.0
        self.shake = 0.0
        self.shake_enabled = scene.app.settings["shake"]
        self.events = []
        self.markers = {}
        for layer in LAYERS:
            self.markers[layer] = self.canvas.create_line(0, 0, 0, 0, state="hidden",
                                                          tags=(self.tag,))
        self.bg = self.new_item("image", "ground", anchor="nw")
        self.canvas.itemconfigure(self.bg, image=self.assets.map_image(self.map))
        self.canvas.coords(self.bg, 0, 0)
        self._bg_pos = (0, 0)
        self.tunnel = Tunnel(self) if self.map.tunnel_route else None
        self.camp = Camp(self, self.map.camp_px[0], self.map.camp_px[1], mapdef.camp_hp)
        self.player = Player(self, self.camp.x, self.camp.y + 40)
        self.spots = [DefenseSpot(self, c, r, f) for c, r, f in self.map.spots]
        self.zombies = []
        self.projectiles = []
        self.enemy_projectiles = []
        self.orbs = []                  # Brood Queen orbs (they can be shot down)
        self.pickups = []
        self.effects = EffectSystem(self)
        self.ambience = Ambience(self)
        self.coins = START_COINS
        self.stats = {"kills": 0, "coins": 0, "shots": 0, "time": 0.0, "xp": 0}
        self.prompt = None              # (text, colour) shown at the bottom of the screen
        self.progress = None            # (fraction, label) shown above the player
        self.build_target = None
        self.build_progress = 0.0
        self.build_lock = False
        self.build_tick = 0.0
        start_wave = 1
        if run:
            self.load_run(run)
            start_wave = run.get("wave", 1)
        self.waves = ArcadeDirector(self) if mode == "arcade" else WaveManager(self, start_wave)
        if self.tunnel and mode != "arcade":
            opens = mapdef.tunnel["opens"]
            if start_wave > opens:
                self.tunnel.open_now()
            elif start_wave == opens:
                self.tunnel.schedule(3.5)        # saved just before it broke open

    # ------------------------------------------------------------ canvas
    def new_item(self, kind, layer, **kw):
        tags = (self.tag,)
        c = self.canvas
        if kind == "image":
            item = c.create_image(-200, -200, tags=tags, **kw)
        elif kind == "rect":
            kw.setdefault("outline", "")
            item = c.create_rectangle(-10, -10, -10, -10, tags=tags, **kw)
        elif kind == "oval":
            item = c.create_oval(-10, -10, -10, -10, tags=tags, **kw)
        else:
            item = c.create_line(-10, -10, -10, -10, tags=tags, **kw)
        c.tag_lower(item, self.markers[LAYERS[LAYERS.index(layer) + 1]])
        return item

    def add_shake(self, amount):
        if self.shake_enabled:
            self.shake = min(10.0, self.shake + amount)

    # ------------------------------------------------------------ spawning
    def spawn_zombie(self, kind, route, hp_mult=1.0, armored=False, dist=0.0):
        z = ZOMBIE_CLASSES[kind](self, route, hp_mult, armored, dist)
        self.zombies.append(z)
        return z

    def spawn_bullet(self, x, y, angle, weapon, owner="player"):
        self.stats["shots"] += 1
        width = 3 if weapon.key == "sniper" else 2
        self.projectiles.append(Bullet(self, x, y, angle, weapon.damage, weapon.bullet_speed,
                                       weapon.range, weapon.pierce, weapon.shield_mult,
                                       weapon.knockback, weapon.tracer, owner, width,
                                       weapon.armor_piercing))

    def spawn_enemy_projectile(self, proj):
        self.enemy_projectiles.append(proj)

    def spawn_orb(self, x, y, angle):
        self.orbs.append(HomingOrb(self, x, y, angle))

    def add_coins(self, amount):
        self.coins += amount
        self.stats["coins"] += amount

    xp_mult = 1.0               # what a kill is worth right now, next to normal

    def add_xp(self, z):
        """Arcade XP: given straight away on a kill. Tougher zombies are worth more,
        armor adds half again, and every difficulty level adds 10%."""
        xp = XP.get(z.kind, 10) * (1.5 if z.armored else 1.0) * (1.0 + 0.1 * (self.waves.level - 1))
        xp *= self.xp_mult
        xp = int(round(xp))
        before = self.stats["xp"]
        self.stats["xp"] += xp
        if xp >= 50:
            self.effects.text(z.x - 20, z.y - 34, "+%d XP" % xp, (150, 190, 255), 0.9)
        if self.stats["xp"] // XP_MILESTONE > before // XP_MILESTONE:
            self.xp_milestone(self.stats["xp"] // XP_MILESTONE * XP_MILESTONE)

    def xp_milestone(self, mark):
        """Every few thousand XP: a loot box drops at your feet."""
        p = self.player
        box = LootBoxPickup(self, p.x, p.y)
        box.vx = box.vy = 0.0
        self.pickups.append(box)
        self.audio.sfx("weapon_pickup")
        self.effects.sparks(p.x, p.y, 16, "#e0a0ff")
        self.effects.text(p.x - 60, p.y - 48, "%d XP! LOOT BOX" % mark, (200, 170, 255), 1.6)

    def drop_coins(self, x, y, amount, life=None, recovered=False):
        while amount >= 25:
            self.pickups.append(CoinPickup(self, x, y, 25, life, recovered))
            amount -= 25
        while amount >= 5:
            self.pickups.append(CoinPickup(self, x, y, 5, life, recovered))
            amount -= 5

    def drop_death_coins(self, x, y):
        """Dying costs a quarter of your coins, dropped where you fell. You have
        about 30 seconds after respawning to run back and grab them."""
        amount = int(self.coins * DEATH_COIN_SHARE / 5) * 5
        if amount > 0:
            self.coins -= amount
            self.drop_coins(x, y, amount, life=Player.respawn_time + DEATH_COIN_TIME, recovered=True)
        return amount

    # ------------------------------------------------------------ combat rules
    def explode(self, x, y, radius, damage, hurt_player=False, source=None, visual=True):
        if visual:
            name = "bigboom" if radius > 60 else "explosion"
            self.effects.anim(x, y, name, 5, fps=14)
            self.audio.sfx("explosion")
            self.add_shake(6)
        for z in list(self.zombies):
            if not z.alive or z is source:
                continue
            d = math.hypot(z.x - x, z.y - y)
            if d < radius + z.radius:
                falloff = 1.0 - 0.5 * min(1.0, d / radius)
                z.take_damage(damage * falloff, math.atan2(z.y - y, z.x - x), 8.0, "explosion")
        p = self.player
        if hurt_player and p.alive_player:
            d = math.hypot(p.x - x, p.y - y)
            if d < radius + p.radius:
                p.hurt(damage * 0.6 * (1.0 - 0.5 * min(1.0, d / radius)))

    def melee(self, x, y, angle, reach, arc, damage):
        hit = False
        for z in list(self.zombies):
            if not z.alive:
                continue
            d = math.hypot(z.x - x, z.y - y)
            if d - z.radius > reach:
                continue
            to_z = math.atan2(z.y - y, z.x - x)
            if d > z.radius and abs(angle_diff(to_z, angle)) > arc:
                continue
            hit = True
            if isinstance(z, RiotZombie) and z.facing_threat(to_z + math.pi):
                z.hit_shield(damage * 0.5)
            else:
                z.take_damage(damage, angle, 10.0, "melee")
        return hit

    def on_zombie_killed(self, z):
        self.stats["kills"] += 1
        if self.mode == "arcade":
            self.add_xp(z)
        self.audio.sfx(z.death_sound)
        # a white flash, the body tipping over backwards, then the corpse it leaves
        a, f = self.assets, z.facing
        frames = [a.rot("zflash_" + z.kind, f), a.rot("zdie_%s_1" % z.kind, f),
                  a.rot("zdie_%s_2" % z.kind, f)]
        self.effects.fall(z.x, z.y, frames, 11, a.rot("corpse_" + z.kind, f), 8.0)
        self.effects.blood(z.x, z.y, None, 8, z.blood)
        if random.random() >= z.no_coin_chance:
            lo, hi = z.coins
            amount = random.randrange(lo, hi + 1, 5) if hi > lo else lo
            mult = self.mapdef.coin_mult * (1.5 if z.armored else 1.0)
            if self.mode == "arcade":
                mult *= ARCADE_COIN_MULT
            amount = int(round(amount * mult / 5.0)) * 5
            self.drop_coins(z.x, z.y, amount)
        if random.random() < z.ammo_drop:
            if self.mode == "arcade":
                self.drop_coins(z.x, z.y, 10)       # no ammo needed in arcade: coins instead
            else:
                self.pickups.append(AmmoPickup(self, z.x, z.y))
        if random.random() < max(z.weapon_drop, GRENADE_CHANCE):
            self.pickups.append(GrenadePickup(self, z.x, z.y))
        for _ in range(2 if z.is_boss else int(random.random() < BANDAGE_CHANCE)):
            self.pickups.append(BandagePickup(self, z.x, z.y))
        if (z.is_boss or z.kind in TOUGH) and random.random() < VEST_CHANCE:
            self.pickups.append(VestPickup(self, z.x, z.y))
        loot = 1.0 if z.is_boss else (LOOT_CHANCE_TOUGH if z.kind in TOUGH else LOOT_CHANCE)
        if self.mode == "arcade":
            loot *= ARCADE_LOOT_MULT
        if random.random() < loot:
            self.pickups.append(LootBoxPickup(self, z.x, z.y))
        if random.random() < z.weapon_drop:
            table = DROP_TABLE["boss" if z.is_boss else "default"]
            key = random.choices(list(table), list(table.values()))[0]
            self.pickups.append(WeaponPickup(self, z.x, z.y, key))
        self.events.append(("kill", z.kind))

    # ------------------------------------------------------------ interaction
    def build_cost(self, spot):
        """What holding E on this pad costs: a repair if it is damaged, else the next phase."""
        return REPAIR_COST if spot.damaged else spot.next_phase().cost

    def work_time(self, spot):
        """How many seconds of holding E that takes."""
        return REPAIR_TIME if spot.damaged else spot.build_time()

    def nearest_spot(self):
        p = self.player
        best, best_d = None, None
        for s in self.spots:
            d = math.hypot(s.x - p.x, s.y - p.y)
            if d < s.interact_radius and (best_d is None or d < best_d):
                best, best_d = s, d
        return best

    def update_interaction(self, dt):
        p = self.player
        inp = self.input
        self.prompt = None
        self.progress = None
        if not inp.held("e"):
            self.build_lock = False
        for s in self.spots:
            s.highlight = False
        if not p.alive_player or p.controls_locked:
            self.build_target = None
            return
        for pk in self.pickups:
            if isinstance(pk, WeaponPickup) and pk.alive and \
                    math.hypot(pk.x - p.x, pk.y - p.y) < pk.collect_radius:
                self.prompt = ("PRESS E: TAKE %s" % pk.name, (255, 230, 120))
                if inp.hit("e"):
                    pk.take(p)
                    self.build_lock = True
                return
        spot = self.nearest_spot()
        if spot is not None:
            spot.highlight = True
            phase = spot.next_phase()
            repair = spot.damaged
            if phase is None and not repair:
                self.prompt = ("%s - FULLY UPGRADED" % spot.defense.name, (170, 180, 200))
                self.build_target = None
                return
            # a damaged defense must be repaired before it can be upgraded
            cost = self.build_cost(spot)
            afford = self.coins >= cost
            if repair:
                verb = "REPAIR" if spot.broken else "REPAIR DAMAGED"
                text, label = "HOLD E: %s %s   $%d" % (verb, spot.defense.name, cost), "REPAIR"
            else:
                verb = "BUILD" if spot.level == 0 else "UPGRADE TO"
                text, label = "HOLD E: %s %s   $%d" % (verb, phase.name, cost), phase.name
            self.prompt = (text, (255, 220, 90) if afford else (240, 80, 70))
            if inp.held("e") and afford and not self.build_lock:
                if self.build_target is not spot:
                    self.build_target, self.build_progress = spot, 0.0
                self.build_progress += dt
                self.build_tick -= dt
                if self.build_tick <= 0:
                    self.build_tick = 0.22
                    self.audio.sfx("build_tick")
                frac = self.build_progress / self.work_time(spot)
                self.progress = (frac, label)
                if frac >= 1.0:
                    self.coins -= cost
                    if repair:
                        spot.repair()
                    else:
                        spot.upgrade()
                    self.build_target = None
                    self.build_lock = True
            else:
                self.build_target = None
                if inp.hit("e") and not afford:
                    self.audio.sfx("denied")
                    self.prompt = ("NOT ENOUGH COINS - NEED $%d" % cost, (240, 80, 70))
            return
        self.build_target = None
        if self.camp.contains(p):
            state = self.camp.resupply_state
            if state == "loading":
                self.progress = (self.camp.progress, "RESUPPLY")
            hint = "B: SHOP"
            if state == "full":
                hint = "AMMO FULL   B: SHOP"
            self.prompt = (hint, (150, 230, 120))

    # ------------------------------------------------------------ loop
    def update(self, dt):
        if self.tunnel and self.tunnel.cutscene:
            # the tunnel is breaking open: everything holds still while it plays
            self.prompt = self.progress = None
            self.tunnel.update_cutscene(dt)
            self.ambience.update(dt)
            self.effects.update(dt)
            self.update_shake(dt)
            return
        self.stats["time"] += dt
        if self.tunnel:
            self.tunnel.update(dt)
        self.player.update(dt)
        self.update_interaction(dt)
        self.waves.update(dt)
        for z in self.zombies:
            if z.alive:
                z.update(dt)
        for s in self.spots:
            s.update(dt)
        for group in (self.projectiles, self.enemy_projectiles, self.orbs, self.pickups):
            for e in group:
                if e.alive:
                    e.update(dt)
        self.camp.update(dt)
        self.ambience.update(dt)
        self.effects.update(dt)
        self.zombies = [z for z in self.zombies if z.alive]
        self.projectiles = [e for e in self.projectiles if e.alive]
        self.enemy_projectiles = [e for e in self.enemy_projectiles if e.alive]
        self.orbs = [e for e in self.orbs if e.alive]
        self.pickups = [e for e in self.pickups if e.alive]
        self.update_shake(dt)

    def update_shake(self, dt):
        if self.shake > 0:
            self.shake = max(0.0, self.shake - 30 * dt)
            self.ox = random.uniform(-self.shake, self.shake)
            self.oy = random.uniform(-self.shake, self.shake)
        else:
            self.ox = self.oy = 0.0

    def render(self):
        pos = (int(self.ox), int(self.oy))
        if pos != self._bg_pos:
            self._bg_pos = pos
            self.canvas.coords(self.bg, pos[0], pos[1])
        self.camp.render()
        if self.tunnel:
            self.tunnel.render()
        for s in self.spots:
            s.render()
        for group in (self.pickups, self.zombies, self.projectiles, self.enemy_projectiles,
                      self.orbs):
            for e in group:
                e.render()
        self.player.render()
        self.effects.render()
        self.ambience.render()

    # ------------------------------------------------------------ saving
    def to_run(self):
        return {"map": self.mapdef.index, "wave": self.waves.wave, "coins": self.coins,
                "camp_hp": self.camp.hp, "player": self.player.to_dict(),
                "spots": [{"at": [s.col, s.row], "level": s.level, "hp": s.hp}
                          for s in self.spots],
                "stats": dict(self.stats)}

    def load_run(self, run):
        self.coins = run.get("coins", START_COINS)
        self.camp.hp = run.get("camp_hp", self.camp.max_hp)
        self.player.load(run.get("player", {}))
        by_pos = {(s.col, s.row): s for s in self.spots}
        for i, entry in enumerate(run.get("spots", [])):
            if isinstance(entry, dict):
                spot = by_pos.get(tuple(entry.get("at", ())))
                level, hp = entry.get("level", 0), entry.get("hp")
            else:                       # older saves: a plain list of levels
                spot = self.spots[i] if i < len(self.spots) else None
                level, hp = entry, None
            if spot is None:
                continue                # that pad no longer exists on this map
            for _ in range(level):
                spot.upgrade(silent=True)
            if hp is not None and spot.level:
                spot.hp = max(0.0, min(spot.max_hp, hp))
        self.stats.update(run.get("stats", {}))
