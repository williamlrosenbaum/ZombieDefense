"""The co-op server. It runs every two-player game itself; the browsers send keys and mouse, and
draw what comes back. nginx passes /zombie-defense/coop/ws here.

One WebSocket per player. The browser opens it, and its first message says what it wants:
  {"new": 1, "map": 0, "name": "BOB", "player": id}  open a room; the answer has its code
  {"room": code, "name": "SUE", "player": id}     join it
  {"room": code, "token": "...", "name": ""}      come back to it, after a reload or a dropped connection
After that:
  [seq, mouse x, mouse y, "+w", "-w", "!1", ...]  sixty times a second (rules.RemoteInput has the codes)
  [-n, frames a second, delay, ...]               once a second: n comes back at once, as "pong"
  {"again": 1}                                    another game, once one is over
  {"go": 1}                                       stop pausing, or stop waiting for whoever left

The player's id is the random one that their browser made for the leaderboard. A finished game goes
to the leaderboard service (SCORES_URL) with both names.

A room lives in memory only. It closes when both have been gone for a minute.
"""
import asyncio
import hashlib
import json
import logging
import os
import re
import secrets
import sys
import time
import traceback
import urllib.request
import uuid
from collections import Counter
from http import HTTPStatus
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path[:0] = [str(HERE), str(REPO / "web"), str(REPO / "game")]

import tkweb                                                    # noqa: E402
import web_main                                                 # noqa: E402
import web_scores                                               # noqa: E402
from websockets.asyncio.server import serve                     # noqa: E402
from websockets.exceptions import ConnectionClosed              # noqa: E402
from zombie_defense.content.maps import MAPS                    # noqa: E402

import netcanvas                                                # noqa: E402
import rules                                                    # noqa: E402

# ---- Settings: override any of these in docker-compose.yml under environment ----
PORT = int(os.getenv("PORT", 8000))
MAX_ROOMS = int(os.getenv("MAX_ROOMS", 4))
ROOMS_EACH = int(os.getenv("ROOMS_EACH", 2))            # rooms one visitor can have open at once
HOLD = float(os.getenv("HOLD", 30))                     # seconds a place is kept for whoever drops out
SCORES_URL = os.getenv("SCORES_URL", "")                # where finished games go; "" for nowhere
EMPTY = 60                      # seconds a room with nobody in it stays open
LOBBY = 900                     # seconds it waits for a second player
IDLE = 900                      # seconds without any key or mouse from anyone
STEP = 1 / 60
SEND_EVERY = 2                  # game steps per update: 30 updates a second
BEHIND = 45                     # updates waiting to go out before a slow connection starts afresh

MANIFEST = (REPO / "docs" / "manifest.json").read_bytes()
VERSION = hashlib.sha256(MANIFEST).hexdigest()[:10]   # the browser needs the same pictures
log = logging.getLogger("coop")

pictures = netcanvas.Pictures()
tkweb.bridge = pictures                                 # the pictures the game makes end up there
manifest = json.loads(MANIFEST)
web_main.WebAudio.index = manifest["audio"]
assets = web_main.BakedAssets(manifest)
BAKED = len(manifest["pictures"])
rooms = {}
saving = set()                  # scores on their way to the leaderboard


def clean_name(name, index):
    name = re.sub(r"[^A-Z0-9 -]", "", str(name).upper()).strip()[:10].strip()
    return name or "PLAYER %d" % (index + 1)


def post_score(score):
    try:
        urllib.request.urlopen(urllib.request.Request(
            SCORES_URL, json.dumps(score).encode(), {"Content-Type": "application/json"}), timeout=10).close()
    except OSError as e:
        log.warning("the leaderboard didn't take a score: %s", e)


class Seat:
    """One of the two places in a room, whether or not somebody is connected to it."""

    def __init__(self, index, ask):
        self.index, self.name = index, clean_name(ask.get("name", ""), index)
        self.player = str(ask.get("player"))
        if not re.fullmatch("[0-9a-f]{32}", self.player):
            self.player = uuid.uuid4().hex
        self.token = secrets.token_urlsafe(18)
        self.socket = None
        self.queue = None               # messages on their way out
        self.known = set()              # made pictures this browser has
        self.fresh = True               # it needs the whole picture
        self.seq = 0
        self.speed = None               # their frames a second and delay, for the other one to see
        self.left_at = time.monotonic()

    def say(self, text):
        if self.queue is not None:
            self.queue.put_nowait(text)

    def attach(self, socket):
        self.socket, self.queue = socket, asyncio.Queue()
        self.known, self.fresh, self.seq, self.speed = set(), True, 0, None

    def detach(self):
        self.socket = self.queue = None
        self.left_at = time.monotonic()


class Room:
    def __init__(self, ask, visitor):
        self.code = secrets.token_urlsafe(9)
        self.visitor = visitor
        index = ask.get("map")
        self.map = MAPS[index if type(index) is int and 0 <= index < len(MAPS) else 0]
        self.seats = [Seat(0, ask)]
        self.game = None
        self.paused = None              # the name of whoever paused
        self.held = None                # the seat being waited for
        self.steps = 0
        self.told = None                # what the browsers know about the room
        self.made = self.active = time.monotonic()

    def start(self):
        self.game = rules.CoopGame([s.name for s in self.seats], assets, self.map)
        self.paused = self.held = None
        self.told = None
        for s in self.seats:
            s.fresh = True
            if s.queue is None:
                self.game.world.players[s.index].leave()

    # ------------------------------------------------------------ people
    def join(self, seat):
        if self.game is None:
            if len(self.seats) == 2:
                self.start()
            return
        if self.held is seat:
            self.held = None
        player = self.game.world.players[seat.index]
        if player.gone and not self.game.over:
            player.come_back()

    def drop(self, seat):
        seat.detach()
        if self.game is None or self.game.over:
            return
        self.game.inputs[seat.index].receive(["~"])
        if self.held is None and not self.game.world.players[seat.index].gone:
            self.held = seat

    def carry_on(self):
        if self.held:
            screen = self.game.screens[self.held.index]
            if screen.shop:
                screen.toggle_shop()
            self.game.world.players[self.held.index].leave()
            self.held = None
            # the other one may have left meanwhile
            for s in self.seats:
                if s.queue is None and not self.game.world.players[s.index].gone:
                    self.held = s
        self.paused = None

    @property
    def finished(self):
        now = time.monotonic()
        if all(s.queue is None for s in self.seats):
            return now - max(s.left_at for s in self.seats) > EMPTY
        if self.game is None:
            return now - self.made > LOBBY
        return now - self.active > IDLE

    # ------------------------------------------------------------ the game
    def step(self):
        g = self.game
        if g is None or g.over:
            return
        if self.held:
            if time.monotonic() - self.held.left_at > HOLD:
                self.carry_on()
        elif self.paused is None:
            for s in self.seats:
                if g.inputs[s.index].hit("escape") and not g.screens[s.index].shop and g.ending is None:
                    self.paused = s.name
            if self.paused is None:
                g.update(STEP)
                self.steps += 1
                if g.over:
                    self.save_score()
        elif any(inp.hit("escape") for inp in g.inputs):
            self.paused = None
        if self.paused or self.held:
            for inp in g.inputs:
                inp.end_step()

    def save_score(self):
        if not SCORES_URL:
            return
        final = self.game.final
        score = {"map": self.map.index, "season": web_scores.SEASON,
                 "names": [s.name for s in self.seats], "players": [s.player for s in self.seats],
                 **{k: final[k] for k in ("xp", "time", "kills", "level")}}
        task = asyncio.create_task(asyncio.to_thread(post_score, score))    # the games don't wait for it
        saving.add(task)
        task.add_done_callback(saving.discard)

    def status(self):
        """What the page shows around the game. Sent when it changes."""
        g = self.game
        out = {"map": self.map.index,
               "names": [s.name for s in self.seats],
               "here": [s.queue is not None for s in self.seats]}
        if g is None:
            return {**out, "state": "lobby"}
        out["upgrades"] = g.taken
        if g.over:
            return {**out, "state": "over", "final": g.final}
        if self.held:
            left = max(0, HOLD - (time.monotonic() - self.held.left_at))
            return {**out, "state": "held", "who": self.held.name, "left": int(left) + 1}
        if self.paused:
            return {**out, "state": "paused", "who": self.paused}
        return {**out, "state": "play"}

    def send(self):
        g = self.game
        status = self.status()
        news = status != self.told
        self.told = status
        if g is None:
            for s in self.seats:
                if news or s.fresh:
                    s.say(netcanvas.message(room=status))
                    s.fresh = False
            return
        g.render()
        shared = g.net.update()
        sounds, shakes = g.app.audio.heard(), g.shake
        g.shake = [0.0, 0.0]
        for s, screen in zip(self.seats, g.screens):
            own = screen.net.update()
            private = screen.app.audio.heard()
            if s.queue is None:
                continue
            if s.queue.qsize() > BEHIND:
                while not s.queue.empty():
                    s.queue.get_nowait()
                s.known, s.fresh = set(), True          # what was thrown away may have had pictures
            if s.fresh:
                s.fresh = False
                world, mine, solid = g.net.everything(), screen.net.everything(), None
                gm = g.world.map
                self.pictures(s, world[2] | mine[2])
                s.say(netcanvas.message(
                    start={"solid": [c + r * rules.C.GRID_W for c, r in gm.solid],
                           "radius": g.world.player.radius,
                           "mine": g.world.players[s.index].items},
                    ops=world[0] + mine[0], moves=world[1] + mine[1], room=status,
                    sounds=g.app.audio.playing(), me=[s.seq, *g.me(s.index)]))
                continue
            self.pictures(s, shared[2] | own[2])
            s.say(netcanvas.message(
                ops=shared[0] + own[0], moves=shared[1] + own[1], sounds=sounds + private,
                shake=round(shakes[s.index], 1), room=status if news else None, me=[s.seq, *g.me(s.index)]))

    @staticmethod
    def pictures(seat, used):
        for pid in used:
            if pid > BAKED and pid not in seat.known and pid in pictures.packed:
                seat.known.add(pid)
                seat.say(pictures.packed[pid])

    def forget(self, gone):
        for s in self.seats:
            theirs = [p for p in gone if p in s.known]
            if theirs:
                s.known.difference_update(theirs)
                s.say(netcanvas.message(forget=theirs))


# ---------------------------------------------------------------- the clock all rooms share
async def clock():
    due, tick = time.perf_counter(), 0
    while True:
        due += STEP
        wait = due - time.perf_counter()
        if wait < -0.25:                                # fell far behind: skip it, don't rush
            due = time.perf_counter()
        await asyncio.sleep(max(0, wait))
        tick += 1
        for room in list(rooms.values()):
            try:
                room.step()
                if tick % SEND_EVERY == 0:
                    room.send()
                if tick % 60 == 0 and room.finished:
                    close(room, "This room has closed.")
            except Exception:                           # one broken game must not stop the others
                log.error("room crashed:\n%s", traceback.format_exc())
                close(room, "The game hit an error.")
        if tick % 60 == 0:
            gone = pictures.collect()
            for room in rooms.values():
                room.forget(gone)


def close(room, why):
    rooms.pop(room.code, None)
    for s in room.seats:
        s.say(json.dumps({"bye": why}))
        s.say(None)
    log.info("room closed, %d open", len(rooms))


# ---------------------------------------------------------------- connections
def visitor_of(socket):
    ip = socket.request.headers.get("cf-connecting-ip") or socket.remote_address[0]
    return hashlib.sha256(ip.encode()).hexdigest()[:12]


def take_seat(ask, visitor):
    """-> (room, seat), or a sentence that says why not."""
    if "new" in ask:
        if len(rooms) >= MAX_ROOMS:
            return "All the co-op rooms are busy. Try again in a few minutes."
        if Counter(r.visitor for r in rooms.values())[visitor] >= ROOMS_EACH:
            return "You already have a room open. Close it, wait a minute and try again."
        room = Room(ask, visitor)
        rooms[room.code] = room
        log.info("room opened, %d open", len(rooms))
        return room, room.seats[0]
    room = rooms.get(str(ask.get("room")))
    if room is None:
        return "That room is closed. Start a new one."
    token = str(ask.get("token") or "")
    for s in room.seats:
        if token and secrets.compare_digest(s.token.encode(), token.encode()):
            return room, s
    if len(room.seats) == 2:
        return "That room already has two players."
    seat = Seat(1, ask)
    if seat.name == room.seats[0].name:
        seat.name = "PLAYER 2" if seat.name != "PLAYER 2" else "PARTNER"
    room.seats.append(seat)
    return room, seat


async def send_all(socket, queue):
    while (text := await queue.get()) is not None:
        await socket.send(text)
    await socket.close()


def hear(room, seat, data):
    game = room.game
    if isinstance(data, list):
        seq, x, y, *events = data
        if not all(type(n) is int for n in (seq, x, y)) or not all(type(e) is str for e in events):
            raise ValueError("not a control message")
        if seq < 0:                                     # only measuring the round trip
            seat.speed = [max(0, min(999, x)), max(0, min(999, y))]
            mate = next((s for s in room.seats if s is not seat and s.queue is not None), None)
            seat.say(json.dumps({"pong": seq, "mate": mate and mate.speed}))
            return
        if game is None:
            return
        inp = game.inputs[seat.index]
        if events or (x, y) != inp.mouse:
            room.active = time.monotonic()
        inp.point(max(0, min(1023, x)), max(0, min(767, y)))
        inp.receive(events[:32])
        seat.seq = seq
    elif "go" in data and game and not game.over:
        room.carry_on()
    elif "again" in data and game and game.over:
        room.active = time.monotonic()
        room.start()


async def player(socket):
    sender = room = seat = None
    try:
        ask = json.loads(await asyncio.wait_for(socket.recv(), 10))
        got = take_seat(ask, visitor_of(socket)) if isinstance(ask, dict) else "Bad request."
        if isinstance(got, str):
            await socket.send(json.dumps({"bye": got}))
            return
        room, seat = got
        if seat.queue is not None:                      # the same player in a second tab
            seat.say(json.dumps({"bye": "You opened this game in another tab."}))
            seat.say(None)
        seat.attach(socket)
        queue = seat.queue
        sender = asyncio.create_task(send_all(socket, queue))
        seat.say(json.dumps({"hello": {"room": room.code, "token": seat.token, "you": seat.index,
                                       "version": VERSION}}))
        room.join(seat)
        async for text in socket:
            if seat.socket is not socket:
                break
            hear(room, seat, json.loads(text))
    except (ConnectionClosed, asyncio.TimeoutError):
        pass
    except (ValueError, TypeError, KeyError) as e:      # not something our page would send
        log.warning("bad message: %s", e)
    finally:
        if sender:
            sender.cancel()
        if seat and seat.socket is socket:
            room.drop(seat)


def health(connection, request):
    if request.path.endswith("/health"):
        return connection.respond(HTTPStatus.OK, "ok, %d rooms\n" % len(rooms))


async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("websockets").setLevel(logging.ERROR)
    async with serve(player, "0.0.0.0", PORT, max_size=4096, process_request=health):
        log.info("co-op server ready on port %d, %d rooms at most", PORT, MAX_ROOMS)
        await clock()


if __name__ == "__main__":
    asyncio.run(main())
