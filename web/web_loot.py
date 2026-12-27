"""What zombies leave behind in the demo: mostly things you can use right away, and now and then a
loot box. A box rarely has a gun in it, least of all early on, when one gun decides the run.
Importing this file switches it on; the desktop game keeps the odds in World and LootBoxPickup."""
from zombie_defense.content.maps import MAPS
from zombie_defense.game import world
from zombie_defense.game.pickups import LootBoxPickup
from zombie_defense.game.weapons import MAIN_WEAPONS

# the chance of each for every zombie you kill
world.BANDAGE_CHANCE = 0.04
world.GRENADE_CHANCE = 0.035
world.VEST_CHANCE = 0.08            # only the tough ones and bosses
world.LOOT_CHANCE = 0.008
world.LOOT_CHANCE_TOUGH = 0.03      # a boss always leaves one
world.ARCADE_LOOT_MULT = 1.0        # the chances above are the real ones

GUN_CHANCE = [(1, 0.02), (3, 0.04), (5, 0.06), (7, 0.08)]   # that a box has a gun: from this wave on
GUN_WAVE = {"rifle": 4, "sniper": 6, "lmg": 6}              # the first wave with these; the rest: any

MAPS[0].coin_mult = 0.85            # the Meadow, where walkers dropped twice what they do elsewhere
MAPS[1].coin_mult = 1.0             # the Forest and the Wasteland: tougher zombies, so they pay in full
MAPS[2].coin_mult = 1.0

_prizes = LootBoxPickup.prizes


def prizes(self, player):
    """The same draw, with the guns' share of it set by the wave. It stays that share when you are
    full of everything else; then the rest is coins."""
    wave = self.world.waves.number
    odds = _prizes(self, player)
    guns = {k: odds.pop(k) for k in MAIN_WEAPONS}
    guns = {k: n for k, n in guns.items() if wave >= GUN_WAVE.get(k, 1)}
    odds = odds or {"coins": 1}
    chance = [c for first, c in GUN_CHANCE if wave >= first][-1]
    share = chance / (1 - chance) * sum(odds.values()) / sum(guns.values())
    return {**odds, **{k: n * share for k, n in guns.items()}}


LootBoxPickup.prizes = prizes
