"""Guns and the knife. Each gun is a Weapon subclass that only sets its stats
(and overrides behaviour where it differs, e.g. shotgun pellets)."""
import math
import random


class Weapon:
    key = ""
    name = ""
    mag_size = 10
    reserve_max = 0             # None means unlimited reserve ammo
    damage = 10
    fire_delay = 0.2            # seconds between shots
    automatic = False           # hold the trigger to keep firing
    reload_time = 1.5
    range = 300                 # pixels a bullet travels
    bullet_speed = 900
    spread = 2.0                # degrees of random aim error
    moving_spread = 0.0         # extra spread while walking
    move_mult = 1.0             # your walking speed while this gun is in your hands
    pellets = 1
    pierce = 1                  # zombies one bullet can pass through
    shield_mult = 0.5           # share of the damage a riot shield takes
    armor_piercing = False      # skips armor and hits health directly
    knockback = 3.0
    shake = 1.0
    price = 0
    tier = 1                    # rarity for drops
    sound = "pistol"
    reload_sound = "reload_mag"
    tracer = "#fff2a0"
    description = ""

    def __init__(self, mag=None, reserve=None):
        self.mag = self.mag_size if mag is None else mag
        if self.reserve_max is None:
            self.reserve = None
        else:
            self.reserve = self.reserve_max if reserve is None else reserve
        self.cooldown = 0.0
        self.reload_left = 0.0
        self.unlimited = False      # arcade: spare ammo never runs out (you still reload)

    # ------------------------------------------------------------ state
    @property
    def infinite(self):
        return self.reserve_max is None or self.unlimited

    @property
    def reloading(self):
        return self.reload_left > 0

    @property
    def reload_progress(self):
        return 1.0 - self.reload_left / self.reload_time if self.reloading else 0.0

    def needs_ammo(self):
        return not self.infinite and self.reserve < self.reserve_max

    def has_any_ammo(self):
        return self.mag > 0 or self.infinite or self.reserve > 0

    def add_ammo(self, rounds):
        if not self.infinite:
            self.reserve = min(self.reserve_max, self.reserve + rounds)

    def refill(self):
        if not self.infinite:
            self.reserve = self.reserve_max

    def to_dict(self):
        return {"key": self.key, "mag": self.mag, "reserve": self.reserve}

    # ------------------------------------------------------------ actions
    def update(self, dt):
        self.cooldown = max(0.0, self.cooldown - dt)
        if self.reload_left > 0:
            self.reload_left -= dt
            if self.reload_left <= 0:
                self.reload_left = 0.0
                self.finish_reload()

    def start_reload(self, world=None):
        if self.reloading or self.mag >= self.mag_size:
            return False
        if not self.infinite and self.reserve <= 0:
            return False
        self.reload_left = self.reload_time
        if world:
            world.audio.sfx(self.reload_sound)
        return True

    def finish_reload(self):
        need = self.mag_size - self.mag
        if self.infinite:
            self.mag = self.mag_size
        else:
            take = min(need, self.reserve)
            self.mag += take
            self.reserve -= take

    def cancel_reload(self):
        self.reload_left = 0.0

    def pull(self, shooter, pressed, held):
        """Trigger input. Returns True if a shot was fired."""
        if self.reloading or self.cooldown > 0:
            return False
        if not (pressed or (held and self.automatic)):
            return False
        if self.mag <= 0:
            if pressed:
                if not self.start_reload(shooter.world):
                    shooter.world.audio.sfx("dry_fire")
            return False
        self.mag -= 1
        self.cooldown = self.fire_delay
        self.fire(shooter)
        if self.mag == 0:
            self.start_reload(shooter.world)
        return True

    def current_spread(self, shooter):
        extra = self.moving_spread if getattr(shooter, "moving", False) else 0.0
        return math.radians(self.spread + extra)

    def fire(self, shooter):
        world = shooter.world
        angle = shooter.aim
        tip_x = shooter.x + math.cos(angle) * 22
        tip_y = shooter.y + math.sin(angle) * 22
        shooter.recoil = 0.06                   # the sprite kicks back a little
        spread = self.current_spread(shooter)
        for _ in range(self.pellets):
            a = angle + random.uniform(-spread, spread)
            world.spawn_bullet(tip_x, tip_y, a, self, owner="player")
        world.effects.anim(tip_x, tip_y, "muzzle", 2, fps=30)
        world.audio.sfx(self.sound)
        world.add_shake(self.shake)
        # ejected shell casing
        side = angle + math.pi / 2
        world.effects.particle(shooter.x, shooter.y, math.cos(side) * 90, math.sin(side) * 90,
                               "#d8b040", 0.35, 2, 5.0)


class Pistol(Weapon):
    key, name = "pistol", "PISTOL"
    mag_size, reserve_max = 15, None
    damage, fire_delay, automatic = 11, 0.18, False
    reload_time, range, bullet_speed, spread = 1.1, 290, 900, 2.5
    sound, reload_sound = "pistol", "reload_pistol"
    description = "SEMI-AUTO. 15 ROUND MAG. UNLIMITED AMMO."


class SMG(Weapon):
    key, name = "smg", "SMG"
    mag_size, reserve_max = 40, 160
    damage, fire_delay, automatic = 9, 0.065, True
    reload_time, range, bullet_speed, spread, moving_spread = 1.6, 330, 950, 5.0, 6.0
    knockback, shake = 1.5, 0.6
    price, tier = 250, 1
    sound, reload_sound = "smg", "reload_mag"
    description = "FULL AUTO. VERY FAST FIRE. LESS ACCURATE ON THE MOVE."


class Shotgun(Weapon):
    key, name = "shotgun", "SHOTGUN"
    mag_size, reserve_max = 5, 30
    damage, fire_delay, automatic = 11, 0.42, False
    reload_time, range, bullet_speed, spread = 2.3, 210, 850, 11.0
    pellets, knockback, shake = 8, 6.0, 4.0
    shield_mult = 0.4               # 8 pellets x 11 x 0.4 = 35 a blast: about 9 to break a shield
    price, tier = 400, 2
    sound, reload_sound = "shotgun", "reload_shotgun"
    tracer = "#ffd080"
    description = "SEMI-AUTO. 8 PELLETS. DEVASTATING UP CLOSE."


class AssaultRifle(Weapon):
    key, name = "rifle", "ASSAULT RIFLE"
    mag_size, reserve_max = 30, 90
    damage, fire_delay, automatic = 20, 0.1, True
    reload_time, range, bullet_speed, spread = 1.8, 470, 1100, 2.5
    knockback, shake = 3.0, 1.2
    price, tier = 600, 2
    sound, reload_sound = "rifle", "reload_mag"
    description = "FULL AUTO. GOOD DAMAGE AND RANGE."


class SniperRifle(Weapon):
    key, name = "sniper", "SNIPER RIFLE"
    mag_size, reserve_max = 5, 25
    damage, fire_delay, automatic = 160, 1.1, False
    reload_time, range, bullet_speed, spread = 2.8, 950, 1700, 0.3
    pierce, knockback, shake = 3, 10.0, 5.0
    shield_mult = 2.0               # 160 x 2 = 320 per shot: one shot breaks a 300 shield
    armor_piercing = True
    price, tier = 900, 3
    sound, reload_sound = "sniper", "reload_bolt"
    tracer = "#ffffff"
    description = "ARMOR-PIERCING. PIERCES 3 ZOMBIES. 1 SHOT BREAKS A SHIELD."


class LMG(Weapon):
    """The heavy hitter: more damage and a faster rate than the assault rifle and a
    50-round belt, but it sprays wide on the move and takes ages to reload."""

    key, name = "lmg", "LMG"
    mag_size, reserve_max = 50, 150
    damage, fire_delay, automatic = 24, 0.075, True
    reload_time, range, bullet_speed, spread, moving_spread = 3.5, 470, 1100, 3.0, 7.0
    knockback, shake = 3.5, 1.4
    move_mult = 0.9                 # heavy: 10% slower while you hold it
    price, tier = 1500, 3
    sound, reload_sound = "lmg", "reload_lmg"
    tracer = "#ffd860"
    description = "HEAVY: MOVE 10% SLOWER. SPRAYS WIDE ON THE MOVE."


WEAPON_CLASSES = {cls.key: cls for cls in (Pistol, SMG, Shotgun, AssaultRifle, SniperRifle, LMG)}
MAIN_WEAPONS = ["smg", "shotgun", "rifle", "sniper", "lmg"]


def make_weapon(key, state=None):
    cls = WEAPON_CLASSES[key]
    if state:
        return cls(state.get("mag"), state.get("reserve"))
    return cls()


class Knife:
    """Always-available melee attack."""

    damage = 55
    reach = 48
    arc = math.radians(55)
    cooldown_time = 0.45

    def __init__(self):
        self.cooldown = 0.0
        self.swing_t = 0.0

    def update(self, dt):
        self.cooldown = max(0.0, self.cooldown - dt)

    def swing(self, shooter):
        if self.cooldown > 0:
            return False
        self.cooldown = self.cooldown_time
        world = shooter.world
        world.audio.sfx("knife")
        hit = world.melee(shooter.x, shooter.y, shooter.aim, self.reach, self.arc, self.damage)
        frames = [world.assets.rot("slash_%d" % i, shooter.aim) for i in range(3)]
        world.effects.anim_frames(shooter.x + math.cos(shooter.aim) * 4,
                                  shooter.y + math.sin(shooter.aim) * 4, frames, fps=20)
        if hit:
            world.audio.sfx("knife_hit")
        return True
