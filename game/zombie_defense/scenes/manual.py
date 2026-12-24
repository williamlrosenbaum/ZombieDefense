"""Illustrated instruction manual, flipped like a booklet."""
from .. import config as C
from ..engine.scene import Scene
from ..engine.ui import Text, Panel, dim_image
from ..game.defenses import PHASES
from ..game.weapons import WEAPON_CLASSES, Knife

G, W, D, R, B = C.UI_GOLD, C.UI_TEXT, C.UI_DIM, C.UI_RED, C.UI_GREEN


def _weapon_rows(keys, knife=False):
    rows = []
    for key in keys:
        cls = WEAPON_CLASSES[key]
        carry = "UNLIMITED" if cls.reserve_max is None else "%d" % cls.reserve_max
        price = "STARTER" if cls.price == 0 else "$%d" % cls.price
        rows.append(("wicon3_" + key, [
            ("%s   %s" % (cls.name, price), G),
            (cls.description, W),
            ("MAG %d  CARRY %s  DMG %d%s" % (cls.mag_size, carry, cls.damage,
                                              " X%d" % cls.pellets if cls.pellets > 1 else ""), D),
        ]))
    if knife:
        rows.append(("wicon3_knife", [("KNIFE   ALWAYS READY", G),
                                      ("F OR RIGHT CLICK. HIGH DAMAGE, VERY SHORT RANGE.", W),
                                      ("DMG %d. SLASHES EVERYTHING IN FRONT OF YOU." % Knife.damage,
                                       D)]))
    return rows


def _defense_rows():
    icons = ["icon_claymore", "icon_strap", "icon_turret_3", "icon_turret_4", "icon_turret_5"]
    rows = []
    for icon, phase in zip(icons, PHASES):
        rows.append((icon, [("%d. %s   $%d" % (phase.level, phase.name, phase.cost), G),
                            (phase.description, W)]))
    return rows


PAGES = [
    ("THE STORY", [
        ("portrait_player", [
            ("THE DEAD ROSE AND THE CITIES FELL. YOU MADE CAMP", W),
            ("IN A QUIET MEADOW, SLEPT, AND WOKE TO A HORDE", W),
            ("COMING DOWN THE OLD ROAD.", W),
            ("", W),
            ("HALFWAY THROUGH THE FIRST NIGHT, RANGER KATE RADIOS", B),
            ("FROM RIDGE STATION: HOLD OUT AND HER CHOPPER WILL", B),
            ("FLY YOU OUT. BUT ON THE LAST NIGHT HER RADIO IS DEAD.", B),
            ("A SHORT SCENE PLAYS ON THE WAY TO EACH NEW MAP.", D),
            ("", W),
            ("ZOMBIES FOLLOW THE ROAD AND TEAR UP YOUR CAMP.", W),
            ("", W),
            ("SURVIVE EVERY WAVE TO CLEAR A MAP:", G),
            ("CLEAR A MAP TO UNLOCK THE NEXT ONE.", G),
            ("IF THE CAMP FALLS, THE GAME IS OVER.", R),
            ("", W),
            ("IF YOU GO DOWN YOU RESPAWN AT CAMP IN 5 SECONDS,", W),
            ("BUT DROP A QUARTER OF YOUR COINS WHERE YOU FELL.", W),
            ("RUN BACK WITHIN 30 SECONDS TO PICK THEM UP.", W),
            ("", W),
            ("IN THE FOREST AND THE WASTELAND, A TUNNEL BREAKS", R),
            ("OPEN IN THE LATER WAVES. ZOMBIES CLIMB OUT OF IT", R),
            ("AND SKIP MOST OF THE ROAD.", R),
        ]),
    ]),
    ("CONTROLS", [
        (None, [
            ("W A S D / ARROWS ........ MOVE", W),
            ("MOUSE ................... AIM", W),
            ("LEFT CLICK .............. SHOOT", W),
            ("R ....................... RELOAD", W),
            ("1 ....................... PISTOL", W),
            ("2 ....................... OTHER WEAPON", W),
            ("3 ....................... 2ND WEAPON (HOLSTER)", W),
            ("F / RIGHT CLICK ......... KNIFE", W),
            ("H ....................... USE A MEDKIT", W),
            ("G ....................... THROW A GRENADE", W),
            ("HOLD E .................. BUILD / UPGRADE", W),
            ("E ....................... PICK UP A WEAPON", W),
            ("B (IN CAMP) ............. SHOP", W),
            ("ENTER ................... START WAVE EARLY", W),
            ("ESC ..................... PAUSE", W),
            ("F12 ..................... SCREENSHOT", D),
        ]),
    ]),
    ("WEAPONS  1/2", _weapon_rows(("pistol", "smg", "shotgun", "rifle"))),
    ("WEAPONS  2/2", _weapon_rows(("sniper", "lmg"), knife=True)),
    ("ZOMBIES  1/2", [
        ("portrait_basic", [("WALKER", G), ("SLOW AND WEAK. MAY DROP A FEW COINS.", W)]),
        ("portrait_ranged", [("SPITTER", G), ("SPITS ACID AT YOU FROM THE ROAD.", W)]),
        ("portrait_crawler", [("CRAWLER", G), ("TOO LOW TO SET OFF CLAYMORES OR", W),
                              ("SHOTGUN TRAPS. ONLY TURRETS AND YOU CAN HIT IT.", W)]),
        ("portrait_fast", [("RUNNER", G), ("VERY FAST, LOW HEALTH. COMES IN PACKS.", W)]),
        ("portrait_bomber", [("BOMBER", G), ("RUNS AT A TURRET OR TRAP AND BLOWS IT UP.", W),
                             ("SHOOT IT EARLY - IT EXPLODES WHERE IT STANDS.", W)]),
    ]),
    ("ZOMBIES  2/2", [
        ("portrait_bloater", [("BLOATER", G), ("STAYS ON THE ROAD. BURSTS WHEN KILLED, HURTING", W),
                              ("EVERYTHING NEARBY - ZOMBIES AND YOU.", W),
                              ("BIG DAMAGE IF IT REACHES THE CAMP.", W)]),
        ("portrait_beefy", [("BRUTE", G), ("SLOW, HUGE HEALTH, HITS VERY HARD. STAYS ON", W),
                            ("THE ROAD - LET TURRETS AND TRAPS WEAR IT DOWN.", W)]),
        ("portrait_riot", [("RIOT", G), ("ITS SHIELD (SILVER BAR) BLOCKS SHOTS FROM THE", W),
                           ("FRONT. IT STAYS ON THE ROAD: FLANK IT, SHOOT", W),
                           ("THE SHIELD DOWN, OR BREAK IT WITH ONE SNIPER SHOT.", W)]),
        ("armor", [("ARMOR", G), ("ANY ZOMBIE MAY WEAR ARMOR IN LATER WAVES. THE", W),
                   ("BLUE BAR MUST BREAK FIRST. MORE COINS.", W)]),
    ]),
    ("BOSSES", [
        ("portrait_boss", [("ABOMINATION", R), ("RAISES A ZOMBIE EVERY 5 SECONDS AS IT WALKS.", W),
                           ("HITS HARD UP CLOSE. OFTEN DROPS A WEAPON.", W)]),
        ("portrait_queen", [("BROOD QUEEN", B), ("STAYS ON THE ROAD AND LAUNCHES SLOW ORBS THAT", W),
                            ("HUNT YOU FOR 4 SECONDS, THEN FIZZLE OUT. SHOOT", W),
                            ("THEM, OUTRUN THEM OR HIDE. EACH HITS FOR 30.", W)]),
        ("crit_0", [("WEAK SPOT", G), ("EVERY BOSS HAS A GLOWING TARGET. HIT IT FOR 4X", W),
                     ("DAMAGE. IT VANISHES FOR 3 SECONDS, THEN COMES", W),
                     ("BACK SOMEWHERE ELSE ON THE BODY.", W)]),
        (None, [("COVER WALLS STOP EVERY SHOT - THEIRS AND YOURS.", B)]),
    ]),
    ("DEFENSES", [(None, [("STAND ON A YELLOW PAD BESIDE THE ROAD AND HOLD E.", W),
                          ("EACH UPGRADE REPLACES THE LAST ONE AND COSTS MORE.", D),
                          ("BOMBERS BREAK DEFENSES. HOLD E ON A DAMAGED ONE", B),
                          ("TO REPAIR IT FOR $50 - IT MUST BE FIXED BEFORE UPGRADING.", B)])]
     + _defense_rows()),
    ("CAMP AND COINS", [
        ("tent_icon", [("THE CAMP", G), ("STAND IN CAMP TO HEAL. STAY 5 SECONDS TO", W),
                       ("REFILL YOUR WEAPON'S AMMO. PRESS B TO SHOP.", W)]),
        ("coin_0", [("COINS", G), ("ZOMBIES DROP COINS. WALK OVER THEM BEFORE", W),
                    ("THEY VANISH. EVERY CLEARED WAVE PAYS A BONUS.", W)]),
        (None, [("YOUR GAME SAVES AT THE START OF EVERY BUILD PHASE.", B)]),
    ]),
    ("DROPS AND ITEMS", [
        ("lootbox3", [("LOOT BOX", G), ("RARE - TOUGH ZOMBIES DROP MORE, BOSSES ALWAYS.", W),
                      ("WALK OVER IT FOR A RANDOM SHOP ITEM. GUNS ARE RAREST.", W)]),
        ("ammobox", [("AMMO BOXES", G), ("SOMETIMES DROPPED. ADDS A MAGAZINE.", W)]),
        ("bandage", [("HEALTH", G), ("BANDAGES SOMETIMES DROP: +25 HEALTH. BUY UP TO", W),
                     ("2 MEDKITS IN THE SHOP - PRESS H TO HEAL TO FULL.", W)]),
        ("grenade", [("GRENADES", G), ("CARRY UP TO 3. G THROWS ONE AT THE CURSOR. BUY", W),
                     ("THEM IN THE SHOP OR FIND THEM. THEY HURT YOU TOO.", W)]),
        ("vest3", [("BODY ARMOR", G), ("TAKES DAMAGE BEFORE YOUR HEALTH. +50 EACH, UP TO", W),
                   ("100. FROM THE SHOP, LOOT BOXES AND TOUGH ZOMBIES.", W)]),
    ]),
    ("ARCADE MODE", [
        (None, [
            ("PICK ARCADE ON THE TITLE SCREEN. EVERY MAP IS OPEN.", G),
            ("", W),
            ("THERE ARE NO WAVES. ZOMBIES KEEP COMING AND IT", W),
            ("KEEPS GETTING HARDER: FASTER, TOUGHER AND MORE OF", W),
            ("THEM, WITH A BOSS EVERY FEW MINUTES.", W),
            ("", W),
            ("EVERY KILL GIVES XP AT ONCE. TOUGHER ZOMBIES GIVE", W),
            ("MORE, ARMOR ADDS HALF AGAIN, AND THEY ARE WORTH", W),
            ("MORE THE LONGER YOU LAST.", W),
            ("", W),
            ("ZOMBIES DROP 50% MORE COINS AND TWICE THE LOOT BOXES,", G),
            ("AND EVERY 2500 XP A LOOT BOX DROPS AT YOUR FEET.", G),
            ("EVERY GUN HAS UNLIMITED SPARE AMMO - JUST RELOAD.", G),
            ("WALKER 10   RUNNER 15   CRAWLER 15   SPITTER 20", D),
            ("BLOATER 30   BOMBER 35   BRUTE 50   RIOT 60", D),
            ("ABOMINATION 500   BROOD QUEEN 750", D),
            ("", W),
            ("WHEN THE CAMP FALLS, YOUR XP IS YOUR SCORE.", B),
            ("THE TOP 5 RUNS ON EACH MAP ARE SAVED. ADD YOUR NAME!", B),
        ]),
    ]),
    ("SURVIVAL TIPS", [
        (None, [
            ("- BUILD CLAYMORES EARLY. THEY ARE CHEAP AND STRONG.", W),
            ("- CRAWLERS SLIP UNDER TRAPS. HAVE A TURRET READY.", W),
            ("- RUNNERS COME IN PACKS. DON'T STAND IN THE OPEN.", W),
            ("- NEVER KNIFE A BLOATER.", W),
            ("- USE THE BUILD PHASE TO GRAB COINS AND RESUPPLY.", W),
            ("- PRESS ENTER TO START A WAVE EARLY IF YOU ARE READY.", W),
            ("- A DROPPED WEAPON KEEPS ITS AMMO. SWAP WITH E.", W),
            ("- SAVE COINS FOR CAMP REPAIRS BEFORE BOSS WAVES.", W),
            ("- SHOOT BOMBERS IN A CROWD. THE BLAST HITS ZOMBIES TOO.", W),
            ("- ONCE THE TUNNEL OPENS, GUARD THE TRAIL OUT OF IT.", W),
        ]),
    ]),
]


class ManualScene(Scene):
    transparent = True

    def enter(self):
        self.page = 0
        tags = self.tags()
        self.image(0, 0, dim_image(240, (12, 16, 30)))
        Panel(self.canvas, tags, 40, 30, C.SCREEN_W - 80, C.SCREEN_H - 60)
        Text(self.canvas, tags, C.SCREEN_W // 2, C.SCREEN_H - 66,
             "A/D OR ARROWS: TURN PAGE    ESC: CLOSE", C.UI_DIM, 2, "n")
        self.page_tag = self.tag + "_page"
        self.show_page()

    def show_page(self):
        self.canvas.delete(self.page_tag)
        tags = (self.tag, self.page_tag)
        title, rows = PAGES[self.page]
        a = self.app.assets
        Text(self.canvas, tags, C.SCREEN_W // 2, 56, title, G, 4, "n", gradient=True)
        Text(self.canvas, tags, C.SCREEN_W - 70, 60, "%d/%d" % (self.page + 1, len(PAGES)), D, 2,
             "ne")
        Text(self.canvas, tags, 70, 60, "MANUAL", D, 2)
        y = 130
        for icon, lines in rows:
            x = 100
            if icon:
                name = icon
                if icon == "armor":
                    name = "portrait_riot_armor"
                img = a.img(name)
                self.canvas.create_image(150, y + 6, image=img, anchor="n", tags=tags)
                x = 230
            for text, color in lines:
                if text:
                    Text(self.canvas, tags, x, y, text, color, 2)
                y += 24
            y += 22 if icon else 10
            if icon and len(lines) < 3:
                y += 24 * (3 - len(lines))

    def update(self, dt):
        inp = self.input
        if inp.hit("escape") or inp.mouse_hit(3):
            self.app.pop()
            return
        step = 0
        if inp.typed_any("right", "d", "space", "return") or inp.mouse_hit(1):
            step = 1
        elif inp.typed_any("left", "a"):
            step = -1
        if step:
            new = max(0, min(len(PAGES) - 1, self.page + step))
            if new != self.page:
                self.page = new
                self.audio.sfx("page")
                self.show_page()
