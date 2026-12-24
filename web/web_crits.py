"""The demo's boss weak spots: after a critical hit the next spot comes up once you have hit the
boss 3 times, instead of after 3 seconds. Importing this file switches it on; the desktop game
keeps the timer in CritPoint."""
import math

from zombie_defense.game import zombies
from zombie_defense.game.zombies import BossZombie, CritPoint


class HitCritPoint(CritPoint):
    HITS = 3                    # your hits on the boss, by gun or knife, that bring up the next spot
    SAME_SHOT = 0.05            # seconds: the pellets of one shotgun blast are one hit

    def __init__(self, boss):
        super().__init__(boss)
        self.hits = 0
        self.last_hit = -1.0

    def jump(self):
        super().jump()
        self.cooldown = math.inf
        self.hits = 0
        self.last_hit = self.boss.world.stats["time"]       # the critical hit isn't one of the 3

    def count_hit(self):
        now = self.boss.world.stats["time"]
        if self.ready or now - self.last_hit < self.SAME_SHOT:
            return
        self.last_hit = now
        self.hits += 1
        if self.hits >= self.HITS:
            self.cooldown = 1e-6            # tick() brings it back, with its flash, on the next step


_hit_by_bullet, _take_damage = BossZombie.hit_by_bullet, BossZombie.take_damage


def hit_by_bullet(self, bullet):
    blocked = _hit_by_bullet(self, bullet)
    if bullet.owner == "player":            # turrets don't count
        self.crit.count_hit()
    return blocked


def take_damage(self, amount, from_angle=None, knock=0.0, kind="bullet", pierce_armor=False):
    _take_damage(self, amount, from_angle, knock, kind, pierce_armor)
    if kind == "melee":
        self.crit.count_hit()


BossZombie.hit_by_bullet, BossZombie.take_damage = hit_by_bullet, take_damage
zombies.CritPoint = HitCritPoint
