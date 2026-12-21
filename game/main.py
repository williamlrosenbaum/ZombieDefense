"""Zombie Defense - a top-down tower defense / shooter.

Run with:  python main.py
Only the Python standard library is used (tkinter for graphics, the Windows or
macOS audio API through ctypes for sound). No pygame.
"""
from zombie_defense.engine.app import App


def main():
    App().run()


if __name__ == "__main__":
    main()
