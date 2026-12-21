"""The camp: the thing you defend. Re-supplies ammo, heals, and hosts the shop."""
import math
import random

from .entity import Entity, SpriteItem


class Camp(Entity):
    zone = 78.0                 # radius of the safe zone (screen pixels)
    resupply_time = 5.0
    heal_rate = 10.0

    def __init__(self, world, x, y, max_hp):
        super().__init__(world, x, y)
        self.max_hp = max_hp
        self.hp = float(max_hp)
        self.resupply = 0.0
        self.resupply_state = ""        # "", "loading", "full"
        self.hit_cd = 0.0
        self.flash = 0.0
        self.fire = SpriteItem(world, "decal")
        self.smoke_t = 0.0
        self.t = 0.0

    def contains(self, entity):
        return math.hypot(entity.x - self.x, entity.y - self.y) < self.zone

    def damage(self, amount):
        if self.hp <= 0:
            return
        self.hp = max(0.0, self.hp - amount)
        self.flash = 0.2
        if self.hit_cd <= 0:
            self.hit_cd = 1.0
            self.world.audio.sfx("camp_hit")
            self.world.events.append(("camp_hit", None))
        if self.hp <= 0:
            self.world.events.append(("camp_destroyed", None))

    def repair(self, amount):
        self.hp = min(self.max_hp, self.hp + amount)

    def update(self, dt):
        self.t += dt
        self.flash = max(0.0, self.flash - dt)
        self.hit_cd = max(0.0, self.hit_cd - dt)
        p = self.world.player
        self.resupply_state = ""
        if p.alive_player and self.contains(p):
            if p.hp < p.max_hp:
                p.hp = min(p.max_hp, p.hp + self.heal_rate * dt)
            if any(w.needs_ammo() for w in p.mains()):
                self.resupply += dt
                self.resupply_state = "loading"
                if self.resupply >= self.resupply_time:
                    for w in p.mains():                 # tops up both main weapons
                        w.refill()
                    self.resupply = 0.0
                    self.world.audio.sfx("resupply")
                    self.world.effects.text(p.x - 40, p.y - 34, "AMMO REFILLED", (150, 230, 120))
            else:
                self.resupply = 0.0
                self.resupply_state = "full" if p.mains() else ""
        else:
            self.resupply = 0.0
        # smoke rises faster the more damaged the camp is
        self.smoke_t -= dt
        if self.smoke_t <= 0:
            frac = self.hp / self.max_hp
            self.smoke_t = 0.15 + frac * 0.6
            col = "#5a5a5a" if frac > 0.4 else "#303030"
            self.world.effects.particle(self.x + random.uniform(-4, 4), self.y - 6,
                                        random.uniform(-8, 8), random.uniform(-40, -25), col,
                                        1.4, random.choice((3, 4)), 0.5)

    def render(self):
        frame = int(self.t * 10) % 3
        self.fire.set(self.world.assets.img("flame_%d" % frame), self.x, self.y - 8)

    @property
    def progress(self):
        return self.resupply / self.resupply_time
