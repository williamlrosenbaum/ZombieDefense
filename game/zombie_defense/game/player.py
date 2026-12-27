"""The survivor controlled by the player."""
import math

from .entity import Entity, SpriteItem, segment_hits_circle
from .weapons import Pistol, Knife, make_weapon


class Player(Entity):
    radius = 11.0
    speed = 155.0
    max_hp = 100
    respawn_time = 5.0
    max_armor = 100
    vest_armor = 50                 # what one body armor vest adds
    max_medkits = 2                 # medkits you can carry

    def __init__(self, world, x, y):
        super().__init__(world, x, y)
        self.hp = self.max_hp
        self.armor = 0.0                # body armor: takes the damage before your health does
        self.aim = 0.0
        self.moving = False
        self.pistol = Pistol()
        self.main = None                # SMG / shotgun / rifle / sniper or None
        self.main2 = None               # second main weapon (needs the holster)
        self.holster = False            # bought once per run at the camp shop
        self.slot = 1                   # 1 = pistol, 2 = main weapon, 3 = second main
        self.knife = Knife()
        self.medkits = 0                # bought at the camp shop, used with H
        self.grenades = 0               # bought or dropped, thrown with G
        self.grenade_cd = 0.0
        self.switch_time = 0.0
        self.respawn_left = 0.0
        self.hurt_flash = 0.0
        self.controls_locked = False    # shop open etc.
        self.step_t = 0.0
        self.recoil = 0.0
        self.sprite = SpriteItem(world, "actor")
        self.vest = SpriteItem(world, "actor")      # over it, while you wear body armor
        # sniper laser sight: a thin beam plus a dot where it lands
        self.laser = world.new_item("line", "projectile", fill="#ff2a2a", width=1)
        self.laser_dot = world.new_item("oval", "projectile", fill="#ff4040", outline="#ffb0b0")

    # ------------------------------------------------------------ weapons
    @property
    def weapon(self):
        if self.slot == 2 and self.main:
            return self.main
        if self.slot == 3 and self.main2:
            return self.main2
        return self.pistol

    def mains(self):
        """The main weapons being carried (zero, one or two)."""
        return [w for w in (self.main, self.main2) if w is not None]

    def carries(self, key):
        return any(w.key == key for w in self.mains())

    def select(self, slot):
        if (slot == 2 and self.main is None) or (slot == 3 and self.main2 is None):
            return
        if slot != self.slot:
            self.weapon.cancel_reload()
            self.slot = slot
            self.switch_time = 0.22
            self.world.audio.sfx("switch")

    def give_weapon(self, key, state=None):
        """Equip a new main weapon; returns the one it replaced (or None).

        It fills an empty main slot first (slot 3 needs the holster); with no empty
        slot it replaces the main weapon in your hands, or slot 2 if you hold the pistol.
        """
        if self.main is None:
            target = 2
        elif self.holster and self.main2 is None:
            target = 3
        elif self.slot in (2, 3) and self.weapon is not self.pistol:
            target = self.slot
        else:
            target = 2
        old = self.main if target == 2 else self.main2
        if old:
            old.cancel_reload()
        new = make_weapon(key, state)
        new.unlimited = self.world.mode == "arcade"     # arcade: no ammo to worry about
        if target == 2:
            self.main = new
        else:
            self.main2 = new
        self.slot = target
        self.switch_time = 0.22
        return old

    # ------------------------------------------------------------ damage
    def hurt(self, amount):
        if not self.alive_player:
            return
        if self.armor > 0:
            absorbed = min(self.armor, amount)
            self.armor -= absorbed
            amount -= absorbed
            self.world.effects.sparks(self.x, self.y, 4, "#8ab4e8")
            self.world.audio.sfx("armor_hit" if self.armor > 0 else "armor_break")
            if amount <= 0:
                return
        self.hp -= amount
        self.hurt_flash = 0.25
        self.world.audio.sfx("player_hurt")
        self.world.effects.blood(self.x, self.y, None, 4, "#b01818")
        self.world.add_shake(3)
        if self.hp <= 0:
            self.hp = 0
            self.die()

    def wear_vest(self):
        """Put on a vest. Returns False if the armor is already full."""
        if self.armor >= self.max_armor:
            return False
        self.armor = min(self.max_armor, self.armor + self.vest_armor)
        return True

    def die(self):
        self.armor = 0.0
        self.respawn_left = self.respawn_time
        self.world.audio.sfx("player_die")
        self.world.effects.blood(self.x, self.y, None, 14, "#b01818")
        lost = self.world.drop_death_coins(self.x, self.y)
        self.world.events.append(("player_dead", lost))
        self.hide()

    def hide(self):
        self.sprite.hide()
        self.vest.hide()

    @property
    def alive_player(self):
        return self.respawn_left <= 0

    def respawn(self):
        cx, cy = self.world.camp.x, self.world.camp.y
        self.x, self.y = cx, cy + 40
        self.hp = self.max_hp
        self.respawn_left = 0.0
        self.weapon.cancel_reload()
        self.world.events.append(("player_respawn", None))

    # ------------------------------------------------------------ update
    @property
    def pace(self):
        """How fast you walk right now."""
        return self.speed * self.weapon.move_mult       # the LMG slows you down

    def update(self, dt):
        inp = self.world.input
        self.hurt_flash = max(0.0, self.hurt_flash - dt)
        self.recoil = max(0.0, self.recoil - dt)
        if not self.alive_player:
            self.respawn_left -= dt
            if self.respawn_left <= 0:
                self.respawn()
            return
        self.pistol.update(dt)
        for w in self.mains():
            w.update(dt)
        self.knife.update(dt)
        self.switch_time = max(0.0, self.switch_time - dt)

        mx, my = inp.mouse
        self.aim = math.atan2(my - self.world.oy - self.y, mx - self.world.ox - self.x)
        if self.controls_locked:
            self.moving = False
            return

        dx = inp.axis(("a", "left"), ("d", "right"))
        dy = inp.axis(("w", "up"), ("s", "down"))
        self.moving = bool(dx or dy)
        if self.moving:
            n = math.hypot(dx, dy)
            self.x += dx / n * self.pace * dt
            self.y += dy / n * self.pace * dt
            self.x, self.y = self.world.map.resolve_circle(self.x, self.y, self.radius)
            self.step_t += dt

        if inp.hit("1"):
            self.select(1)
        if inp.hit("2"):
            self.select(2)
        if inp.hit("3"):
            self.select(3)
        if inp.hit("r"):
            self.weapon.start_reload(self.world)
        if inp.hit("h"):
            self.use_medkit()
        self.grenade_cd = max(0.0, self.grenade_cd - dt)
        if inp.hit("g"):
            self.throw_grenade()
        if inp.hit("f") or inp.mouse_hit(3):
            self.knife.swing(self)
        if self.switch_time <= 0:
            self.weapon.pull(self, inp.mouse_hit(1), inp.mouse_held(1))

    def use_medkit(self):
        if self.medkits <= 0 or self.hp >= self.max_hp:
            self.world.audio.sfx("denied")
            return
        self.medkits -= 1
        self.hp = self.max_hp
        self.world.audio.sfx("heal")
        self.world.effects.text(self.x - 30, self.y - 34, "HEALED", (240, 110, 110))

    def throw_grenade(self):
        if self.grenades <= 0 or self.grenade_cd > 0:
            if self.grenades <= 0:
                self.world.audio.sfx("denied")
            return
        from .projectiles import Grenade
        self.grenades -= 1
        self.grenade_cd = 0.6
        mx, my = self.world.input.mouse
        self.world.projectiles.append(Grenade(self.world, self.x, self.y,
                                              mx - self.world.ox, my - self.world.oy))
        self.world.audio.sfx("grenade_throw")

    def laser_end(self, x0, y0):
        """Where the sniper's laser stops: its range, a cover wall, or the first zombie."""
        w = self.weapon
        x1 = x0 + math.cos(self.aim) * w.range
        y1 = y0 + math.sin(self.aim) * w.range
        best = 1.0
        wall_t = self.world.map.wall_hit(x0, y0, x1, y1)
        if wall_t is not None:
            best = wall_t
        for z in self.world.zombies:
            if z.alive:
                t = segment_hits_circle(x0, y0, x1, y1, z.x, z.y, z.radius)
                if t is not None and t < best:
                    best = t
        return x0 + (x1 - x0) * best, y0 + (y1 - y0) * best

    def render_laser(self):
        c = self.world.canvas
        if not self.alive_player or self.weapon.key != "sniper" or self.controls_locked:
            c.coords(self.laser, -10, -10, -10, -10)
            c.coords(self.laser_dot, -10, -10, -10, -10)
            return
        x0 = self.x + math.cos(self.aim) * 24
        y0 = self.y + math.sin(self.aim) * 24
        x1, y1 = self.laser_end(x0, y0)
        ox, oy = self.world.ox, self.world.oy
        # dimmer while the bolt is being worked or the gun reloads
        ready = self.weapon.cooldown <= 0 and not self.weapon.reloading
        c.itemconfigure(self.laser, fill="#ff2a2a" if ready else "#7a2020")
        c.coords(self.laser, x0 + ox, y0 + oy, x1 + ox, y1 + oy)
        c.coords(self.laser_dot, x1 - 3 + ox, y1 - 3 + oy, x1 + 3 + ox, y1 + 3 + oy)

    def render(self):
        self.render_laser()
        if not self.alive_player:
            return
        a = self.world.assets
        bob = math.sin(self.step_t * 14) * 1.0 if self.moving else 0.0
        frame = int(self.step_t * 9) % 4 if self.moving else 0
        kick = -self.recoil * 40                  # up to 2.4 px back along the aim
        x = self.x + math.cos(self.aim) * kick
        y = self.y + math.sin(self.aim) * kick + bob
        self.sprite.set(a.rot("player_%s_%d" % (self.weapon.key, frame), self.aim), x, y)
        if self.armor > 0:
            self.vest.set(a.worn_vest(self.aim), x, y)
        else:
            self.vest.hide()

    def to_dict(self):
        return {"hp": self.hp, "pistol_mag": self.pistol.mag,
                "main": self.main.to_dict() if self.main else None, "slot": self.slot,
                "main2": self.main2.to_dict() if self.main2 else None, "holster": self.holster,
                "medkits": self.medkits, "grenades": self.grenades, "armor": self.armor}

    def load(self, data):
        self.hp = data.get("hp", self.max_hp)
        self.armor = data.get("armor", 0.0)
        self.pistol.mag = data.get("pistol_mag", self.pistol.mag_size)
        self.medkits = data.get("medkits", 0)
        self.grenades = data.get("grenades", 0)
        main = data.get("main")
        if main:
            self.main = make_weapon(main["key"], main)
        self.holster = data.get("holster", False)
        main2 = data.get("main2")
        if main2 and self.holster:
            self.main2 = make_weapon(main2["key"], main2)
        slot = data.get("slot", 1)
        if (slot == 2 and not self.main) or (slot == 3 and not self.main2):
            slot = 1
        self.slot = slot
