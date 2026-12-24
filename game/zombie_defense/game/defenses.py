"""Defense spots beside the road and the four upgrade phases.

Spot (empty pad) -> Claymore -> Shotgun trap -> Pistol turret -> Rifle turret.
Traps cover the road tile the spot faces; turrets track zombies in range.
"""
import math
import random

from .. import config as C
from .entity import Entity, SpriteItem, angle_diff
from .projectiles import Bullet

FACING = {"r": (1, 0), "l": (-1, 0), "d": (0, 1), "u": (0, -1)}


class Defense:
    """One phase installed on a spot."""

    name = ""
    cost = 0
    level = 0
    max_hp = 100                # heavy zombies and spitters wear it down
    reach = 0.0
    description = ""

    def __init__(self, spot):
        self.spot = spot
        self.world = spot.world

    def update(self, dt):
        pass

    def render(self):
        pass

    def render_broken(self):
        """Drawn dark and faded until it is repaired."""

    def remove(self):
        pass

    def zombies_on_trigger(self):
        tx, ty = self.spot.tx, self.spot.ty
        return [z for z in self.world.zombies
                if z.alive and z.triggers_traps and abs(z.x - tx) < 22 and abs(z.y - ty) < 22]


class RearmBar:
    """A small bar under a trap that fills while it re-arms or reloads."""

    WIDTH = 26

    def __init__(self, world):
        self.world = world
        self.back = world.new_item("rect", "overlay", fill="#202020")
        self.fill = world.new_item("rect", "overlay", fill="#f0c040")
        self.hide()

    def show(self, spot, frac):
        c, w = self.world.canvas, self.WIDTH
        x, y = spot.x - w / 2 + self.world.ox, spot.y + 14 + self.world.oy
        c.coords(self.back, x - 1, y - 1, x + w + 1, y + 4)
        c.coords(self.fill, x, y, x + w * max(0.0, min(1.0, frac)), y + 3)

    def hide(self):
        for item in (self.back, self.fill):
            self.world.canvas.coords(item, -10, -10, -10, -10)

    def remove(self):
        self.world.canvas.delete(self.back)
        self.world.canvas.delete(self.fill)


class Claymore(Defense):
    name, cost, level = "CLAYMORE", 60, 1
    max_hp = 140
    reach = 58.0
    damage = 70
    cooldown_time = 6.0
    description = "EXPLODES WHEN A ZOMBIE STEPS ON THE ROAD IN FRONT. 6S TO RE-ARM."

    def __init__(self, spot):
        super().__init__(spot)
        self.cooldown = 0.0
        self.sprite = SpriteItem(self.world, "defense")
        self.bar = RearmBar(self.world)

    def update(self, dt):
        if self.cooldown > 0:
            self.cooldown = max(0.0, self.cooldown - dt)
            if self.cooldown <= 0:                   # armed again: a little click and glint
                s = self.spot
                self.world.effects.sparks(s.x, s.y, 4, "#fff0a0")
                self.world.audio.sfx("build_tick")
            return
        if self.zombies_on_trigger():
            self.cooldown = self.cooldown_time
            s = self.spot
            self.world.explode(s.tx, s.ty, self.reach, self.damage, hurt_player=False)

    def render(self):
        s = self.spot
        if self.cooldown > 0:
            # stays on the pad greyed out, with a bar filling until it is live again
            self.sprite.set(self.world.assets.img("claymore_dim_" + s.facing), s.x, s.y)
            self.bar.show(s, 1.0 - self.cooldown / self.cooldown_time)
        else:
            self.sprite.set(self.world.assets.img("claymore_" + s.facing), s.x, s.y)
            self.bar.hide()

    def render_broken(self):
        s = self.spot
        self.sprite.set(self.world.assets.img("claymore_dim_" + s.facing), s.x, s.y)
        self.bar.hide()

    def remove(self):
        self.sprite.delete()
        self.bar.remove()


class ShotgunTrap(Defense):
    name, cost, level = "SHOTGUN TRAP", 150, 2
    max_hp = 200
    reach = 52.0
    damage = 50
    shot_delay = 0.8
    reload_time = 4.0
    description = "FIRES TWICE AT ZOMBIES ON THE ROAD, THEN RELOADS ITSELF."

    def __init__(self, spot):
        super().__init__(spot)
        self.charges = 2
        self.shot_cd = 0.0
        self.reload_left = 0.0
        self.sprite = SpriteItem(self.world, "defense")
        self.bar = RearmBar(self.world)

    def update(self, dt):
        self.shot_cd = max(0.0, self.shot_cd - dt)
        if self.reload_left > 0:
            self.reload_left -= dt
            if self.reload_left <= 0:
                self.charges = 2
                self.world.audio.sfx("reload_shotgun")
            return
        if self.charges > 0 and self.shot_cd <= 0 and self.zombies_on_trigger():
            self.fire()

    def fire(self):
        s = self.spot
        self.charges -= 1
        self.shot_cd = self.shot_delay
        for z in list(self.world.zombies):
            if z.alive and math.hypot(z.x - s.tx, z.y - s.ty) < self.reach + z.radius:
                z.take_damage(self.damage, math.atan2(s.fy, s.fx), 6.0, kind="trap")
        mx, my = s.x + s.fx * 14, s.y + s.fy * 14
        self.world.effects.anim(mx, my, "muzzle", 2, fps=25)
        for _ in range(8):
            a = math.atan2(s.fy, s.fx) + random.uniform(-0.5, 0.5)
            sp = random.uniform(250, 420)
            self.world.effects.particle(mx, my, math.cos(a) * sp, math.sin(a) * sp, "#ffe0a0",
                                        0.15, 2, 3.0)
        self.world.audio.sfx("trap_shot")
        if self.charges == 0:
            self.reload_left = self.reload_time

    def render(self):
        self.sprite.set(self.world.assets.img("strap_%s_%d" % (self.spot.facing, self.charges)),
                        self.spot.x, self.spot.y)
        if self.reload_left > 0:
            self.bar.show(self.spot, 1.0 - self.reload_left / self.reload_time)
        else:
            self.bar.hide()

    def render_broken(self):
        s = self.spot
        self.sprite.set(self.world.assets.img("strap_dim_" + s.facing), s.x, s.y)
        self.bar.hide()

    def remove(self):
        self.sprite.delete()
        self.bar.remove()


class Turret(Defense):
    name, cost, level = "PISTOL TURRET", 280, 3
    max_hp = 240
    reach = 150.0
    damage = 9
    fire_delay = 0.35
    mag_size = 15
    reload_time = 3.0
    turn_speed = 7.0
    sound = "turret_pistol"
    description = "TRACKS ZOMBIES IN SHORT RANGE. 15 SHOTS, THEN RELOADS."

    def __init__(self, spot):
        super().__init__(spot)
        self.aim = math.atan2(spot.fy, spot.fx)
        self.ammo = self.mag_size
        self.cd = 0.0
        self.reload_left = 0.0
        self.base = SpriteItem(self.world, "defense")
        self.head = SpriteItem(self.world, "actor")
        self.bar = self.world.new_item("rect", "overlay", fill="#e0c030", outline="")
        self.sight = {}             # (x, y) in 4 px steps -> can it see that spot past the walls?

    def can_see(self, z):
        """Is there no cover wall in the way? Walls never move, so each answer is kept."""
        key = (int(z.x) // 4, int(z.y) // 4)
        if key not in self.sight:
            s = self.spot
            self.sight[key] = self.world.map.wall_hit(s.x, s.y, key[0] * 4 + 2, key[1] * 4 + 2) is None
        return self.sight[key]

    def pick_target(self):
        s = self.spot
        best, best_progress = None, -1.0
        r2 = self.reach * self.reach
        for z in self.world.zombies:
            if not z.alive:
                continue
            dx, dy = z.x - s.x, z.y - s.y
            if dx * dx + dy * dy <= r2:
                progress = z.dist / max(1.0, z.route.length)
                if progress > best_progress and self.can_see(z):
                    best, best_progress = z, progress
        return best

    def update(self, dt):
        self.cd = max(0.0, self.cd - dt)
        if self.reload_left > 0:
            self.reload_left -= dt
            if self.reload_left <= 0:
                self.ammo = self.mag_size
            return
        target = self.pick_target()
        if target is None:
            return
        s = self.spot
        want = math.atan2(target.y - s.y, target.x - s.x)
        diff = angle_diff(want, self.aim)
        step = self.turn_speed * dt
        self.aim += max(-step, min(step, diff))
        if abs(diff) < 0.25 and self.cd <= 0:
            self.fire(math.hypot(target.x - s.x, target.y - s.y))

    def fire(self, target_dist):
        s = self.spot
        tip_x = s.x + math.cos(self.aim) * 18
        tip_y = s.y + math.sin(self.aim) * 18
        a = self.aim + random.uniform(-0.05, 0.05)
        reach = max(1.0, target_dist - 18)
        if self.world.map.wall_hit(tip_x, tip_y, tip_x + math.cos(a) * reach,
                                   tip_y + math.sin(a) * reach) is not None:
            return                  # still turning, or a wall corner is in the way: save the shot
        self.cd = self.fire_delay
        self.ammo -= 1
        self.world.projectiles.append(Bullet(self.world, tip_x, tip_y, a, self.damage, 1000,
                                             self.reach + 40, 1, 0.5, 2.0, "#ffe890", "turret"))
        self.world.effects.anim(tip_x, tip_y, "muzzle", 2, fps=30)
        self.world.audio.sfx(self.sound)
        if self.ammo <= 0:
            self.reload_left = self.reload_time

    def render(self):
        s = self.spot
        a = self.world.assets
        self.base.set(a.img("tbase_%d" % self.level), s.x, s.y)
        self.head.set(a.rot("thead_%d" % self.level, self.aim), s.x, s.y)
        x, y = s.x + self.world.ox - 14, s.y + self.world.oy + 16
        if self.reload_left > 0:
            frac = 1 - self.reload_left / self.reload_time
            self.world.canvas.coords(self.bar, x, y, x + 28 * frac, y + 3)
        else:
            frac = self.ammo / self.mag_size
            self.world.canvas.coords(self.bar, x, y, x + 28 * frac, y + 2)

    def render_broken(self):
        s = self.spot
        a = self.world.assets
        self.base.set(a.img("tbase_dim_%d" % self.level), s.x, s.y)
        self.head.set(a.rot("thead_dim_%d" % self.level, self.aim), s.x, s.y)
        self.world.canvas.coords(self.bar, -10, -10, -10, -10)

    def remove(self):
        self.base.delete()
        self.head.delete()
        self.world.canvas.delete(self.bar)


class RifleTurret(Turret):
    name, cost, level = "RIFLE TURRET", 450, 4
    max_hp = 320
    reach = 230.0
    damage = 14
    fire_delay = 0.12
    mag_size = 30
    reload_time = 3.0
    turn_speed = 9.0
    sound = "turret_rifle"
    description = "FAST, LONGER-RANGE TURRET. 30 SHOTS, THEN RELOADS."


class LMGTurret(Turret):
    name, cost, level = "LMG TURRET", 900, 5
    max_hp = 400
    reach = 250.0
    damage = 16
    fire_delay = 0.07
    mag_size = 60
    reload_time = 4.0
    turn_speed = 10.0
    sound = "turret_lmg"
    description = "BELT-FED. 250 PX REACH. 60 SHOTS, THEN A LONG RELOAD."


PHASES = [Claymore, ShotgunTrap, Turret, RifleTurret, LMGTurret]


class DefenseSpot(Entity):
    """A pad beside the road where a defense can be built and upgraded."""

    radius = 16.0
    interact_radius = 34.0

    def __init__(self, world, col, row, facing, level=0):
        x, y = (col + 0.5) * C.TILE, (row + 0.5) * C.TILE
        super().__init__(world, x, y)
        self.col, self.row = col, row
        self.facing = facing
        self.fx, self.fy = FACING[facing]
        self.tx, self.ty = x + self.fx * C.TILE, y + self.fy * C.TILE
        self.level = 0
        self.defense = None
        self.hp = 0.0
        self.highlight = False
        self.hit_sound_cd = 0.0
        self.smoke_t = 0.0
        self.pad = SpriteItem(world, "ground")
        self.hp_bar = None
        for _ in range(level):
            self.upgrade(silent=True)

    def next_phase(self):
        return PHASES[self.level] if self.level < len(PHASES) else None

    def build_time(self):
        return 1.6 + 0.5 * self.level

    # ------------------------------------------------------------ health
    @property
    def max_hp(self):
        return self.defense.max_hp if self.defense else 0

    @property
    def damaged(self):
        return self.defense is not None and self.hp < self.max_hp

    @property
    def broken(self):
        return self.defense is not None and self.hp <= 0

    def damage(self, amount):
        if self.defense is None or self.broken:
            return
        w = self.world
        self.hp = max(0.0, self.hp - amount)
        w.effects.sparks(self.x, self.y, 3, "#d0c8b0")
        if self.hit_sound_cd <= 0:
            self.hit_sound_cd = 0.25
            w.audio.sfx("defense_hit")
        if self.hp <= 0:
            w.audio.sfx("defense_break")
            w.effects.sparks(self.x, self.y, 14, "#c0c0c0")
            w.effects.text(self.x - 34, self.y - 36, "BROKEN!", (240, 80, 70), 1.2)
            w.add_shake(2)
            w.events.append(("defense_broken", self))

    def repair(self):
        self.hp = self.max_hp
        self.world.audio.sfx("build_done")
        self.world.effects.sparks(self.x, self.y, 12, "#a0f0a0")
        self.world.effects.text(self.x - 40, self.y - 36, "REPAIRED", (150, 230, 120), 1.2)

    def upgrade(self, silent=False):
        phase = self.next_phase()
        if phase is None:
            return
        if self.defense:
            self.defense.remove()
        self.level += 1
        self.defense = phase(self)
        self.hp = float(phase.max_hp)
        if not silent:
            self.world.audio.sfx("build_done")
            self.world.effects.sparks(self.x, self.y, 12, "#fff0a0")
            self.world.effects.text(self.x - 50, self.y - 36, phase.name, (255, 230, 120), 1.2)

    def update(self, dt):
        self.hit_sound_cd = max(0.0, self.hit_sound_cd - dt)
        if not self.defense:
            return
        if self.broken:
            self.smoke_t -= dt
            if self.smoke_t <= 0:                       # a thin trail of smoke
                self.smoke_t = 0.35
                self.world.effects.particle(self.x + random.uniform(-5, 5), self.y - 4,
                                            random.uniform(-6, 6), -28, "#606060", 1.0, 3, 0.5)
            return
        self.defense.update(dt)

    def render(self):
        a = self.world.assets
        self.pad.set(a.img("pad_hi" if self.highlight else "pad"), self.x, self.y)
        if self.defense:
            if self.broken:
                self.defense.render_broken()
            else:
                self.defense.render()
        self.render_hp()

    def render_hp(self):
        """A health bar above the pad, only once the defense has taken damage."""
        c = self.world.canvas
        if not self.damaged:
            if self.hp_bar:
                for item in self.hp_bar:
                    c.coords(item, -10, -10, -10, -10)
            return
        if self.hp_bar is None:
            self.hp_bar = [self.world.new_item("rect", "overlay", fill="#200000"),
                           self.world.new_item("rect", "overlay", fill="#60d060")]
        frac = self.hp / self.max_hp
        x, y = self.x - 14 + self.world.ox, self.y - 24 + self.world.oy
        c.coords(self.hp_bar[0], x - 1, y - 1, x + 29, y + 4)
        c.coords(self.hp_bar[1], x, y, x + 28 * frac, y + 3)
        color = "#60d060" if frac > 0.5 else ("#e0c030" if frac > 0.25 else "#e04030")
        c.itemconfigure(self.hp_bar[1], fill=color)
