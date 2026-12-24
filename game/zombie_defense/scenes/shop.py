"""Camp shop: buy weapons and camp repairs. The world keeps running while it is open."""
import math

from .. import config as C
from ..engine.ui import Text, Panel, Menu, MenuItem, wrap
from ..game.weapons import WEAPON_CLASSES, MAIN_WEAPONS

MEDKIT_COST = 100
MEDKIT_MAX = 2                  # medkits you can carry
VEST_COST = 200
GRENADE_COST = 75
GRENADE_MAX = 3
HOLSTER_COST = 1200               # second main-weapon slot, once per run
REPAIR_COST = 150
REPAIR_AMOUNT = 150


class ShopOverlay:
    def __init__(self, scene):
        self.scene = scene
        self.world = scene.world
        self.tag = scene.tag + "_shop"
        tags = (scene.tag, self.tag)
        c = scene.canvas
        x, y, w, h = C.SCREEN_W // 2 - 320, 106, 640, 498
        Panel(c, tags, x, y, w, h)
        Text(c, tags, C.SCREEN_W // 2, y + 18, "CAMP SHOP", C.UI_GOLD, 4, "n")
        self.coins = Text(c, tags, x + w - 24, y + 24, "", C.UI_GOLD, 2, "ne")
        Text(c, tags, x + 24, y + h - 28, "B / ESC: CLOSE   - ZOMBIES DO NOT WAIT!", C.UI_DIM, 2)
        self.keys = list(MAIN_WEAPONS) + ["holster", "grenade", "medkit", "vest", "repair", "close"]
        items = [MenuItem(self.label(k), lambda k=k: self.buy(k)) for k in self.keys]
        self.menu = Menu(scene, x + 60, y + 74, items, spacing=27, scale=2,
                         on_move=lambda i: self.describe(), tags=tags)
        self.icon = c.create_image(x + w - 40, y + 90, anchor="ne", tags=tags)
        self.desc_w = w - 64                        # long descriptions wrap onto a second line
        self.desc = Text(c, tags, x + 32, y + 374, "", C.UI_TEXT, 2)
        self.stats = Text(c, tags, x + 32, y + 422, "", C.UI_DIM, 2)
        self.msg = Text(c, tags, C.SCREEN_W // 2, y + 446, "", C.UI_RED, 2, "n")
        self.msg_t = 0.0
        self.describe()

    def label(self, key):
        if key == "close":
            return "CLOSE"
        if key == "holster":
            owned = self.world.player.holster
            return "HOLSTER - 2ND MAIN WEAPON   %s" % ("(OWNED)" if owned else "$%d" % HOLSTER_COST)
        if key == "grenade":
            return "GRENADE (CARRY, G TO THROW)   $%d" % GRENADE_COST
        if key == "medkit":
            return "MEDKIT (CARRY, H TO USE)   $%d" % MEDKIT_COST
        if key == "vest":
            return "BODY ARMOR +%d   $%d" % (self.world.player.vest_armor, VEST_COST)
        if key == "repair":
            return "REPAIR CAMP +%d HP" % REPAIR_AMOUNT + "   $%d" % REPAIR_COST
        cls = WEAPON_CLASSES[key]
        p = self.world.player
        owned = p.carries(key)
        return "%s   %s" % (cls.name, "(OWNED)" if owned else "$%d" % cls.price)

    def describe(self):
        key = self.keys[self.menu.index]
        c = self.scene.canvas
        a = self.scene.app.assets
        if key in WEAPON_CLASSES:
            cls = WEAPON_CLASSES[key]
            c.itemconfigure(self.icon, image=a.img("wicon3_" + key))
            self.desc.set(wrap(cls.description, 2, self.desc_w))
            self.stats.set("DMG %d%s  MAG %d  CARRY %d  RANGE %d" % (
                cls.damage, " X%d" % cls.pellets if cls.pellets > 1 else "", cls.mag_size,
                cls.reserve_max or 0, cls.range))
        elif key == "holster":
            c.itemconfigure(self.icon, image=a.img("wicon3_rifle"))
            self.desc.set("CARRY TWO MAIN WEAPONS. PRESS 3 FOR THE SECOND.")
            self.stats.set("LASTS FOR THE WHOLE RUN")
        elif key == "grenade":
            c.itemconfigure(self.icon, image=a.img("grenade3"))
            self.desc.set("PRESS G TO THROW AT THE CURSOR. HURTS YOU TOO!")
            self.stats.set("CARRYING %d / %d" % (self.world.player.grenades, GRENADE_MAX))
        elif key == "medkit":
            c.itemconfigure(self.icon, image=a.img("medkit3"))
            p = self.world.player
            self.desc.set("PRESS H ANYWHERE TO HEAL TO FULL.")
            self.stats.set("CARRYING %d / %d" % (p.medkits, MEDKIT_MAX))
        elif key == "vest":
            c.itemconfigure(self.icon, image=a.img("vest3"))
            p = self.world.player
            self.desc.set("TAKES THE DAMAGE BEFORE YOUR HEALTH DOES.")
            self.stats.set("ARMOR %d / %d" % (math.ceil(p.armor), p.max_armor))
        elif key == "repair":
            c.itemconfigure(self.icon, image=a.img("tent_icon"))
            camp = self.world.camp
            self.desc.set("PATCH UP THE CAMP.")
            self.stats.set("CAMP HP %d / %d" % (camp.hp, camp.max_hp))
        else:
            c.itemconfigure(self.icon, image="")
            self.desc.set("")
            self.stats.set("")

    def flash(self, text, color=C.UI_RED):
        self.msg.set(text, color)
        self.msg_t = 1.5

    def buy(self, key):
        w = self.world
        p = w.player
        if key == "close":
            self.scene.toggle_shop()
            return
        if key == "holster":
            if p.holster:
                self.flash("YOU ALREADY HAVE THE HOLSTER")
                return
            if w.coins < HOLSTER_COST:
                self.flash("NOT ENOUGH COINS")
                self.scene.audio.sfx("denied")
                return
            w.coins -= HOLSTER_COST
            p.holster = True
            self.scene.audio.sfx("weapon_pickup")
            self.flash("HOLSTER BOUGHT - YOUR NEXT GUN GOES IN SLOT 3", C.UI_GREEN)
            self.refresh_labels()
            return
        if key == "grenade":
            if p.grenades >= GRENADE_MAX:
                self.flash("YOU CAN ONLY CARRY %d GRENADES" % GRENADE_MAX)
                return
            if w.coins < GRENADE_COST:
                self.flash("NOT ENOUGH COINS")
                self.scene.audio.sfx("denied")
                return
            w.coins -= GRENADE_COST
            p.grenades += 1
            self.scene.audio.sfx("ammo_pickup")
            self.flash("BOUGHT A GRENADE - PRESS G TO THROW", C.UI_GREEN)
            self.describe()
            return
        if key == "medkit":
            if p.medkits >= MEDKIT_MAX:
                self.flash("YOU CAN ONLY CARRY %d MEDKITS" % MEDKIT_MAX)
                return
            if w.coins < MEDKIT_COST:
                self.flash("NOT ENOUGH COINS")
                self.scene.audio.sfx("denied")
                return
            w.coins -= MEDKIT_COST
            p.medkits += 1
            self.scene.audio.sfx("ammo_pickup")
            self.flash("BOUGHT A MEDKIT - PRESS H TO USE", C.UI_GREEN)
            self.describe()
            return
        if key == "vest":
            if p.armor >= p.max_armor:
                self.flash("YOUR ARMOR IS ALREADY FULL")
                return
            if w.coins < VEST_COST:
                self.flash("NOT ENOUGH COINS")
                self.scene.audio.sfx("denied")
                return
            w.coins -= VEST_COST
            p.wear_vest()
            self.scene.audio.sfx("weapon_pickup")
            self.flash("BODY ARMOR ON", C.UI_GREEN)
            self.describe()
            return
        if key == "repair":
            if w.camp.hp >= w.camp.max_hp:
                self.flash("THE CAMP IS ALREADY AT FULL HEALTH")
                return
            if w.coins < REPAIR_COST:
                self.flash("NOT ENOUGH COINS")
                self.scene.audio.sfx("denied")
                return
            w.coins -= REPAIR_COST
            w.camp.repair(REPAIR_AMOUNT)
            self.scene.audio.sfx("build_done")
            self.flash("CAMP REPAIRED", C.UI_GREEN)
            self.describe()
            return
        cls = WEAPON_CLASSES[key]
        if p.carries(key):
            self.flash("YOU ALREADY CARRY THIS. STAND IN CAMP FOR AMMO.")
            return
        if w.coins < cls.price:
            self.flash("NOT ENOUGH COINS")
            self.scene.audio.sfx("denied")
            return
        w.coins -= cls.price
        p.give_weapon(key)
        self.scene.audio.sfx("weapon_pickup")
        self.flash("BOUGHT %s" % cls.name, C.UI_GREEN)
        self.refresh_labels()

    def refresh_labels(self):
        for i, k in enumerate(self.keys):
            self.menu.items[i].label = self.label(k)
        self.menu.refresh()
        self.describe()

    def update(self):
        self.coins.set("$%d" % self.world.coins)
        if self.msg_t > 0:
            self.msg_t -= C.STEP
            if self.msg_t <= 0:
                self.msg.set("")
        self.menu.update()

    def close(self):
        self.scene.canvas.delete(self.tag)
