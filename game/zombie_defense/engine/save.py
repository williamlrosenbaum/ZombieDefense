"""Settings and save slots stored as JSON files in the saves/ folder."""
import json
import time

from .. import config as C


def _read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    tmp.replace(path)               # atomic: a crash never leaves half a save


class Settings:
    DEFAULTS = {"music": 7, "sfx": 8, "shake": True, "show_fps": False,
                "name": ""}              # the last name put on a high score list

    def __init__(self):
        self.path = C.SAVE_DIR / "settings.json"
        self.values = dict(self.DEFAULTS)
        stored = _read_json(self.path)
        if isinstance(stored, dict):
            self.values.update({k: v for k, v in stored.items() if k in self.DEFAULTS})

    def __getitem__(self, key):
        return self.values[key]

    def __setitem__(self, key, value):
        self.values[key] = value

    def save(self):
        _write_json(self.path, self.values)


class HighScores:
    """Arcade high scores: the best 5 runs per map, shared by every save slot."""

    KEEP = 5

    def __init__(self):
        self.path = C.SAVE_DIR / "highscores.json"
        data = _read_json(self.path)
        self.tables = {}
        if isinstance(data, dict):
            for key, rows in data.items():
                if isinstance(rows, list):
                    self.tables[key] = [r for r in rows if isinstance(r, dict) and "xp" in r]

    def top(self, map_index):
        return self.tables.get(str(map_index), [])

    def best(self, map_index):
        rows = self.top(map_index)
        return rows[0]["xp"] if rows else 0

    def set_name(self, map_index, place, name):
        """Put the player's name on the run that add() placed."""
        self.top(map_index)[place - 1]["name"] = name
        _write_json(self.path, self.tables)

    def add(self, map_index, xp, seconds, kills, level):
        """Record a run. Returns its place (1 = new high score) or None if it didn't rank."""
        row = {"xp": int(xp), "time": int(seconds), "kills": int(kills), "level": int(level),
               "date": time.strftime("%Y-%m-%d")}
        rows = self.top(map_index) + [row]
        rows.sort(key=lambda r: r["xp"], reverse=True)
        rows = rows[:self.KEEP]
        self.tables[str(map_index)] = rows
        _write_json(self.path, self.tables)
        return rows.index(row) + 1 if row in rows else None


class SaveSlot:
    """One campaign profile: unlocked maps, records, and the run in progress."""

    def __init__(self, index, data=None):
        self.index = index
        data = data or {}
        self.created = data.get("created", time.time())
        self.updated = data.get("updated", 0)
        self.play_time = data.get("play_time", 0.0)
        self.unlocked = data.get("unlocked", 1)
        self.cleared = data.get("cleared", [False, False, False])
        self.best_wave = data.get("best_wave", [0, 0, 0])
        self.total_kills = data.get("total_kills", 0)
        self.run = data.get("run")          # dict or None
        self.exists = bool(data)

    def to_dict(self):
        return {"version": 1, "created": self.created, "updated": self.updated,
                "play_time": self.play_time, "unlocked": self.unlocked, "cleared": self.cleared,
                "best_wave": self.best_wave, "total_kills": self.total_kills, "run": self.run}

    def summary(self):
        if not self.exists:
            return "- EMPTY -"
        mins = int(self.play_time // 60)
        if self.run:
            from ..content.maps import MAPS
            where = "%s  WAVE %d" % (MAPS[self.run["map"]].name, self.run["wave"])
        else:
            where = "MAPS CLEARED %d/3" % sum(1 for c in self.cleared if c)
        return "%s   %dH %02dM" % (where, mins // 60, mins % 60)


class SaveManager:
    def __init__(self):
        self.slots = [self._load(i) for i in range(C.SAVE_SLOTS)]

    @staticmethod
    def _path(index):
        return C.SAVE_DIR / ("slot%d.json" % (index + 1))

    def _load(self, index):
        data = _read_json(self._path(index))
        return SaveSlot(index, data if isinstance(data, dict) else None)

    def new_slot(self, index):
        slot = SaveSlot(index)
        slot.exists = True
        self.slots[index] = slot
        self.write(slot)
        return slot

    def write(self, slot):
        slot.updated = time.time()
        slot.exists = True
        _write_json(self._path(slot.index), slot.to_dict())

    def delete(self, index):
        try:
            self._path(index).unlink()
        except OSError:
            pass
        self.slots[index] = SaveSlot(index)

    def most_recent(self):
        used = [s for s in self.slots if s.exists]
        return max(used, key=lambda s: s.updated) if used else None
