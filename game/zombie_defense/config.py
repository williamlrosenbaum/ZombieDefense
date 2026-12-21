"""Global constants shared by the engine and the game."""
from pathlib import Path

TITLE = "Zombie Defense"
VERSION = "1.0"
DESIGNER_NAME = "William Rosenbaum"         # shown on the credits screen

SCREEN_W = 1024
SCREEN_H = 768
SCALE = 2                            # every sprite is drawn at 1x and zoomed 2x
TILE = 32                            # tile size in screen pixels
GRID_W = SCREEN_W // TILE            # 32 columns
GRID_H = SCREEN_H // TILE            # 24 rows
FPS = 60
STEP = 1.0 / FPS
DIRECTIONS = 16                      # pre-rotated sprite directions

BASE_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = BASE_DIR / "cache"
SAVE_DIR = BASE_DIR / "saves"
SCREENSHOT_DIR = BASE_DIR / "screenshots"

SAVE_SLOTS = 3

# SNES-style UI palette
UI_BG = "#101830"
UI_BORDER = "#c8d8f8"
UI_BORDER_DARK = "#4a5a8a"
UI_TEXT = (240, 240, 240)
UI_DIM = (140, 150, 170)
UI_GOLD = (255, 210, 70)
UI_RED = (240, 70, 60)
UI_GREEN = (110, 220, 90)
UI_BLUE = (120, 180, 255)
