"""Zombie types.

Zombies walk their road toward the camp. If the player comes close they step
off the road to attack ("short detour"), give up when dragged too far from the
road, walk back, and carry on. At the end of the road they attack the camp.

The Bomber is the one zombie that goes after your defenses: it runs at the
nearest working turret or trap and blows itself up, so each Bomber can only
ever damage one defense. Broken defenses are skipped.
"""
import math
import random

from .entity import Entity, SpriteItem, angle_diff, segment_hits_circle
from .projectiles import Spit


class Zombie(Entity):
    kind = "basic"
    title = "WALKER"
    base_hp = 40
    speed = 42.0
    damage = 8                  # per hit on the player
    attack_delay = 1.0
    camp_dps = 3.0              # damage per second to the camp
    coins = (5, 5)
    no_coin_chance = 0.0
    radius = 10.0
    reach = 8.0
    can_chase = True
    triggers_traps = True
    weapon_drop = 0.0
    ammo_drop = 0.08
    aggro = 110.0
    leash = 170.0
    anim_speed = 3.0
    knock_resist = 1.0
    blood = "#8a1010"
    death_sound = "zombie_die"
    is_boss = False
    smashes_defenses = False    # only the Bomber goes after defenses
    RETURN_WINDOW = 320.0       # px of road either side of where it left, searched on return

    def __init__(self, world, route, hp_mult=1.0, armored=False, dist=0.0, lane=None):
        self.route = route
        self.dist = dist
        self.lane = random.uniform(-7, 7) if lane is None else lane
        x, y, dx, dy = route.at(dist)
        super().__init__(world, x, y)
        self.max_hp = self.base_hp * hp_mult
        self.hp = self.max_hp
        self.armored = armored
        self.armor_max = self.max_hp * 0.6 if armored else 0.0
        self.armor_hp = self.armor_max
        self.state = "walk"
        self.anchor = 0.0
        self.facing = math.atan2(dy, dx)
        self.attack_cd = random.uniform(0.2, 0.6)
        self.anim = random.uniform(0, 10)
        self.lunge = 0.0
        self.hit_flash = -1.0            # > 0: the sprite shows white for a moment when hit
        self.kx = self.ky = 0.0          # knockback offset
        self.pause = 0.0
        self.sprite = SpriteItem(world, "actor")
        self.bar = None
        self.camp_tick = 0.0
        self.smash_spot = None

    # ------------------------------------------------------------ helpers
    def road_point(self, dist=None):
        x, y, dx, dy = self.route.at(self.dist if dist is None else dist)
        return x - dy * self.lane, y + dx * self.lane, dx, dy

    def walk_frame(self):
        return int(self.anim * self.anim_speed * 2) % 4

    def sprite_name(self):
        if self.hit_flash > 0:
            return "zflash_" + self.kind
        return "z_%s_%d_%d" % (self.kind, self.walk_frame(), int(self.armor_hp > 0))

    @property
    def at_camp(self):
        return self.dist >= self.route.length - 1

    def move_toward(self, tx, ty, speed, dt, collide=True):
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        if d < 1e-3:
            return 0.0
        step = min(d, speed * dt)
        self.x += dx / d * step
        self.y += dy / d * step
        if collide:
            self.x, self.y = self.world.map.resolve_circle(self.x, self.y, self.radius * 0.7)
        self.facing = math.atan2(dy, dx)
        return d - step

    # ------------------------------------------------------------ damage
    def hit_by_bullet(self, bullet):
        """Called by a bullet. Returns True if the bullet was blocked (stops it)."""
        self.take_damage(bullet.damage, bullet.angle, bullet.knockback,
                         pierce_armor=bullet.armor_piercing)
        return False

    def take_damage(self, amount, from_angle=None, knock=0.0, kind="bullet", pierce_armor=False):
        if not self.alive:
            return
        if self.armor_hp > 0 and not pierce_armor:
            absorbed = min(self.armor_hp, amount)
            self.armor_hp -= absorbed
            amount -= absorbed
            self.world.effects.sparks(self.x, self.y, 3)
            self.world.audio.sfx("armor_hit")
            if self.armor_hp <= 0:
                self.world.audio.sfx("armor_break")
                self.world.effects.sparks(self.x, self.y, 10, "#c0c8d0")
        if amount > 0:
            self.hp -= amount
            # flash white for a moment, but not on every bullet of a turret's stream
            if self.hit_flash < -(0.4 if self.is_boss else 0.15):
                self.hit_flash = 0.06
            self.world.effects.blood(self.x, self.y, from_angle, 3, self.blood)
            self.world.audio.sfx("zombie_hit")
        if from_angle is not None and knock:
            k = knock / self.knock_resist
            self.kx += math.cos(from_angle) * k
            self.ky += math.sin(from_angle) * k
        if self.hp <= 0:
            self.kill()

    def kill(self):
        if not self.alive:
            return
        self.alive = False
        self.world.on_zombie_killed(self)
        self.remove()

    def remove(self):
        self.alive = False
        self.sprite.delete()
        if self.bar:
            for item in self.bar:
                self.world.canvas.delete(item)
            self.bar = None

    # ------------------------------------------------------------ behaviour
    def update(self, dt):
        self.anim += dt
        self.attack_cd -= dt
        self.lunge = max(0.0, self.lunge - dt)
        self.hit_flash -= dt
        decay = max(0.0, 1.0 - 10 * dt)
        self.kx *= decay
        self.ky *= decay
        if self.pause > 0:
            self.pause -= dt
            self.anim -= dt
            return
        p = self.world.player
        near_player = (p.alive_player and abs(p.x - self.x) < self.aggro
                       and abs(p.y - self.y) < self.aggro
                       and math.hypot(p.x - self.x, p.y - self.y) < self.aggro)
        if self.state == "walk":
            if near_player and self.can_chase:
                self.state, self.anchor = "chase", self.dist
            else:
                self.walk(dt)
        elif self.state == "camp":
            if near_player and self.can_chase:
                self.state, self.anchor = "chase", self.dist
            else:
                self.attack_camp(dt)
        elif self.state == "chase":
            self.chase(dt, p)
        elif self.state == "smash":
            if near_player and self.can_chase:
                self.state = "chase"            # anchor is still where it left the road
            else:
                self.smash(dt)
        elif self.state == "return":
            ax, ay, _dx, _dy = self.road_point(self.anchor)
            # no collision on the way back, so a zombie can never get stuck behind a tree
            left = self.move_toward(ax, ay, self.speed, dt, collide=False)
            if left < 3:
                self.state = "camp" if self.at_camp else "walk"

    def walk(self, dt):
        self.dist += self.speed * dt
        x, y, dx, dy = self.road_point()
        self.x, self.y = x + self.kx, y + self.ky
        self.facing = math.atan2(dy, dx)
        if self.at_camp:
            self.dist = self.route.length
            self.state = "camp"
            self.reach_camp()
        elif self.smashes_defenses:
            self.look_for_defense()

    def look_for_defense(self):
        """Hook for the Bomber."""

    def smash(self, dt):
        """Hook for the Bomber."""
        self.state = "return"

    def chase(self, dt, p):
        ax, ay, _dx, _dy = self.road_point(self.anchor)
        if (not p.alive_player or math.hypot(self.x - ax, self.y - ay) > self.leash
                or math.hypot(p.x - self.x, p.y - self.y) > self.aggro * 1.7):
            # give up: head for the CLOSEST point of the road, not back to where it left.
            # Drag a zombie along and it comes back further down the road. The search is
            # kept to the nearby stretch so it can't skip a whole loop of a winding road.
            window = self.RETURN_WINDOW
            self.anchor = self.dist = self.route.nearest(self.x, self.y, self.anchor - window,
                                                         self.anchor + window)
            self.state = "return"
            return
        d = math.hypot(p.x - self.x, p.y - self.y)
        if d > self.radius + p.radius + self.reach * 0.6:
            self.move_toward(p.x, p.y, self.speed * 1.1, dt)
        else:
            self.facing = math.atan2(p.y - self.y, p.x - self.x)
        self.x += self.kx * dt * 8
        self.y += self.ky * dt * 8
        if d <= self.radius + p.radius + self.reach and self.attack_cd <= 0:
            self.attack_cd = self.attack_delay
            self.lunge = 0.2
            p.hurt(self.damage)
            self.world.audio.sfx("zombie_attack")

    def reach_camp(self):
        """Hook for zombies that do something special when they arrive."""

    def attack_camp(self, dt):
        x, y, dx, dy = self.road_point()
        self.x, self.y = x + self.kx, y + self.ky
        self.facing = math.atan2(self.world.camp.y - self.y, self.world.camp.x - self.x)
        self.world.camp.damage(self.camp_dps * dt)
        self.camp_tick -= dt
        if self.camp_tick <= 0:
            self.camp_tick = self.attack_delay
            self.lunge = 0.2

    # ------------------------------------------------------------ drawing
    def render(self):
        if not self.alive:
            return
        lx = math.cos(self.facing) * self.lunge * 20
        ly = math.sin(self.facing) * self.lunge * 20
        img = self.world.assets.rot(self.sprite_name(), self.facing)
        self.sprite.set(img, self.x + lx, self.y + ly)
        self.render_bar()

    def render_bar(self):
        damaged = self.hp < self.max_hp or self.armor_hp > 0     # armor is shown from spawn
        if not damaged or self.is_boss:
            return
        c = self.world.canvas
        if self.bar is None:
            self.bar = [self.world.new_item("rect", "overlay", fill="#200000"),
                        self.world.new_item("rect", "overlay", fill="#e03030"),
                        self.world.new_item("rect", "overlay", fill="#8ab4e8")]
        w = 22 if self.radius < 13 else 30
        x = self.x - w / 2 + self.world.ox
        y = self.y - self.radius - 12 + self.world.oy
        c.coords(self.bar[0], x - 1, y - (5 if self.armor_hp > 0 else 1), x + w + 1, y + 4)
        c.coords(self.bar[1], x, y, x + w * max(0.0, self.hp / self.max_hp), y + 3)
        if self.armor_max:
            c.coords(self.bar[2], x, y - 4, x + w * max(0.0, self.armor_hp / self.armor_max), y - 1)
        else:
            c.coords(self.bar[2], 0, 0, 0, 0)


class BasicZombie(Zombie):
    kind, title = "basic", "WALKER"
    coins, no_coin_chance = (5, 5), 0.5


class RangedZombie(Zombie):
    kind, title = "ranged", "SPITTER"
    base_hp, speed, damage = 36, 40.0, 6
    coins = (5, 10)
    can_chase = False
    spit_range = 250.0
    spit_damage = 7
    blood = "#6a8a10"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.spit_cd = random.uniform(0.5, 2.0)

    def update(self, dt):
        self.spit_cd -= dt
        p = self.world.player
        if (self.state == "walk" and self.spit_cd <= 0 and p.alive_player and self.pause <= 0
                and math.hypot(p.x - self.x, p.y - self.y) < self.spit_range):
            self.spit_cd = 2.6
            self.pause = 0.4
            ang = math.atan2(p.y - self.y, p.x - self.x)
            self.facing = ang
            self.world.spawn_enemy_projectile(Spit(self.world, self.x, self.y, ang,
                                                   self.spit_damage))
            self.world.audio.sfx("spit")
        super().update(dt)


class CrawlerZombie(Zombie):
    kind, title = "crawler", "CRAWLER"
    base_hp, speed, damage = 32, 34.0, 6
    camp_dps = 2.0
    coins = (5, 10)
    radius = 9.0
    triggers_traps = False
    aggro = 80.0


class FastZombie(Zombie):
    kind, title = "fast", "RUNNER"
    base_hp, speed, damage = 28, 92.0, 6
    attack_delay = 0.7
    coins = (5, 10)
    radius = 9.0
    anim_speed = 7.0
    aggro = 130.0


class BomberZombie(Zombie):
    """Ignores you and goes for your defenses: when it spots a working turret or
    trap it lights its fuse, runs at it and blows up, wrecking the defense and
    itself. Shot down early, it explodes where it stands - hurting the zombies
    around it, and you if you are close. With no defenses left it blows up at
    the camp instead."""

    kind, title = "bomber", "BOMBER"
    base_hp, speed, damage = 45, 44.0, 8
    coins = (10, 15)
    can_chase = False
    smashes_defenses = True
    sight = 130.0               # how far from the road it spots a defense
    charge_mult = 1.7           # runs at the defense once the fuse is lit
    defense_damage = 150        # breaks a trap outright, half of a rifle turret
    blast_radius = 70.0
    blast_damage = 55           # zombies caught in it (you take 60% of that)
    camp_blast = 50
    ammo_drop = 0.12

    def look_for_defense(self):
        best, best_d = None, self.sight
        for s in self.world.spots:
            if s.defense is None or s.broken:
                continue
            d = math.hypot(s.x - self.x, s.y - self.y)
            if d < best_d:
                best, best_d = s, d
        if best is not None:
            self.smash_spot = best
            self.state, self.anchor = "smash", self.dist
            self.world.audio.sfx("fuse")

    def smash(self, dt):
        s = self.smash_spot
        if s is None or s.defense is None or s.broken:
            self.smash_spot = None
            self.state = "return"               # someone else got it first: back to the road
            return
        d = math.hypot(s.x - self.x, s.y - self.y)
        if d > self.radius + 12:
            self.move_toward(s.x, s.y, self.speed * self.charge_mult, dt, collide=False)
            self.x += self.kx * dt * 8
            self.y += self.ky * dt * 8
        else:
            s.damage(self.defense_damage)
            self.self_destruct()

    def blast(self):
        self.world.explode(self.x, self.y, self.blast_radius, self.blast_damage,
                           hurt_player=True, source=self)

    def self_destruct(self):
        """Blew itself up on purpose: no coins or kill for you."""
        if not self.alive:
            return
        self.alive = False
        self.remove()
        self.blast()

    def kill(self):
        if not self.alive:
            return
        super().kill()
        self.blast()

    def reach_camp(self):
        self.world.camp.damage(self.camp_blast)
        self.self_destruct()

    def render(self):
        super().render()
        if self.alive and self.state == "smash" and random.random() < 0.5:
            # the lit fuse fizzing on its chest
            fx = self.x + math.cos(self.facing) * 6
            fy = self.y + math.sin(self.facing) * 6
            self.world.effects.particle(fx, fy, random.uniform(-40, 40), random.uniform(-60, 0),
                                        random.choice(("#ffe060", "#ff9020")), 0.25, 2, 2.0)


class BloaterZombie(Zombie):
    kind, title = "bloater", "BLOATER"
    base_hp, speed, damage = 90, 28.0, 10
    coins = (15, 20)
    radius = 13.0
    can_chase = False           # stays on the road: you choose when to set it off
    burst_radius = 78.0
    burst_damage = 45
    camp_burst = 40
    blood = "#7a9a20"
    knock_resist = 1.5
    death_sound = "bloater_burst"

    def kill(self):
        if not self.alive:
            return
        super().kill()
        self.burst()

    def burst(self):
        w = self.world
        w.effects.anim(self.x, self.y, "acid", 4, fps=12)
        w.effects.blood(self.x, self.y, None, 14, "#9ac020")
        w.add_shake(5)
        w.explode(self.x, self.y, self.burst_radius, self.burst_damage, hurt_player=True,
                  source=self, visual=False)

    def reach_camp(self):
        # bursts against the camp: big one-off damage, drops nothing
        self.world.camp.damage(self.camp_burst)
        self.alive = False
        self.world.effects.anim(self.x, self.y, "acid", 4, fps=12)
        self.world.audio.sfx("bloater_burst")
        self.world.add_shake(6)
        self.remove()


class BeefyZombie(Zombie):
    kind, title = "beefy", "BRUTE"
    base_hp, speed, damage = 260, 26.0, 22
    attack_delay, camp_dps = 1.3, 9.0
    coins = (25, 35)
    radius = 14.0
    reach = 10.0
    weapon_drop = 0.05
    ammo_drop = 0.25
    knock_resist = 4.0
    can_chase = False           # too big to leave the road: plan around it


class AlphaZombie(Zombie):
    """A bigger walker: twice the health, a bit faster, hits harder. Only the web demo sends
    them out, late in a run."""

    kind, title = "alpha", "ALPHA"
    base_hp, speed, damage = 80, 52.0, 12
    camp_dps = 4.5
    coins, no_coin_chance = (10, 10), 0.5
    radius = 12.0
    ammo_drop = 0.15
    knock_resist = 1.5


class RiotZombie(Zombie):
    kind, title = "riot", "RIOT"
    base_hp, speed, damage = 120, 38.0, 10
    camp_dps = 5.0
    coins = (20, 30)
    radius = 12.0
    weapon_drop = 0.05
    ammo_drop = 0.2
    shield_max = 300.0          # shown as a silver bar; guns do half damage to it
    front_arc = math.radians(62)
    knock_resist = 2.5
    can_chase = False           # holds the shield up and keeps marching: flank it

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.shield_hp = self.shield_max
        self.shield_bar = None

    @property
    def shielded(self):
        return self.shield_hp > 0

    def sprite_name(self):
        base = "riot" if self.shielded else "riotns"
        if self.hit_flash > 0:
            return "zflash_" + base
        return "z_%s_%d_%d" % (base, self.walk_frame(), int(self.armor_hp > 0))

    def facing_threat(self, angle_to_threat):
        return self.shielded and abs(angle_diff(angle_to_threat, self.facing)) < self.front_arc

    def hit_shield(self, amount):
        self.shield_hp -= amount
        self.world.effects.sparks(self.x + math.cos(self.facing) * 10,
                                  self.y + math.sin(self.facing) * 10, 4, "#d0e0ff")
        self.world.audio.sfx("shield_block")
        if self.shield_hp <= 0:
            self.world.audio.sfx("shield_break")
            self.world.effects.sparks(self.x, self.y, 12, "#a0b8d0")
            self.world.effects.text(self.x - 30, self.y - 30, "SHIELD BROKEN", (160, 200, 255))

    def hit_by_bullet(self, bullet):
        # the bullet comes *from* the opposite of its travel direction
        if self.facing_threat(bullet.angle + math.pi):
            self.hit_shield(bullet.damage * bullet.shield_mult)
            return True
        return super().hit_by_bullet(bullet)

    def render_bar(self):
        super().render_bar()
        c = self.world.canvas
        if not self.shielded:
            if self.shield_bar:
                for item in self.shield_bar:
                    c.coords(item, -10, -10, -10, -10)
            return
        if self.shield_bar is None:
            self.shield_bar = [self.world.new_item("rect", "overlay", fill="#101418"),
                               self.world.new_item("rect", "overlay", fill="#d8e0ea")]
        w = 22 if self.radius < 13 else 30
        x = self.x - w / 2 + self.world.ox
        # sits above the health and armor bars
        y = self.y - self.radius - 12 + self.world.oy - (9 if self.armor_hp > 0 else 5)
        c.coords(self.shield_bar[0], x - 1, y - 1, x + w + 1, y + 3)
        c.coords(self.shield_bar[1], x, y, x + w * max(0.0, self.shield_hp / self.shield_max), y + 2)

    def remove(self):
        super().remove()
        if self.shield_bar:
            for item in self.shield_bar:
                self.world.canvas.delete(item)
            self.shield_bar = None


class CritPoint:
    """A boss's glowing weak spot. A bullet through it does 4x damage, then the spot
    goes dark for COOLDOWN seconds and comes back somewhere else on the body, so a
    fast gun can't chain crits and you have to find it again."""

    # (forward, sideways) offsets on a radius-22 body; scaled for bigger bosses
    SPOTS = [(-15, 0), (-8, -14), (-8, 14), (6, -15), (6, 15), (12, 0), (-2, -8), (-2, 8)]
    RADIUS = 8.0
    MULT = 4.0
    COOLDOWN = 3.0

    def __init__(self, boss):
        self.boss = boss
        self.index = random.randrange(len(self.SPOTS))
        self.sprite = SpriteItem(boss.world, "effect")
        self.t = 0.0
        self.cooldown = 0.0

    @property
    def ready(self):
        return self.cooldown <= 0

    def position(self):
        b = self.boss
        k = b.radius / 22.0
        fwd, side = self.SPOTS[self.index]
        ca, sa = math.cos(b.facing), math.sin(b.facing)
        return b.x + (ca * fwd - sa * side) * k, b.y + (sa * fwd + ca * side) * k

    def hit_by(self, bullet):
        """Does the shot's line, carried on across the body, pass over the spot?"""
        if not self.ready:
            return False
        x, y = self.position()
        x0, y0, _x1, _y1 = bullet.seg
        reach = math.hypot(_x1 - x0, _y1 - y0) + self.boss.radius * 2
        x1, y1 = x0 + bullet.dx * reach, y0 + bullet.dy * reach
        return segment_hits_circle(x0, y0, x1, y1, x, y, self.RADIUS) is not None

    def jump(self):
        self.index = random.choice([i for i in range(len(self.SPOTS)) if i != self.index])
        self.t = 0.0
        self.cooldown = self.COOLDOWN

    def tick(self, dt):
        if self.cooldown > 0:
            self.cooldown -= dt
            if self.cooldown <= 0:                      # back: a little flash where it reappears
                x, y = self.position()
                self.boss.world.effects.sparks(x, y, 6, "#fff060")

    def render(self, dt_anim):
        self.t += dt_anim
        if self.cooldown > 0:
            self.sprite.hide()
            return
        x, y = self.position()
        frame = int(self.t * 6) % 2
        self.sprite.set(self.boss.world.assets.img("crit_%d" % frame), x, y)

    def remove(self):
        self.sprite.delete()


class BossZombie(Zombie):
    kind, title = "boss", "ABOMINATION"
    base_hp, speed, damage = 1500, 16.0, 35
    attack_delay, camp_dps = 1.5, 20.0
    coins = (150, 200)
    radius = 22.0
    reach = 14.0
    weapon_drop = 0.75
    ammo_drop = 1.0
    aggro = 95.0
    leash = 120.0
    anim_speed = 1.5
    knock_resist = 30.0
    spawn_every = 5.0
    death_sound = "boss_die"
    is_boss = True

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.spawn_cd = 3.0
        self.hp_mult = self.max_hp / self.base_hp
        self.crit = CritPoint(self)

    def hit_by_bullet(self, bullet):
        if self.crit.hit_by(bullet):
            self.take_damage(bullet.damage * CritPoint.MULT, bullet.angle, bullet.knockback,
                             pierce_armor=bullet.armor_piercing)
            x, y = self.crit.position()
            self.world.effects.sparks(x, y, 10, "#fff060")
            self.world.effects.text(x - 30, y - 20, "CRITICAL!", (255, 230, 80), 0.8)
            self.world.audio.sfx("crit")
            self.crit.jump()
            return False
        return super().hit_by_bullet(bullet)

    def update(self, dt):
        self.crit.tick(dt)
        self.spawn_cd -= dt
        if self.spawn_every and self.spawn_cd <= 0 and self.state in ("walk", "chase", "return"):
            self.spawn_cd = self.spawn_every
            kind = random.choice(["basic", "basic", "fast"])
            minion_mult = max(1.0, self.hp_mult / 2.0)
            self.world.spawn_zombie(kind, self.route, minion_mult, False,
                                    dist=max(0.0, self.dist - 20))
            self.world.audio.sfx("boss_spawn")
        super().update(dt)

    def render(self):
        super().render()
        if self.alive:
            self.crit.render(1.0 / 60)

    def remove(self):
        super().remove()
        self.crit.remove()


class QueenZombie(BossZombie):
    """The Brood Queen: stays on the road and launches slow heat-seeking acid orbs."""

    kind, title = "queen", "BROOD QUEEN"
    base_hp, speed, damage = 2100, 13.0, 30
    attack_delay, camp_dps = 1.6, 25.0
    coins = (200, 250)
    radius = 24.0
    weapon_drop = 1.0
    can_chase = False
    spawn_every = None
    fire_every = 4.5
    fire_range = 460.0
    death_sound = "boss_die"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fire_cd = 2.5

    def update(self, dt):
        self.fire_cd -= dt
        p = self.world.player
        if (self.fire_cd <= 0 and self.pause <= 0 and p.alive_player and self.state in ("walk", "camp")
                and math.hypot(p.x - self.x, p.y - self.y) < self.fire_range):
            self.fire_cd = self.fire_every
            self.pause = 0.8
            frac = self.hp / self.max_hp
            count = 1 + (frac < 0.66) + (frac < 0.33)        # angrier as she weakens
            aim = math.atan2(p.y - self.y, p.x - self.x)
            self.facing = aim
            for i in range(count):
                a = aim + (i - (count - 1) / 2) * 0.6
                self.world.spawn_orb(self.x + math.cos(a) * 26, self.y + math.sin(a) * 26, a)
            self.world.audio.sfx("orb_launch")
        super().update(dt)


ZOMBIE_CLASSES = {cls.kind: cls for cls in (BasicZombie, RangedZombie, CrawlerZombie,
                                            FastZombie, BomberZombie, BloaterZombie, BeefyZombie, RiotZombie,
                                            AlphaZombie, BossZombie, QueenZombie)}
