"""python -m unittest discover coop"""
import asyncio
import json
import random
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import server                                                   # noqa: E402  (finds the game's code)
import netcanvas                                                # noqa: E402
import rules                                                    # noqa: E402
import web_hardened                                             # noqa: E402
import web_levels                                               # noqa: E402
from tkweb import CREATE, DELETE, LOWER                          # noqa: E402
from zombie_defense.content.maps import MAPS                    # noqa: E402
from zombie_defense.game.projectiles import Bullet               # noqa: E402
from zombie_defense.game.pickups import LootBoxPickup           # noqa: E402
from zombie_defense.game.weapons import MAIN_WEAPONS             # noqa: E402

DT = 1 / 60


def new_game():
    random.seed(1)
    game = rules.CoopGame(["BOB", "SUE"], server.assets)
    game.world.waves.update = lambda dt: None                   # no zombies but the test's own
    return game, game.world, *game.world.players


def play(game, seconds):
    for _ in range(int(seconds * 60)):
        game.update(DT)


class Shared(unittest.TestCase):
    def test_each_moves_with_their_own_keys(self):
        game, _w, bob, sue = new_game()
        bob_x, sue_x = bob.x, sue.x
        game.inputs[0].receive(["+d"])
        game.inputs[1].receive(["+a"])
        play(game, 0.1)
        self.assertGreater(bob.x, bob_x)
        self.assertLess(sue.x, sue_x)

    def test_of_two_opposite_keys_the_last_one_wins(self):
        """So a key whose release got lost can't hold you in place."""
        game, _w, bob, _sue = new_game()
        game.inputs[0].receive(["+a", "+d"])
        x = bob.x
        play(game, 0.1)
        self.assertGreater(bob.x, x)
        game.inputs[0].receive(["-d"])
        x = bob.x
        play(game, 0.1)
        self.assertLess(bob.x, x)

    def test_one_pot_of_coins(self):
        game, w, _bob, sue = new_game()
        w.coins = 1000
        with w.focus(sue):
            game.screens[1].toggle_shop()
            game.screens[1].shop.buy("smg")
        self.assertEqual((w.coins, sue.main.key, w.players[0].main), (750, "smg", None))

    def test_four_lives_between_them(self):
        game, w, bob, sue = new_game()
        for n, p in enumerate((bob, sue, bob, sue)):
            self.assertIsNone(game.ending)
            p.safe_left = 0
            with w.focus(p):
                p.hurt(500)
            self.assertEqual(w.lives, 3 - n)
            play(game, 6 if n < 3 else 0.1)
        self.assertEqual(game.final["why"], "OUT OF LIVES")

    def test_both_get_every_upgrade_and_one_tree_can_be_finished(self):
        game, w, bob, sue = new_game()
        for _ in range(20):
            game.level_up()
        self.assertEqual(bob.upgrades.keys, sue.upgrades.keys)
        self.assertEqual(bob.upgrades.picks, 20)
        self.assertEqual(len(bob.upgrades.keys), 17)            # four steps in each tree, one ending
        self.assertEqual(sum(len(p) == web_levels.END for p in bob.upgrades.paths.values()), 1)

    def test_what_the_fourth_steps_do(self):
        game, w, bob, sue = new_game()
        bob.give_weapon("smg")
        cls, spot = type(bob.main), w.spots[0]
        spot.upgrade(silent=True)
        spot.hp = 1.0
        before = w.work_time(spot), spot.max_hp, bob.knife.damage, bob.pace
        for branch in (b for t in web_levels.TREES for b in t.kids):
            for p in (bob, sue):
                p.upgrades.take(branch.extra)
        self.assertAlmostEqual(bob.main.spread, cls.spread * 0.6)
        self.assertAlmostEqual(w.work_time(spot), before[0] / 1.5)
        self.assertEqual(spot.max_hp, before[1] * 2)
        self.assertEqual(spot.hp, 2.0)             # as damaged as before
        self.assertAlmostEqual(bob.knife.damage, before[2] * 1.25)
        bob.wear_vest()
        self.assertEqual(bob.armor, 75)

        boss = w.spawn_zombie("boss", w.map.routes[0], dist=200)
        for owner, damage in (("player", 12.5), ("turret", 10)):
            hp = boss.hp
            bullet = Bullet(w, boss.x, boss.y, 0, 10, 900, 300, owner=owner)
            with mock.patch.object(boss.crit, "hit_by", return_value=False):
                boss.hit_by_bullet(bullet)
            self.assertAlmostEqual(hp - boss.hp, damage)
            self.assertEqual(bullet.damage, 10)
        boss.remove()

        z = w.spawn_zombie("basic", w.map.routes[0], dist=200)
        z.hp = 1
        with w.focus(bob):
            w.melee(z.x, z.y, 0, 50, 3, 55)
        self.assertAlmostEqual(bob.pace, before[3] * 1.2)
        self.assertEqual(sue.pace, before[3])
        play(game, 2.1)
        self.assertEqual(bob.pace, before[3])

        with w.focus(bob):
            bob.armor = 0
            bob.hurt(500)
        play(game, 2.4)
        self.assertFalse(bob.alive_player)
        play(game, 0.2)
        self.assertTrue(bob.alive_player)

    def test_nothing_hides_what_a_level_gave(self):
        """Not a boss or somebody down right after it, not the shop, not the next level."""
        game, w, bob, _sue = new_game()
        bob.x, bob.y = w.camp.x, w.camp.y + 40
        names = lambda: [[p.text for p in s.hud.level_parts if hasattr(p, "text")] for s in game.screens]
        w.stats["xp"] = 1000
        w.events.append(("boss", "boss"))
        play(game, 0.1)
        self.assertEqual(game.screens[0].hud.banner.text, "ABOMINATION")
        first = game.taken[0]
        for shown in names():
            self.assertEqual(shown[:2], ["LEVEL 2", first])
        w.stats["xp"] = 5000                            # the next one waits for its turn
        game.inputs[0].receive(["+b", "-b"])
        play(game, 0.1)
        self.assertTrue(game.screens[0].shop)
        self.assertEqual(len(game.taken), 2)
        on_top = max(game.screens[0].net.items)         # items are drawn in the order they were made
        self.assertIn(game.screens[0].tag + "_level", game.screens[0].net.items[on_top].tags)
        play(game, rules.LEVEL_TIME - 0.4)
        self.assertEqual(names()[0][:2], ["LEVEL 2", first])
        play(game, 0.4)
        for shown in names():
            self.assertEqual(shown[:2], ["LEVEL 3", game.taken[1]])
        play(game, rules.LEVEL_TIME)
        self.assertEqual(names(), [[], []])

    def test_a_gun_shakes_only_its_own_screen(self):
        game, w, bob, sue = new_game()
        for p in (bob, sue):
            p.give_weapon("lmg")
        game.inputs[0].receive(["!1"])
        play(game, 1)
        kick = bob.main.shake
        self.assertEqual(game.shake, [kick, 0.0])
        game.inputs[1].receive(["!1"])
        play(game, 1)
        self.assertEqual(game.shake, [kick, kick])              # no more than one gun by itself
        w.explode(500, 300, 50, 10)
        self.assertEqual(game.shake, [6, 6])

    def test_defenses_get_half_the_xp(self):
        _game, w, bob, _sue = new_game()
        def xp(act):
            z = w.spawn_zombie("beefy", w.map.routes[0], dist=200)
            z.hp, before = 1, w.stats["xp"]
            act(z)
            self.assertFalse(z.alive)
            return w.stats["xp"] - before
        def shoot(owner):
            def act(z):
                b = Bullet(w, z.x - 40, z.y, 0, 50, 900, 300, owner=owner)
                b.update(0.1)
            return act
        spot = w.spots[0]
        spot.upgrade(silent=True)
        def claymore(z):
            z.x, z.y = spot.tx, spot.ty
            spot.defense.cooldown = 0
            spot.update(DT)
        self.assertEqual([xp(shoot("player")), xp(shoot("turret"))], [50, 25])
        with mock.patch("zombie_defense.game.zombies.BeefyZombie.triggers_traps", True):
            self.assertEqual(xp(claymore), 25)
        self.assertFalse(w.by_defense)

    def test_turrets_barely_hurt_hardened_zombies(self):
        _game, w, _bob, _sue = new_game()
        z = w.spawn_zombie("beefy", w.map.routes[0], dist=200)
        z.hardened = True
        for owner, damage in (("player", 20), ("turret", 20 * web_hardened.HARDENED)):
            hp = z.hp
            Bullet(w, z.x - 40, z.y, 0, 20, 900, 300, owner=owner).update(0.1)
            self.assertAlmostEqual(hp - z.hp, damage)
        w.render()
        self.assertIn(z.hard_ring, w.canvas.items)
        ring = z.hard_ring
        z.kill()
        self.assertNotIn(ring, w.canvas.items)

    def test_more_bosses_late(self):
        waves = new_game()[1].waves
        counts = []
        for n in range(1, 15):
            waves.number = n - 1
            waves.start_wave()
            counts.append(len(waves.bosses_at))
        self.assertEqual(counts, [0, 0, 1, 0, 0, 1, 0, 2, 2, 3, 3, 4, 4, 4])

    def test_shared_upgrades_count_once(self):
        game, w, bob, sue = new_game()
        for p in (bob, sue):
            p.upgrades.keys.add("doctor")
        w.camp.hp = 100.0
        play(game, 2)
        self.assertAlmostEqual(w.camp.hp, 100 + 2 * web_levels.MEND_CAMP, places=3)

    def test_zombies_go_for_the_closest(self):
        game, w, bob, sue = new_game()
        z = w.spawn_zombie("basic", w.map.routes[0], dist=200)
        bob.x, bob.y, sue.x, sue.y = z.x + 300, z.y + 300, z.x + 40, z.y
        self.assertIs(w.closest(z), sue)
        sue.leave()
        self.assertIs(w.closest(z), bob)

    def test_building_together_pays_once(self):
        game, w, bob, sue = new_game()
        w.coins, spot = 10_000, w.spots[0]
        cost = spot.next_phase().cost
        for p, inp in zip((bob, sue), game.inputs):
            p.x, p.y = spot.x, spot.y
            inp.receive(["+e"])
        play(game, spot.build_time() + 3)
        self.assertEqual((spot.level, w.coins), (1, 10_000 - cost))


class Map(unittest.TestCase):
    def test_every_pad_can_be_walked_to(self):
        _game, w, bob, _sue = new_game()
        gm = w.map
        todo = [(int(bob.x // 32), int(bob.y // 32))]
        seen = set(todo)
        while todo:
            c, r = todo.pop()
            for tile in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
                if gm.in_bounds(*tile) and tile not in gm.solid and tile not in seen:
                    seen.add(tile)
                    todo.append(tile)
        self.assertLessEqual(gm.spot_tiles, seen)

    def test_you_start_clear_of_the_tents(self):
        for mapdef in MAPS:
            for p in rules.CoopGame(["BOB", "SUE"], server.assets, mapdef).world.players:
                self.assertFalse(p.world.map.is_solid(p.x, p.y), mapdef.name)

    def test_each_pad_faces_a_road(self):
        _game, w, _bob, _sue = new_game()
        step = {"l": (-1, 0), "r": (1, 0), "u": (0, -1), "d": (0, 1)}
        for c, r, way in w.map.spots:
            self.assertNotIn((c, r), w.map.path_tiles)
            self.assertIn((c + step[way][0], r + step[way][1]), w.map.path_tiles)


class Drops(unittest.TestCase):
    def test_guns_in_a_loot_box_are_rare_and_rarest_early_on(self):
        _game, w, bob, _sue = new_game()
        box, guns = LootBoxPickup(w, 0, 0), set(MAIN_WEAPONS)

        def share(wave):
            w.waves.number = wave
            odds = box.prizes(bob)
            return sum(n for k, n in odds.items() if k in guns) / sum(odds.values())

        self.assertAlmostEqual(share(1), 0.02)
        self.assertAlmostEqual(share(9), 0.08)
        w.waves.number = 1
        self.assertFalse({"rifle", "sniper", "lmg"} & set(box.prizes(bob)))
        bob.grenades, bob.medkits, bob.armor, bob.holster = 3, bob.max_medkits, bob.max_armor, True
        self.assertAlmostEqual(share(1), 0.02)              # full of everything: coins, not a gun
        w.coins = 0
        with mock.patch("random.choices", return_value=["coins"]):
            box.collect(bob)
        self.assertEqual(w.coins, LootBoxPickup.COINS)


class Rooms(unittest.TestCase):
    def test_a_room_plays_the_chosen_map(self):
        for asked, index in ((0, 0), (3, 3), (4, 0), ("2", 0), (None, 0), (True, 0)):
            room = server.Room({"map": asked}, "visitor")
            room.seats.append(server.Seat(1, {}))
            room.start()
            self.assertEqual((room.game.mapdef.index, room.status()["map"]), (index, index))

    def test_a_finished_game_goes_to_the_leaderboard_once(self):
        class Leaderboard(BaseHTTPRequestHandler):
            got = []

            def do_POST(self):
                self.got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200)
                self.end_headers()

            def log_message(self, *_):
                pass

        async def finish():
            room = server.Room({"map": 3, "name": "bob", "player": "b" * 32}, "visitor")
            room.seats.append(server.Seat(1, {"player": "not an id"}))
            room.start()
            room.game.world.stats["xp"] = 500
            room.game.end("OUT OF LIVES")
            for _ in range(300):
                room.step()
            await asyncio.gather(*server.saving)

        service = HTTPServer(("127.0.0.1", 0), Leaderboard)
        threading.Thread(target=service.serve_forever, daemon=True).start()
        self.addCleanup(service.server_close)
        self.addCleanup(service.shutdown)
        with mock.patch.object(server, "SCORES_URL", "http://127.0.0.1:%d/coop" % service.server_port):
            asyncio.run(finish())
        score, = Leaderboard.got
        self.assertEqual((score["map"], score["names"], score["xp"]), (3, ["BOB", "PLAYER 2"], 500))
        self.assertEqual(score["players"][0], "b" * 32)
        self.assertRegex(score["players"][1], "^[0-9a-f]{32}$")


class Drawing(unittest.TestCase):
    def test_updates_add_up_to_the_whole_picture(self):
        """A browser that got every change shows the same as one that just joined."""
        def apply(items, order, ops, moves):
            i = 0
            while i < len(ops):
                op, item = ops[i:i + 2]
                if op == CREATE:
                    items[item] = {}
                    order.append(item)
                    i += 4
                elif op == DELETE:
                    del items[item]
                    order.remove(item)
                    i += 2
                elif op == LOWER:
                    order.remove(item)
                    order.insert(order.index(ops[i + 2]), item)
                    i += 3
                else:
                    items[item][op] = ops[i + 2]
                    i += 3
            i = 0
            while i < len(moves):
                n = moves[i + 1]
                items[moves[i]]["at"] = moves[i + 2:i + 2 + n]
                i += 2 + n

        random.seed(3)
        game = rules.CoopGame(["BOB", "SUE"], server.assets)
        game.world.waves.timer = 0
        seen, order = {}, []
        for step in range(1800):
            game.inputs[0].receive(["!1"] if step % 20 == 0 else ["?1"])
            game.update(DT)
            if step % 2:
                game.render()
                ops, moves, _ = game.net.update()
                apply(seen, order, ops, moves)
        whole, whole_order = {}, []
        ops, moves, _ = game.net.everything()
        apply(whole, whole_order, ops, moves)
        start = netcanvas.START
        self.assertEqual(order, whole_order)
        self.assertEqual({k: {**start, **v} for k, v in seen.items()},
                         {k: {**start, **v} for k, v in whole.items()})


if __name__ == "__main__":
    unittest.main()
