"""What traps and turrets are worth in the demo. Their kills give less XP than yours. And late in a
run some zombies are hardened, with a purple ring around them: traps and turrets barely hurt those,
so no set of defenses, however good, does the shooting for you.

WaveDirector decides which zombies are hardened (web_waves.py). Importing this file switches it on."""
import web_levels
from zombie_defense.game.defenses import DefenseSpot
from zombie_defense.game.projectiles import Bullet
from zombie_defense.game.world import World
from zombie_defense.game.zombies import Zombie

DEFENSE_XP = 0.5                # a trap or turret kill is worth this much of yours
HARDENED = 0.05                 # the share of a trap's or turret's damage that gets through
RING = "#c060ff"
BANNER = ("HARDENED ZOMBIES", "PURPLE RING: TURRETS BARELY HURT THEM", (200, 130, 255), 3.5)

World.by_defense = False        # True while a trap or turret is doing the damage
Zombie.hardened = False
Zombie.hard_ring = None


def by_defense(act, always=True):
    """`act`, with whatever it hurts or kills put down to the defenses."""
    def wrapped(self, *args):
        w = self.world
        if not always and self.owner == "player":
            return act(self, *args)
        was = w.by_defense, w.xp_mult
        w.by_defense, w.xp_mult = True, DEFENSE_XP
        try:
            return act(self, *args)
        finally:
            w.by_defense, w.xp_mult = was
    return wrapped


_take_damage, _render, _remove = Zombie.take_damage, Zombie.render, Zombie.remove


def take_damage(self, amount, *args, **kwargs):
    if self.hardened and self.world.by_defense:
        amount *= HARDENED
    _take_damage(self, amount, *args, **kwargs)


def render(self):
    _render(self)
    if self.hardened and self.alive:
        if self.hard_ring is None:
            self.hard_ring = self.world.new_item("oval", "decal", fill="", outline=RING, width=3)
        r, x, y = self.radius + 5, self.x + self.world.ox, self.y + self.world.oy
        self.world.canvas.coords(self.hard_ring, x - r, y - r, x + r, y + r)


def remove(self):
    _remove(self)
    if self.hard_ring is not None:
        self.world.canvas.delete(self.hard_ring)
        self.hard_ring = None


DefenseSpot.update = by_defense(DefenseSpot.update)
Bullet.update = by_defense(Bullet.update, always=False)
web_levels.Upgrades.shock = by_defense(web_levels.Upgrades.shock)
Zombie.take_damage, Zombie.render, Zombie.remove = take_damage, render, remove
