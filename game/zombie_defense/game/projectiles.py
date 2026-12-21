"""Bullets (player and turrets), acid spit (spitters) and homing orbs (Brood Queen)."""
import itertools
import math
import random

from .entity import Entity, SpriteItem, angle_diff, segment_hits_circle


class Bullet(Entity):
    """A fast tracer that tests its whole path each step, so it never skips a zombie."""

    def __init__(self, world, x, y, angle, damage, speed, max_range, pierce=1, shield_mult=0.15,
                 knockback=3.0, color="#fff2a0", owner="player", width=2, armor_piercing=False):
        super().__init__(world, x, y)
        self.angle = angle
        self.dx, self.dy = math.cos(angle), math.sin(angle)
        self.damage = damage
        self.speed = speed
        self.range_left = max_range
        self.pierce = pierce
        self.shield_mult = shield_mult
        self.knockback = knockback
        self.owner = owner
        self.armor_piercing = armor_piercing
        self.hit_set = set()
        self.tail = 16 if speed > 1300 else 10
        self.item = world.new_item("line", "projectile", fill=color, width=width)

    def update(self, dt):
        step = min(self.speed * dt, self.range_left)
        nx, ny = self.x + self.dx * step, self.y + self.dy * step
        wall_t = self.world.map.wall_hit(self.x, self.y, nx, ny)
        if wall_t is not None:                       # cover walls stop every bullet
            nx, ny = self.x + (nx - self.x) * wall_t, self.y + (ny - self.y) * wall_t
        self.seg = (self.x, self.y, nx, ny)          # bosses test their weak spot against this
        hits = []
        for z in itertools.chain(self.world.zombies, self.world.orbs):
            if not z.alive or z in self.hit_set:
                continue
            # quick reject before the exact test
            if abs(z.x - (self.x + nx) / 2) > step / 2 + z.radius + 4:
                continue
            if abs(z.y - (self.y + ny) / 2) > step / 2 + z.radius + 4:
                continue
            t = segment_hits_circle(self.x, self.y, nx, ny, z.x, z.y, z.radius)
            if t is not None:
                hits.append((t, z))
        hits.sort(key=lambda h: h[0])
        for t, z in hits:
            self.hit_set.add(z)
            blocked = z.hit_by_bullet(self)
            if blocked or len(self.hit_set) >= self.pierce:
                self.x, self.y = self.x + (nx - self.x) * t, self.y + (ny - self.y) * t
                self.remove()
                return
        self.x, self.y = nx, ny
        self.range_left -= step
        if wall_t is not None:
            self.world.effects.sparks(nx, ny, 3, "#d8c8a0")
            self.remove()
            return
        if self.range_left <= 0 or not (-20 < self.x < self.world.map.width + 20
                                        and -20 < self.y < self.world.map.height + 20):
            self.remove()

    def render(self):
        if self.alive:
            ox, oy = self.world.ox, self.world.oy
            self.world.canvas.coords(self.item, self.x - self.dx * self.tail + ox,
                                     self.y - self.dy * self.tail + oy, self.x + ox, self.y + oy)

    def remove(self):
        super().remove()
        self.world.canvas.delete(self.item)


class Spit(Entity):
    """Slow acid glob that hurts the player on contact."""

    radius = 5.0

    def __init__(self, world, x, y, angle, damage, speed=230, max_range=300):
        super().__init__(world, x, y)
        self.vx, self.vy = math.cos(angle) * speed, math.sin(angle) * speed
        self.damage = damage
        self.range_left = max_range
        self.sprite = SpriteItem(world, "projectile")

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.range_left -= math.hypot(self.vx, self.vy) * dt
        p = self.world.player
        if p.alive_player and math.hypot(p.x - self.x, p.y - self.y) < p.radius + self.radius:
            p.hurt(self.damage)
            self.world.effects.blood(self.x, self.y, None, 5, "#8ac020")
            self.remove()
            return
        if self.range_left <= 0 or self.world.map.is_wall(self.x, self.y):
            self.world.effects.blood(self.x, self.y, None, 3, "#8ac020")
            self.remove()

    def render(self):
        if self.alive:
            self.sprite.set(self.world.assets.img("spit"), self.x, self.y)

    def remove(self):
        super().remove()
        self.sprite.delete()


class HomingOrb(Entity):
    """The Brood Queen's acid orb: slow, turns toward the player, can be shot down.

    It turns gradually, so circling, sprinting away or ducking behind a wall
    beats it. It only hunts you for HOMING_TIME seconds: then it flies straight
    on, blinks and fizzles out. It has its own small health bar.
    """

    radius = 9.0
    max_hp = 30.0
    damage = 30
    speed = 115.0
    turn_rate = 1.8             # radians per second
    HOMING_TIME = 4.0           # it follows you this long ...
    life_time = 6.0             # ... and fizzles out after this long

    def __init__(self, world, x, y, angle):
        super().__init__(world, x, y)
        self.angle = angle
        self.hp = self.max_hp
        self.life = self.life_time
        self.t = 0.0
        self.sprite = SpriteItem(world, "projectile")
        self.bar = [world.new_item("rect", "overlay", fill="#102008"),
                    world.new_item("rect", "overlay", fill="#9ae040")]

    def hit_by_bullet(self, bullet):
        self.take_damage(bullet.damage)
        return True                                   # an orb always stops the bullet

    def take_damage(self, amount, *_args, **_kw):
        if not self.alive:
            return
        self.hp -= amount
        self.world.effects.sparks(self.x, self.y, 3, "#c8ff80")
        if self.hp <= 0:
            self.world.effects.text(self.x - 20, self.y - 20, "POP!", (170, 240, 110), 0.6)
            self.pop()

    def pop(self):
        self.world.effects.blood(self.x, self.y, None, 8, "#9ae040")
        self.world.audio.sfx("orb_pop")
        self.remove()

    def update(self, dt):
        self.t += dt
        self.life -= dt
        p = self.world.player
        if p.alive_player and self.t < self.HOMING_TIME:
            want = math.atan2(p.y - self.y, p.x - self.x)
            step = self.turn_rate * dt
            self.angle += max(-step, min(step, angle_diff(want, self.angle)))
        self.x += math.cos(self.angle) * self.speed * dt
        self.y += math.sin(self.angle) * self.speed * dt
        if p.alive_player and math.hypot(p.x - self.x, p.y - self.y) < p.radius + self.radius:
            p.hurt(self.damage)
            self.world.add_shake(5)
            self.pop()
            return
        if self.world.map.is_wall(self.x, self.y):
            self.pop()
        elif self.life <= 0:
            self.fizzle()

    def fizzle(self):
        """Ran out of steam: a quiet puff instead of a splash."""
        for _ in range(6):
            a = random.uniform(0, math.tau)
            self.world.effects.particle(self.x, self.y, math.cos(a) * 40, math.sin(a) * 40,
                                        "#9ae040", 0.4, 2, 3.0)
        self.remove()

    def render(self):
        if not self.alive:
            return
        frame = int(self.t * 8) % 2
        if self.t >= self.HOMING_TIME and int(self.t * 10) % 2:     # blinks once it gives up
            self.sprite.hide()
            for item in self.bar:
                self.world.canvas.coords(item, -10, -10, -10, -10)
            return
        self.sprite.set(self.world.assets.img("orb_%d" % frame), self.x, self.y)
        x, y = self.x - 11 + self.world.ox, self.y - 20 + self.world.oy
        c = self.world.canvas
        c.coords(self.bar[0], x - 1, y - 1, x + 23, y + 3)
        c.coords(self.bar[1], x, y, x + 22 * max(0.0, self.hp / self.max_hp), y + 2)

    def remove(self):
        super().remove()
        self.sprite.delete()
        for item in self.bar:
            self.world.canvas.delete(item)


class Grenade(Entity):
    """A thrown frag grenade. It arcs to where you aimed (up to MAX_RANGE away), stops if
    it hits a cover wall, then explodes when the fuse runs out. It hurts you too."""

    MAX_RANGE = 280.0
    SPEED = 380.0
    FUSE = 1.6                  # seconds from the throw to the bang
    RADIUS = 85.0
    DAMAGE = 130

    def __init__(self, world, x, y, tx, ty):
        super().__init__(world, x, y)
        dx, dy = tx - x, ty - y
        dist = math.hypot(dx, dy)
        if dist > self.MAX_RANGE:
            dx, dy = dx / dist * self.MAX_RANGE, dy / dist * self.MAX_RANGE
            dist = self.MAX_RANGE
        self.sx, self.sy = x, y
        self.tx, self.ty = x + dx, y + dy
        self.flight = max(0.15, dist / self.SPEED)
        self.t = 0.0
        self.landed = False
        self.sprite = SpriteItem(world, "projectile")
        self.shadow = world.new_item("oval", "decal", fill="#000000", outline="", stipple="gray50")

    def update(self, dt):
        self.t += dt
        if not self.landed:
            k = min(1.0, self.t / self.flight)
            nx = self.sx + (self.tx - self.sx) * k
            ny = self.sy + (self.ty - self.sy) * k
            if self.world.map.is_wall(nx, ny):          # bounced off cover: drops right there
                self.landed = True
                self.world.audio.sfx("grenade_bounce")
            else:
                self.x, self.y = nx, ny
                if k >= 1.0:
                    self.landed = True
                    self.world.audio.sfx("grenade_bounce")
        if self.t >= self.FUSE:
            self.world.explode(self.x, self.y, self.RADIUS, self.DAMAGE, hurt_player=True)
            self.remove()

    def render(self):
        if not self.alive:
            return
        lift = 0.0
        if not self.landed:
            k = min(1.0, self.t / self.flight)
            lift = math.sin(math.pi * k) * min(60.0, self.flight * 90)
        lit = self.landed and int(self.t * 10) % 2 == 0          # blinks once it is down
        img = self.world.assets.img("grenade_lit" if lit else "grenade")
        self.sprite.set(img, self.x, self.y - lift)
        ox, oy = self.world.ox, self.world.oy
        self.world.canvas.coords(self.shadow, self.x - 6 + ox, self.y - 2 + oy,
                                 self.x + 6 + ox, self.y + 3 + oy)

    def remove(self):
        super().remove()
        self.sprite.delete()
        self.world.canvas.delete(self.shadow)
