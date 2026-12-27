"""Keyboard and mouse state collected from Tk events."""
import sys
import tkinter as tk

# The game calls the right mouse button 3. Tk on a Mac reported it as button 2
# before Tk 8.7 (and 2 was the middle button there), so swap them on those Macs.
MAC_OLD_TK = sys.platform == "darwin" and tk.TkVersion < 8.7
BUTTON_MAP = {2: 3, 3: 2} if MAC_OLD_TK else {}


class Input:
    """Tracks held keys plus keys/buttons pressed since the last game step."""

    def __init__(self, root, canvas):
        self.down = {}                  # held keys, in the order they were pressed
        self.pressed = set()
        self.released = set()
        self.typed = []                 # every KeyPress incl. auto-repeat (menus)
        self.mouse_x = 0
        self.mouse_y = 0
        self.buttons = set()
        self.clicked = set()
        self.wheel = 0
        self.mouse_moved = False
        root.bind("<KeyPress>", self._key_down)
        root.bind("<KeyRelease>", self._key_up)
        root.bind("<FocusOut>", self._focus_lost)
        canvas.bind("<Motion>", self._motion)
        canvas.bind("<B1-Motion>", self._motion)
        canvas.bind("<B2-Motion>", self._motion)
        canvas.bind("<B3-Motion>", self._motion)
        canvas.bind("<ButtonPress>", self._button_down)
        canvas.bind("<ButtonRelease>", self._button_up)
        root.bind("<MouseWheel>", self._wheel)

    # ------------------------------------------------------------ Tk callbacks
    @staticmethod
    def _name(event):
        return event.keysym.lower()

    def _key_down(self, event):
        key = self._name(event)
        if key not in self.down:
            self.pressed.add(key)
        self.down[key] = True
        self.typed.append(key)

    def _key_up(self, event):
        key = self._name(event)
        self.down.pop(key, None)
        self.released.add(key)

    def _focus_lost(self, _event):
        self.down.clear()
        self.buttons.clear()

    def _motion(self, event):
        self.mouse_x, self.mouse_y = event.x, event.y
        self.mouse_moved = True

    def _button_down(self, event):
        self.mouse_x, self.mouse_y = event.x, event.y
        num = BUTTON_MAP.get(event.num, event.num)
        self.buttons.add(num)
        self.clicked.add(num)

    def _button_up(self, event):
        self.buttons.discard(BUTTON_MAP.get(event.num, event.num))

    def _wheel(self, event):
        self.wheel += 1 if event.delta > 0 else -1

    # ------------------------------------------------------------ queries
    def held(self, *keys):
        return any(k in self.down for k in keys)

    def axis(self, back, ahead):
        """-1, 0 or 1 for two opposite directions, each a tuple of keys. With both held, the one
        pressed last wins, so turning around is instant and a key that seems held never blocks it."""
        for key in reversed(self.down):
            if key in back:
                return -1
            if key in ahead:
                return 1
        return 0

    def hit(self, *keys):
        """True if any of the keys was pressed this step (no auto-repeat)."""
        return any(k in self.pressed for k in keys)

    def typed_any(self, *keys):
        """True if any key arrived this step, counting auto-repeat (menus)."""
        return any(k in self.typed for k in keys)

    def mouse_held(self, button=1):
        return button in self.buttons

    def mouse_hit(self, button=1):
        return button in self.clicked

    @property
    def mouse(self):
        return self.mouse_x, self.mouse_y

    def end_step(self):
        self.pressed.clear()
        self.released.clear()
        self.typed.clear()
        self.clicked.clear()
        self.wheel = 0
        self.mouse_moved = False
