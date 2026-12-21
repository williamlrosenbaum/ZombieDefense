"""End-of-map screens: victory and game over, with run statistics."""
from .. import config as C
from ..content.maps import MAPS
from ..content.story import ENDING, VICTORY_LINES
from ..engine.scene import Scene
from ..engine.font import FONT
from ..engine.ui import Text, Panel, Menu, MenuItem, wrap

# the painting fills the screen; the stats sit in a framed window on the right
PANEL_X, PANEL_Y, PANEL_W, PANEL_H = 548, 36, 452, 696


def _fmt_time(seconds):
    m, s = divmod(int(seconds), 60)
    return "%d:%02d" % (m, s)


def heading_scale(text, width, biggest=5):
    """The biggest text scale (down to 3) at which `text` fits in `width` pixels."""
    for scale in range(biggest, 2, -1):
        if FONT.measure(text, scale)[0] <= width:
            return scale
    return 3


class ResultScene(Scene):
    heading = ""
    color = C.UI_TEXT
    painting = "victory"

    def __init__(self, app, map_index, stats):
        super().__init__(app)
        self.map_index = map_index
        self.stats = stats

    def menu_items(self):
        return []

    def enter(self):
        tags = self.tags()
        self.image(0, 0, self.app.assets.scene_image(self.painting))
        x, w = PANEL_X, PANEL_W
        cx = x + w // 2
        Panel(self.canvas, tags, x, PANEL_Y, w, PANEL_H, alpha=225)
        Text(self.canvas, tags, cx, 66, self.heading, self.color,
             heading_scale(self.heading, w - 48), "n", gradient=True, outline=(0, 0, 0))
        Text(self.canvas, tags, cx, 132, MAPS[self.map_index].name, C.UI_DIM, 3, "n")
        lines = [("WAVES SURVIVED", "%d" % self.waves_survived()),
                 ("ZOMBIES KILLED", "%d" % self.stats.get("kills", 0)),
                 ("COINS EARNED", "%d" % self.stats.get("coins", 0)),
                 ("SHOTS FIRED", "%d" % self.stats.get("shots", 0)),
                 ("TIME", _fmt_time(self.stats.get("time", 0)))]
        for i, (k, v) in enumerate(lines):
            Text(self.canvas, tags, x + 36, 196 + i * 36, k, C.UI_TEXT, 2)
            Text(self.canvas, tags, x + w - 36, 196 + i * 36, v, C.UI_GOLD, 2, "ne")
        self.extra(tags, cx)
        self.menu = Menu(self, x + 96, 486, self.menu_items(), spacing=48, scale=3)

    def message(self, tags, cx, text, color):
        Text(self.canvas, tags, cx, 396, wrap(text, 2, PANEL_W - 56), color, 2, "n")

    def extra(self, tags, cx):
        pass

    def waves_survived(self):
        return self.stats.get("wave", 1) - 1

    def update(self, dt):
        self.menu.update()

    # shared actions
    def to_map_select(self):
        from .map_select import MapSelectScene
        from .title import TitleScene
        self.app.reset(TitleScene(self.app))
        self.app.push(MapSelectScene(self.app))

    def to_title(self):
        from .title import TitleScene
        self.app.reset(TitleScene(self.app))


class VictoryScene(ResultScene):
    heading = "MAP CLEARED!"
    color = (255, 220, 90)
    music = "victory"

    def waves_survived(self):
        return MAPS[self.map_index].waves

    def extra(self, tags, cx):
        nxt = self.map_index + 1
        if nxt < len(MAPS):
            msg = "NEW MAP UNLOCKED: %s" % MAPS[nxt].name
        else:                                   # maps unlock in order, so this is the last night
            msg = "EVERY CAMP HELD. THE NIGHT IS OVER."
        self.message(tags, cx, msg + "\n\n" + VICTORY_LINES[self.map_index], C.UI_GREEN)

    def menu_items(self):
        items = []
        if self.map_index + 1 < len(MAPS):
            items.append(MenuItem("NEXT MAP", self.next_map))
        else:
            items.append(MenuItem("WATCH ENDING", self.watch_ending))
        items += [MenuItem("MAP SELECT", self.to_map_select), MenuItem("TITLE", self.to_title)]
        return items

    def watch_ending(self):
        from .story import StoryScene
        self.app.push(StoryScene(self.app, ENDING, "ending", self.app.pop))

    def next_map(self):
        from .story import play_map
        play_map(self.app, self.map_index + 1)


class GameOverScene(ResultScene):
    heading = "GAME OVER"
    color = (240, 80, 70)
    music = "gameover"
    music_loop = False
    painting = "gameover"

    def extra(self, tags, cx):
        self.message(tags, cx, "THE CAMP HAS FALLEN.", C.UI_RED)

    def menu_items(self):
        slot = self.app.slot
        can_retry = slot is not None and slot.run is not None and slot.run["map"] == self.map_index
        label = "RETRY WAVE %d" % slot.run["wave"] if can_retry else "RETRY"
        return [MenuItem(label, self.retry, enabled=can_retry),
                MenuItem("MAP SELECT", self.to_map_select), MenuItem("TITLE", self.to_title)]

    def retry(self):
        from .gameplay import GameplayScene
        slot = self.app.slot
        self.app.reset(GameplayScene(self.app, self.map_index, resume=slot.run))
