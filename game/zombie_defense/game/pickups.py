"""Things zombies drop: coins, ammo boxes and weapons."""
import math
import random

from .entity import Entity, SpriteItem
from .weapons import WEAPON_CLASSES


class Pickup(Entity):
    life = 30.0
    collect_radius = 20.0
    magnet_radius = 0.0

    def __init__(self, world, x, y, scatter=60.0):
        super().__init__(world, x, y)
        a = random.uniform(0, math.tau)
        sp = random.uniform(0.3, 1.0) * scatter
        self.vx, self.vy = math.cos(a) * sp, math.sin(a) * sp
        self.age = 0.0
        self.sprite = SpriteItem(world, "pickup")

    def image(self):
        raise NotImplementedError

    def collect(self, player):
        """Return True when the pickup was taken."""
        raise NotImplementedError

    def update(self, dt):
        self.age += dt
        if self.age > self.life:
            self.remove()
            return
        k = max(0.0, 1.0 - 5 * dt)
        self.vx *= k
        self.vy *= k
        self.x += self.vx * dt
        self.y += self.vy * dt
        p = self.world.player
        if not p.alive_player:
            return
        d = math.hypot(p.x - self.x, p.y - self.y)
        if self.magnet_radius and d < self.magnet_radius and self.age > 0.3:
            pull = 320 * dt
            self.x += (p.x - self.x) / max(d, 1) * pull
            self.y += (p.y - self.y) / max(d, 1) * pull
        if d < self.collect_radius and self.age > 0.25 and self.collect(p):
            self.remove()

    def render(self):
        if not self.alive:
            return
        left = self.life - self.age
        if left < 5 and int(left * 8) % 2 == 0:       # blink before vanishing
            self.sprite.hide()
            return
        bob = math.sin(self.age * 5) * 2
        self.sprite.set(self.image(), self.x, self.y + bob)

    def remove(self):
        super().remove()
        self.sprite.delete()


class CoinPickup(Pickup):
    magnet_radius = 75.0

    def __init__(self, world, x, y, value, life=None, recovered=False):
        super().__init__(world, x, y, scatter=90.0 if recovered else 60.0)
        self.value = value
        self.recovered = recovered      # coins you dropped when you died
        if life is not None:
            self.life = life

    def image(self):
        if self.value >= 25:
            return self.world.assets.img("coinbag")
        return self.world.assets.img("coin_%d" % (int(self.age * 8) % 4))

    def collect(self, player):
        if self.recovered:
            self.world.coins += self.value          # your own coins: not counted as earned
        else:
            self.world.add_coins(self.value)
        self.world.audio.sfx("coin")
        self.world.effects.text(self.x - 8, self.y - 20, "+%d" % self.value, (255, 210, 70), 0.7)
        return True


class AmmoPickup(Pickup):
    def image(self):
        return self.world.assets.img("ammobox")

    def collect(self, player):
        # the gun in your hands first, otherwise any main weapon that is short
        hungry = [g for g in player.mains() if g.needs_ammo()]
        if not hungry:
            return False
        w = player.weapon if player.weapon in hungry else hungry[0]
        w.add_ammo(max(5, w.mag_size))
        self.world.audio.sfx("ammo_pickup")
        self.world.effects.text(self.x - 20, self.y - 20, "+AMMO", (150, 230, 120), 0.8)
        return True


class BandagePickup(Pickup):
    """A small heal dropped by zombies. Left on the ground if you are at full health."""

    heal = 25

    def image(self):
        return self.world.assets.img("bandage")

    def collect(self, player):
        if player.hp >= player.max_hp:
            return False
        player.hp = min(player.max_hp, player.hp + self.heal)
        self.world.audio.sfx("heal")
        self.world.effects.text(self.x - 14, self.y - 20, "+%d HP" % self.heal, (240, 110, 110), 0.8)
        return True


class GrenadePickup(Pickup):
    """A grenade dropped by a zombie. You carry up to 3."""

    MAX = 3

    def image(self):
        return self.world.assets.img("grenade")

    def collect(self, player):
        if player.grenades >= self.MAX:
            return False
        player.grenades += 1
        self.world.audio.sfx("ammo_pickup")
        self.world.effects.text(self.x - 30, self.y - 20, "+GRENADE", (200, 220, 120), 0.8)
        return True


class VestPickup(Pickup):
    """Body armor, sometimes dropped by tough zombies. Left on the ground if yours is full."""

    def image(self):
        return self.world.assets.img("vest")

    def collect(self, player):
        if not player.wear_vest():
            return False
        self.world.audio.sfx("weapon_pickup")
        self.world.effects.text(self.x - 20, self.y - 20, "+%d ARMOR" % player.vest_armor,
                                (138, 180, 232), 0.8)
        return True


class LootBoxPickup(Pickup):
    """A rare crate. Walk over it to open it: it gives one random thing from the
    camp shop. Weapons are the rarest prize; things you can't carry any more of
    are left out of the draw."""

    life = 35.0
    collect_radius = 22.0
    CAMP_REPAIR = 150
    # prize: weight (weapons are rare, the sniper rarest)
    PRIZES = {"grenade": 30, "medkit": 24, "repair": 22, "vest": 18, "holster": 3,
              "smg": 4, "shotgun": 3, "rifle": 2, "sniper": 1, "lmg": 1}

    def __init__(self, world, x, y):
        super().__init__(world, x, y, scatter=20)
        self.glow = world.new_item("oval", "pickup", outline="#d080ff", width=2)

    def image(self):
        return self.world.assets.img("lootbox")

    def prizes(self, player):
        w = self.world
        ok = dict(self.PRIZES)
        if player.grenades >= GrenadePickup.MAX:
            ok.pop("grenade")
        if player.medkits >= player.max_medkits:
            ok.pop("medkit")
        if player.armor >= player.max_armor:
            ok.pop("vest")
        if w.camp.hp >= w.camp.max_hp:
            ok.pop("repair")
        if player.holster:
            ok.pop("holster")
        return ok

    def collect(self, player):
        w = self.world
        options = self.prizes(player)
        prize = random.choices(list(options), list(options.values()))[0]
        if prize == "grenade":
            player.grenades += 1
            label = "GRENADE"
        elif prize == "medkit":
            player.medkits += 1
            label = "MEDKIT - H TO USE"
        elif prize == "vest":
            player.wear_vest()
            label = "BODY ARMOR +%d" % player.vest_armor
        elif prize == "repair":
            w.camp.repair(self.CAMP_REPAIR)
            label = "CAMP REPAIRED +%d" % self.CAMP_REPAIR
        elif prize == "holster":
            player.holster = True
            label = "HOLSTER - CARRY 2 MAIN GUNS"
        else:
            cls = WEAPON_CLASSES[prize]
            w.pickups.append(WeaponPickup(w, self.x, self.y, prize,
                                          {"mag": cls.mag_size, "reserve": cls.reserve_max or 0}))
            label = cls.name + " - PRESS E"
        w.audio.sfx("loot_open")
        w.effects.sparks(self.x, self.y, 14, "#e0a0ff")
        w.effects.text(self.x - 70, self.y - 30, "LOOT: " + label, (220, 160, 255), 1.6)
        return True

    def render(self):
        super().render()
        if self.alive:
            r = 15 + math.sin(self.age * 5) * 3
            x, y = self.x + self.world.ox, self.y + self.world.oy
            self.world.canvas.coords(self.glow, x - r, y - r, x + r, y + r)

    def remove(self):
        super().remove()
        self.world.canvas.delete(self.glow)


class WeaponPickup(Pickup):
    """A dropped gun. Walk over it and press E to swap it with your main weapon."""

    life = 40.0
    collect_radius = 26.0

    def __init__(self, world, x, y, key, state=None):
        super().__init__(world, x, y, scatter=20)
        self.key = key
        cls = WEAPON_CLASSES[key]
        self.state = state or {"mag": cls.mag_size, "reserve": (cls.reserve_max or 0) // 2}
        self.glow = world.new_item("oval", "pickup", outline="#ffe070", width=2)

    def image(self):
        return self.world.assets.img("wicon_" + self.key)

    @property
    def name(self):
        return WEAPON_CLASSES[self.key].name

    def collect(self, player):
        return False                    # taken with E through World.interaction

    def take(self, player):
        old = player.give_weapon(self.key, self.state)
        self.world.audio.sfx("weapon_pickup")
        self.world.effects.text(self.x - 40, self.y - 26, self.name, (255, 230, 120), 1.2)
        if old is not None:
            self.world.pickups.append(WeaponPickup(self.world, player.x, player.y, old.key,
                                                   old.to_dict()))
        self.remove()

    def render(self):
        super().render()
        if self.alive:
            r = 16 + math.sin(self.age * 4) * 3
            x, y = self.x + self.world.ox, self.y + self.world.oy
            self.world.canvas.coords(self.glow, x - r, y - r, x + r, y + r)

    def remove(self):
        super().remove()
        self.world.canvas.delete(self.glow)
