"""Scene base class. Each screen of the game is a Scene on the App's stack."""
import itertools

_ids = itertools.count(1)
OFFSCREEN = 20000


class Scene:
    """A screen. Owns every canvas item it creates (tagged with self.tag).

    transparent: draw on top of the scene below (pause menu, dialogs)
    music: name of the music track the scene wants (None = keep current)
    """

    transparent = False
    music = None
    music_loop = True

    def __init__(self, app):
        self.app = app
        self.canvas = app.canvas
        self.input = app.input
        self.audio = app.audio
        self.tag = "scene%d" % next(_ids)
        self._hidden = False
        self.time = 0.0

    # ------------------------------------------------------------ lifecycle
    def enter(self):
        """Called once when pushed. Create canvas items here."""

    def exit(self):
        """Called once when popped/replaced. Deletes every owned item."""
        self.canvas.delete(self.tag)

    def resume(self):
        """Called when the scene above this one is popped."""
        if self.music:
            self.audio.play_music(self.music, self.music_loop)

    def update(self, dt):
        """Fixed-step game logic."""

    def render(self):
        """Push current state to the canvas items (once per frame)."""

    # ------------------------------------------------------------ visibility
    def hide(self):
        if not self._hidden:
            self.canvas.move(self.tag, OFFSCREEN, 0)
            self._hidden = True

    def show(self):
        if self._hidden:
            self.canvas.move(self.tag, -OFFSCREEN, 0)
            self._hidden = False

    # ------------------------------------------------------------ item helpers
    def tags(self, *extra):
        return (self.tag,) + extra

    def image(self, x, y, img, anchor="nw", *extra_tags):
        return self.canvas.create_image(x, y, image=img, anchor=anchor, tags=self.tags(*extra_tags))

    def rect(self, x, y, w, h, fill, outline="", width=1, *extra_tags):
        return self.canvas.create_rectangle(x, y, x + w, y + h, fill=fill, outline=outline,
                                            width=width, tags=self.tags(*extra_tags))
