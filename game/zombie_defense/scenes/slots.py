"""Choose a save slot for a new game or load an existing one."""
from .. import config as C
from ..engine.scene import Scene
from ..engine.ui import Text, Panel, Menu, MenuItem, backdrop


class SlotScene(Scene):
    def __init__(self, app, mode):
        super().__init__(app)
        self.mode = mode            # "new" or "load"
        self.confirm = None         # ("overwrite" | "delete", slot index)

    def enter(self):
        tags = self.tags()
        backdrop(self)
        cx = C.SCREEN_W // 2
        Panel(self.canvas, tags, cx - 380, 120, 760, 500)
        title = "NEW GAME" if self.mode == "new" else "LOAD GAME"
        Text(self.canvas, tags, cx, 146, title, C.UI_GOLD, 5, "n", gradient=True)
        Text(self.canvas, tags, cx, 214, "CHOOSE A SAVE SLOT", C.UI_DIM, 2, "n")
        self.menu = None
        self.build_menu()
        self.help = Text(self.canvas, tags, cx, 560, "", C.UI_DIM, 2, "n")
        self.ask = Text(self.canvas, tags, cx, 520, "", C.UI_RED, 2, "n")
        self.refresh_help()

    def build_menu(self):
        if self.menu:
            self.menu.destroy()
        items = []
        for slot in self.app.saves.slots:
            label = "SLOT %d   %s" % (slot.index + 1, slot.summary())
            enabled = self.mode == "new" or slot.exists
            items.append(MenuItem(label, lambda i=slot.index: self.choose(i), enabled))
        items.append(MenuItem("BACK", self.app.pop))
        self.menu = Menu(self, C.SCREEN_W // 2 - 320, 270, items, spacing=56, scale=3)

    def refresh_help(self):
        if self.mode == "load":
            self.help.set("ENTER: LOAD    X: DELETE SLOT    ESC: BACK")
        else:
            self.help.set("ENTER: START IN THIS SLOT    ESC: BACK")

    def choose(self, index):
        slot = self.app.saves.slots[index]
        if self.mode == "new":
            if slot.exists and self.confirm != ("overwrite", index):
                self.confirm = ("overwrite", index)
                self.ask.set("SLOT %d HAS A SAVE. PRESS ENTER AGAIN TO OVERWRITE." % (index + 1))
                return
            slot = self.app.saves.new_slot(index)
            self.app.slot = slot
            self.play_intro()
            return
        self.app.slot = slot
        from .map_select import MapSelectScene
        self.app.replace(MapSelectScene(self.app))

    def play_intro(self):
        """A new game opens with the story, then drops you straight into the Meadow."""
        from ..content.story import INTRO, INTRO_MUSIC
        from .gameplay import GameplayScene
        from .story import StoryScene
        app = self.app
        app.reset(StoryScene(app, INTRO, INTRO_MUSIC, lambda: app.reset(GameplayScene(app, 0))))

    def update(self, dt):
        if self.input.hit("escape"):
            self.app.pop()
            return
        before = self.menu.index
        self.menu.update()
        if self.menu.index != before:
            self.confirm = None
            self.ask.set("")
        if self.mode == "load" and self.input.hit("x", "delete"):
            i = self.menu.index
            if i < len(self.app.saves.slots) and self.app.saves.slots[i].exists:
                if self.confirm == ("delete", i):
                    self.app.saves.delete(i)
                    self.confirm = None
                    self.ask.set("SLOT %d DELETED." % (i + 1))
                    self.build_menu()
                else:
                    self.confirm = ("delete", i)
                    self.ask.set("PRESS X AGAIN TO DELETE SLOT %d FOREVER." % (i + 1))
