"""The words that differ in the web demo: its manual, build tips and pause note. The demo is
Arcade only, so there is no story, no waves and no ammo to look after. Pages that are the
same in both versions are taken from the game's own manual."""
from zombie_defense.game import hud
from zombie_defense.game.weapons import WEAPON_CLASSES
from zombie_defense.scenes import manual
from zombie_defense.scenes.manual import B, D, G, R, W
from zombie_defense.scenes.pause import PauseScene

_game = dict(manual.PAGES)


def _weapons(title):
    """The game's weapon page, minus the spare ammo numbers (it never runs out here)."""
    rows = []
    for icon, lines in _game[title]:
        cls = WEAPON_CLASSES.get(icon.replace("wicon3_", ""))
        if cls is not None:
            pellets = " X%d" % cls.pellets if cls.pellets > 1 else ""
            lines = lines[:2] + [("MAG %d  DMG %d%s" % (cls.mag_size, cls.damage, pellets), D)]
        rows.append((icon, lines))
    return title, rows


PAGES = [
    ("HOW TO PLAY", [
        ("portrait_player", [
            ("ZOMBIES FOLLOW THE ROAD TO YOUR CAMP. STOP THEM.", W),
            ("", W),
            ("THE LONGER YOU LAST, THE HARDER IT GETS. THEY COME", W),
            ("FASTER, TOUGHER AND IN BIGGER NUMBERS, WITH", W),
            ("MORE AND MORE BOSSES.", W),
            ("", W),
            ("SHOOT THEM, GRAB THEIR COINS, AND SPEND THE COINS", G),
            ("ON TRAPS, TURRETS AND BETTER GUNS.", G),
            ("", W),
            ("YOU HAVE 3 LIVES. THE RUN IS OVER WHEN THEY ARE", R),
            ("GONE, OR WHEN THE CAMP FALLS.", R),
            ("", W),
            ("GOING DOWN COSTS A LIFE. YOU RESPAWN AT CAMP IN 5", W),
            ("SECONDS, BUT DROP A QUARTER OF YOUR COINS.", W),
            ("RUN BACK WITHIN 30 SECONDS TO PICK THEM UP.", W),
            ("NOTHING CAN HURT YOU WHILE YOU BLINK.", G),
            ("", W),
            ("IN THE FOREST AND THE WASTELAND, A TUNNEL BREAKS", R),
            ("OPEN AFTER A FEW MINUTES. ZOMBIES CLIMB OUT OF IT", R),
            ("AND SKIP MOST OF THE ROAD.", R),
        ]),
    ]),
    ("YOUR SCORE", [
        (None, [
            ("YOUR XP IS YOUR SCORE. EVERY KILL GIVES XP AT ONCE.", G),
            ("", W),
            ("WALKER 10   RUNNER 15   CRAWLER 15   SPITTER 20", W),
            ("ALPHA 20   BLOATER 30   BOMBER 35   BRUTE 50   RIOT 60", W),
            ("ABOMINATION 500   BROOD QUEEN 750", W),
            ("", W),
            ("ARMOR ADDS HALF AGAIN, AND EVERY ZOMBIE IS WORTH", W),
            ("MORE THE LONGER YOU LAST.", W),
            ("KILLS BY TRAPS AND TURRETS GIVE HALF AS MUCH.", R),
            ("", W),
            ("THE SCORE COUNTS WHEN THE RUN IS OVER. QUITTING", B),
            ("EARLY DOES NOT SAVE IT. EACH PLAYER'S BEST RUN CAN", B),
            ("MAKE THE TOP 5 THAT ALL VISITORS SHARE.", B),
        ]),
    ]),
    ("UPGRADE TREES", [
        (None, [
            ("AS YOUR XP GOES UP, THE GAME HOLDS STILL AND YOU", W),
            ("CHOOSE ONE OF THREE CARDS: THE NEXT STEP IN TWO", W),
            ("TREES, OR SOMETHING TO USE RIGHT AWAY.", W),
            ("", W),
            ("1000, 5000, 12000, 20000 AND 30000 XP, THEN EVERY 10000.", G),
            ("", W),
            ("THE TREES ARE GUNNER, ENGINEER, SURVIVOR AND BRAWLER.", W),
            ("EACH HAS 5 STEPS, AND THE LAST IS A SPECIAL ABILITY.", W),
            ("", W),
            ("YOU CAN CLIMB EVERY TREE TO STEP 4, BUT ONLY ONE", R),
            ("TREE TO ITS END. IN A TREE, TAKING ONE OF TWO STEPS", R),
            ("LOCKS THE OTHER.", R),
            ("", W),
            ("WHAT YOU TAKE STAYS, EVEN IF YOU GO DOWN.", W),
            ("", W),
            ("THE PAUSE MENU SHOWS ALL THE TREES. SO DOES T.", B),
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
            ("T ....................... SEE THE UPGRADE TREES", W),
            ("ENTER ................... START THE ZOMBIES EARLY", W),
            ("ESC ..................... PAUSE AND OPTIONS", W),
        ]),
    ]),
    _weapons("WEAPONS  1/2"),
    _weapons("WEAPONS  2/2"),
    ("ZOMBIES  1/2", _game["ZOMBIES  1/2"]),
    ("ZOMBIES  2/2", _game["ZOMBIES  2/2"][:-1] + [
        ("armor", [("ARMOR", G), ("THE LONGER YOU LAST, THE MORE ZOMBIES WEAR ARMOR.", W),
                   ("THE BLUE BAR MUST BREAK FIRST. MORE COINS.", W)]),
        ("portrait_alpha", [("ALPHA", R), ("SHOWS UP ONCE YOU LAST LONG ENOUGH. A BIT FASTER", W),
                            ("THAN A WALKER, TWICE AS TOUGH AND HITS HARDER.", W)]),
    ]),
    ("BOSSES AND HARDENED ZOMBIES", [(icon, lines) if icon != "crit_0" else
                (icon, [("WEAK SPOT", G), ("EVERY BOSS HAS A GLOWING TARGET. HIT IT FOR 4X", W),
                        ("DAMAGE. IT VANISHES, THEN COMES BACK SOMEWHERE", W),
                        ("ELSE ONCE YOU HIT THE BOSS 3 MORE TIMES.", W)])
                for icon, lines in _game["BOSSES"]] + [
        ("portrait_basic", [("HARDENED", (200, 130, 255)),
                            ("LATE IN A RUN. A PURPLE RING MEANS TRAPS AND", W),
                            ("TURRETS BARELY HURT IT. SHOOT IT YOURSELF.", W)]),
    ]),
    ("DEFENSES", _game["DEFENSES"]),
    ("CAMP AND ITEMS", [
        ("tent_icon", [("THE CAMP", G), ("PRESS B IN CAMP TO SHOP FOR GUNS, GRENADES,", W),
                       ("MEDKITS AND CAMP REPAIRS. IT DOES NOT HEAL YOU.", W)]),
        ("coin_0", [("COINS", G), ("ZOMBIES DROP COINS. WALK OVER THEM BEFORE", W),
                    ("THEY VANISH.", W)]),
        ("lootbox3", [("LOOT BOX", G), ("RARE - TOUGH ZOMBIES DROP MORE, BOSSES ALWAYS.", W),
                      ("WALK OVER IT FOR A RANDOM SHOP ITEM. GUNS ARE RAREST.", W)]),
        ("bandage", [("HEALTH", G), ("BANDAGES SOMETIMES DROP: +25 HEALTH. BUY UP TO", W),
                     ("2 MEDKITS IN THE SHOP - PRESS H TO HEAL TO FULL.", W)]),
        ("grenade", [("GRENADES", G), ("CARRY UP TO 3. G THROWS ONE AT THE CURSOR. BUY", W),
                     ("THEM IN THE SHOP OR FIND THEM. THEY HURT YOU TOO.", W)]),
        ("vest3", [("BODY ARMOR", G), ("TAKES DAMAGE BEFORE YOUR HEALTH. +50 EACH, UP TO", W),
                   ("100. FROM THE SHOP, LOOT BOXES AND TOUGH ZOMBIES.", W)]),
    ]),
    ("SURVIVAL TIPS", [
        (None, [
            ("- BUILD CLAYMORES EARLY. THEY ARE CHEAP AND STRONG.", W),
            ("- SPARE AMMO NEVER RUNS OUT. RELOAD WHEN IT IS QUIET.", W),
            ("- CRAWLERS SLIP UNDER TRAPS. HAVE A TURRET READY.", W),
            ("- RUNNERS COME IN PACKS. DON'T STAND IN THE OPEN.", W),
            ("- NEVER KNIFE A BLOATER.", W),
            ("- ZOMBIES COME IN SURGES. USE THE LULLS TO REPAIR.", W),
            ("- KEEP SOME COINS FOR MEDKITS AND CAMP REPAIRS.", W),
            ("- SHOOT BOMBERS IN A CROWD. THE BLAST HITS ZOMBIES TOO.", W),
            ("- ONCE THE TUNNEL OPENS, GUARD THE TRAIL OUT OF IT.", W),
        ]),
    ]),
]

manual.PAGES[:] = PAGES
hud.BUILD_TIPS[:] = [
    "STAND ON A YELLOW PAD AND HOLD E TO BUILD",
    "PRESS B IN CAMP TO BUY WEAPONS",
    "ONLY MEDKITS AND BANDAGES HEAL YOU",
    "COINS VANISH AFTER A WHILE - GO GRAB THEM",
    "PRESS ENTER WHEN YOU ARE READY FOR THE ZOMBIES",
]
PauseScene.note = ("QUITTING ENDS THE RUN", "WITHOUT SAVING YOUR SCORE.")
