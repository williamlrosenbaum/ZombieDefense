"""The demo's shared leaderboard. Every visitor competes on one top 5 per map, kept by a small
service next to the website (zombie-scores in the homelab repo), which also counts who plays.

Before the first run of a visit the player can type a name, or skip it. If the service can't be
reached, everything falls back to the scores kept in this browser. Importing this file switches
it on; the desktop game only has its own scores."""
import json
import uuid

import tkweb
import web_menu

from zombie_defense import config as C
from zombie_defense.engine import app as app_module
from zombie_defense.engine.save import HighScores
from zombie_defense.engine.ui import Panel, Text
from zombie_defense.scenes import arcade, gameplay


SEASON = 1          # raise it to start a new leaderboard; the old scores are kept


class SharedScores:
    """Stands in for the game's HighScores. Requests are sent off and picked up by poll(), once a
    frame, so the game never stops to wait for the network."""

    def __init__(self):
        self.local = HighScores()           # this browser's own runs
        self.boards = None                  # the shared ones; None while they can't be reached
        self.coop = []                      # the co-op ones
        self.version = 0                    # goes up whenever `boards` changes
        self.name, self.asked = "", False   # for this visit
        self.refused = False                # the service won't show the last name it was sent
        self.waiting = {}                   # what was asked: the ticket for its answer
        self.run = None                     # the service's id for the run being played
        self.unsent = None                  # a score that is waiting for that id
        self.place = self.local_place = None
        self.player = tkweb.bridge.load("player")
        if len(self.player) != 32:
            self.player = uuid.uuid4().hex
            tkweb.bridge.save("player", self.player)

    # ------------------------------------------------------------ what the game asks
    def top(self, map_index):
        if self.boards and map_index < len(self.boards):
            return self.boards[map_index]
        return self.local.top(map_index)

    def coop_top(self, map_index):
        """The best pairs. The co-op server sends those scores in."""
        return self.coop[map_index] if self.boards and map_index < len(self.coop) else []

    def best(self, map_index):
        rows = self.top(map_index)
        return rows[0]["xp"] if rows else 0

    def add(self, map_index, xp, seconds, kills, level):
        self.place = self.local_place = self.local.add(map_index, xp, seconds, kills, level)
        if self.local_place and self.name:
            self.local.set_name(map_index, self.local_place, self.name)
        self.waiting.pop("scores", None)    # an older answer must not hide this run
        self.unsent = dict(xp=int(xp), time=int(seconds), kills=int(kills), level=int(level))
        if self.run:
            self.send_score()
        elif "play" not in self.waiting:
            self.offline()
        return self.place

    def set_name(self, map_index, _place, name):
        self.name, self.asked = name, True
        if self.local_place:
            self.local.set_name(map_index, self.local_place, name)
        if self.boards and self.run:
            self.ask("name", run=self.run, name=name)

    # ------------------------------------------------------------ the service
    def ask(self, what, **body):
        self.waiting[what] = tkweb.bridge.request(what, json.dumps(body) if body else "")

    def refresh(self):
        self.waiting["scores"] = tkweb.bridge.request("scores?season=%d" % SEASON, "")

    def start_run(self, map_index):
        self.waiting.clear()
        self.run = self.unsent = self.place = self.local_place = None
        self.ask("play", map=map_index, player=self.player, name=self.name, season=SEASON)

    def send_score(self):
        self.ask("score", run=self.run, **self.unsent)
        self.unsent = None

    def offline(self):
        self.boards = self.unsent = None
        self.version += 1

    @property
    def reachable(self):
        return bool(self.boards or "scores" in self.waiting)

    @property
    def settling(self):
        """The last run's place on the shared board isn't known yet."""
        return self.unsent is not None or "score" in self.waiting

    def poll(self, app):
        for what, ticket in list(self.waiting.items()):
            text = tkweb.bridge.answer(ticket)
            if not text:
                continue
            del self.waiting[what]
            data = json.loads(text)
            if data is None:
                if what != "name":
                    self.offline()
                continue
            if "maps" in data:
                self.boards, self.coop = data["maps"], data.get("coop", [])
                self.version += 1
            if what == "score":
                self.place = data["place"]
            if what == "play":
                self.run = data["run"]
            if "name" in data and self.name and not data["name"]:
                self.name, self.refused = "", True
                app.settings["name"] = ""
                app.settings.save()
            if what == "play" and self.unsent:
                self.send_score()


class SharedSelectScene(arcade.ArcadeSelectScene):
    """The start screen, with the shared scores and the name box."""

    entry = None

    def enter(self):
        self.scores = self.app.highscores
        self.scores.refresh()
        super().enter()
        self.drawn = self.scores.version
        self.who = Text(self.canvas, self.tags(), C.SCREEN_W // 2, 664, "", C.UI_GOLD, 2, "n")
        self.show_who()

    def show_who(self):
        name = self.scores.name
        if self.scores.asked:
            self.who.set("PLAYING AS %s    N: CHANGE NAME" % name if name else "N: ADD YOUR NAME")

    def scores_heading(self):
        return "TOP PLAYERS" if self.scores.boards else "YOUR BEST"

    def ask_name(self, then, save):
        tag, cx, y = self.tag + "name", C.SCREEN_W // 2, 290         # NameEntry clears this tag
        Panel(self.canvas, self.tags(tag), cx - 270, y - 28, 540, 232)
        self.then = then
        self.entry = arcade.NameEntry(self, cx, y, self.scores.name or self.app.settings["name"],
                                      self.named, "TYPE YOUR NAME, IF YOU LIKE", save)
        for i, line in enumerate(("IT SHOWS ON THE LEADERBOARD, AND TELLS",
                                  "THE SITE'S OWNER WHO PLAYED.")):
            Text(self.canvas, self.tags(tag), cx, y + 138 + i * 24, line, C.UI_DIM, 2, "n")

    def named(self, name):
        self.entry = None
        self.scores.name, self.scores.asked = name, True
        if name:
            self.app.settings["name"] = name        # filled in for them next time
            self.app.settings.save()
        self.show_who()
        self.then()

    def start(self):
        if self.mode == web_menu.COOP or self.scores.asked or not self.scores.reachable:
            super().start()
        else:
            self.ask_name(super().start, "ENTER: PLAY")

    def update(self, dt):
        if self.entry:
            self.entry.update(dt)
            return
        if self.drawn != self.scores.version:
            self.drawn = self.scores.version
            self.draw_scores()
        if self.scores.asked and self.input.hit("n"):
            self.audio.sfx("menu_select")
            self.ask_name(lambda: None, "ENTER: SAVE")
            return
        super().update(dt)

    def render(self):
        super().render()
        if self.entry:
            self.entry.render()


class SharedOverScene(arcade.ArcadeOverScene):
    """The end of a run. It waits a moment for the run's place on the shared board."""

    PATIENCE = 6.0

    def enter(self):
        self.scores = self.app.highscores
        self.menu = self.entry = None
        self.settled = not self.scores.settling
        if self.settled:
            self.place = self.scores.place
            self.scores.refused = False
            super().enter()
            return
        self.image(0, 0, self.app.assets.scene_image("gameover"))
        Panel(self.canvas, self.tags(), 520, 330, 480, 80, alpha=225)
        Text(self.canvas, self.tags(), 760, 362, "CHECKING THE LEADERBOARD...", C.UI_DIM, 2, "n")

    def table_heading(self):
        return "TOP 5 PLAYERS" if self.scores.boards else "YOUR TOP 5"

    def missed_text(self):
        if self.scores.boards:
            return "YOUR BEST HERE: %d XP" % self.scores.local.best(self.map_index)
        return super().missed_text()

    def wants_name(self):
        return super().wants_name() and not self.scores.name

    def update(self, dt):
        if not self.settled:
            if self.scores.settling and self.time < self.PATIENCE:
                return
            if self.scores.settling:
                self.scores.waiting.clear()
                self.scores.offline()
            self.canvas.delete(self.tag)
            self.enter()
            return
        if self.scores.refused:
            self.scores.refused = False
            self.name_text.set(arcade.NO_NAME)
            Text(self.canvas, self.tags(), 760, 488, "THAT NAME CAN'T BE SHOWN.", C.UI_RED, 2, "n")
        super().update(dt)

    def render(self):
        if self.settled:
            super().render()


class SharedGameplayScene(gameplay.GameplayScene):
    def enter(self):
        super().enter()
        self.app.highscores.start_run(self.mapdef.index)


app_module.HighScores = SharedScores
arcade.ArcadeSelectScene = SharedSelectScene
arcade.ArcadeOverScene = SharedOverScene
gameplay.GameplayScene = SharedGameplayScene
