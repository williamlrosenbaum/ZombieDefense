"""story_lines.txt: every cutscene caption and every Ranger Kate line, in a plain text
file in the game folder that anyone can edit in Notepad.

The game reads the file at startup and puts its lines over the built-in ones in
story.py. If the file is missing it is written with the built-in lines. Anything the
game can't understand is skipped (the built-in line stays) and listed in
story_lines_problems.txt, so a typo never stops the game.
"""
import re

from .. import config as C

ST = None                                       # content.story, bound on first use (see _bind)


def _bind():
    """story.py runs load() at the end of its own import, so import it lazily here:
    this module can then be imported first, or from story.py, without a circular import."""
    global ST
    if ST is None:
        from . import story
        ST = story


PATH = C.BASE_DIR / "story_lines.txt"
PROBLEMS = C.BASE_DIR / "story_lines_problems.txt"
MAP_NAMES = ["MEADOW", "FOREST", "WASTELAND"]

HEADER = """\
# ZOMBIE DEFENSE - STORY LINES
#
# Every line of the story is in this file. Change the words, save the file,
# and start the game again to see them.
#
# HOW IT WORKS
# - Each [SECTION] is one picture of a cutscene, or one thing Ranger Kate says.
#   Don't change the words inside the [ ] brackets: that is how the game finds them.
#   (The part after " - " is only a note for you and can say anything.)
# - Each line under a section is one caption (or one radio message) on the screen.
#   Add lines to add captions, delete lines to remove them.
# - Lines starting with # are notes and are ignored.
# - Everything shows in capital letters, whatever you type.
#
# HOW LONG CAN A LINE BE?
# - Cutscene captions: about 100 letters fits on two lines.
# - Kate's radio messages: about 75 letters fits her box. Longer ones are split
#   into two messages.
# - Victory screen lines: about 60 letters (two rows), or they run into the menu.
#
# KATE
# - On the Meadow she only comes on the air on her first wave line ([KATE MEADOW
#   WAVE 4]). Change that number to make her come in earlier or later.
# - You can add a line on any wave, e.g. [KATE FOREST WAVE 6].
# - Leave a Kate section empty and she says nothing then.
# - In the Wasteland her radio is dead (her station was overrun at the end of the
#   Forest), so she has no Wasteland lines. She comes back in the ending.
#
# If something goes wrong, the game uses its built-in line instead and writes
# what it didn't understand into story_lines_problems.txt.
# To get all the original lines back, delete this file: the game writes a new one.
"""

# ------------------------------------------------------------ the sections
# Each section: (key, note, kind, get, put)
#   kind "pages": a list of captions; an empty section keeps the built-in lines
#   kind "card":  a title card; first line = the big title, then the captions
#   kind "radio": Kate's lines; an empty section means she says nothing
#   kind "one":   a single line (the victory screens)


def _sections():
    _bind()
    out = []

    def pages(key, note, panel):
        def put(lines):
            panel["pages"][:] = lines
        out.append((key, note, "pages", lambda: list(panel["pages"]), put))

    def card(key, note, panel):
        def put(lines):
            panel["title"] = lines[0]
            panel["pages"][:] = lines[1:] or [""]
        out.append((key, note, "card", lambda: [panel["title"]] + list(panel["pages"]), put))

    notes = ["the cities burn", "the camp at dusk", "asleep by the fire",
             "waking up - the music turns scary on the 2nd line", "the horde comes"]
    for i, panel in enumerate(ST.INTRO):
        pages("INTRO %d" % (i + 1), notes[i], panel)
    for index, label in ((1, "FOREST"), (2, "WASTELAND")):
        for i, panel in enumerate(ST.INTERLUDES[index]):
            if panel["art"] is None:
                card("TRIP TO THE %s TITLE CARD" % label, "big title, then the caption under it",
                     panel)
            else:
                pages("TRIP TO THE %s %d" % (label, i + 1), "", panel)
    for i, panel in enumerate(ST.ENDING):
        if panel["art"] is None:
            card("ENDING TITLE CARD", "big title, then the caption under it", panel)
        else:
            pages("ENDING %d" % (i + 1), ["sunrise at the junction", "the helicopter",
                                          "rescued"][min(i, 2)], panel)

    def radio(key, note, holder, name):
        def put(lines):
            holder[name] = lines
        out.append((key, note, "radio", lambda: list(holder.get(name, [])), put))
    for m, story in enumerate(ST.RADIO):
        if story.get("silent"):
            continue
        name = MAP_NAMES[m]
        if not story.get("arrive"):
            radio("KATE %s START" % name, "when the night starts", story, "start")
        for wave in sorted(story["waves"]):
            radio("KATE %s WAVE %d" % (name, wave),
                  "her first words" if story.get("arrive") and wave == min(story["waves"]) else "",
                  story["waves"], wave)
        for kind, note in (("boss", "when the boss shows up"),
                           ("tunnel", "when the ground starts shaking"),
                           ("queen", "when the Brood Queen shows up")):
            if kind in story:
                radio("KATE %s %s" % (name, kind.upper()), note, story, kind)
    holder = {"down": ST.RADIO_DOWN, "camp": ST.RADIO_CAMP_LOW, "resume": ST.RADIO_RESUME}

    def shared(key, note, lst):
        out.append((key, note, "radio", lambda: list(lst), lambda lines: lst.__setitem__(
            slice(None), lines)))
    shared("KATE YOU ARE DOWN", "one of these, picked at random", holder["down"])
    shared("KATE CAMP IN DANGER", "one of these, picked at random", holder["camp"])
    shared("KATE BACK ON THE AIR", "when you load a saved game", holder["resume"])
    for i, label in enumerate(MAP_NAMES):
        def put(lines, i=i):
            ST.VICTORY_LINES[i] = lines[0]
        out.append(("VICTORY %s" % label, "on the victory screen", "one",
                    lambda i=i: [ST.VICTORY_LINES[i]], put))
    return out


# ------------------------------------------------------------ writing
def default_text():
    parts = [HEADER]
    group = None
    for key, note, kind, get, put in _sections():
        g = key.split()[0]
        if g != group:
            group = g
            title = {"INTRO": "THE INTRO", "TRIP": "BETWEEN THE MAPS", "ENDING": "THE ENDING",
                     "KATE": "RANGER KATE ON THE RADIO", "VICTORY": "VICTORY SCREENS"}[g]
            parts.append("\n# " + "=" * 60 + "\n# " + title + "\n# " + "=" * 60 + "\n")
        parts.append("[%s%s]\n" % (key, " - " + note if note else ""))
        parts.extend(line + "\n" for line in get())
        parts.append("\n")
    return "".join(parts)


# ------------------------------------------------------------ reading
CLEAN = {"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-",
         "—": "-", "…": "...", "\t": " "}


def parse(text):
    """-> ({key: [lines]}, [problems])"""
    found, problems, key = {}, [], None
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            if not line.endswith("]"):
                problems.append("line %d: a section name needs a ] at the end: %s" % (n, line))
                key = None
                continue
            key = re.sub(r"\s+", " ", line[1:-1].split(" - ")[0]).strip().upper()
            if key in found:
                problems.append("line %d: [%s] is in the file twice; using the first one" % (n, key))
                key = None
                continue
            found[key] = []
            continue
        if key is None:
            problems.append("line %d: this line isn't under a [SECTION], so it was skipped" % n)
            continue
        for a, b in CLEAN.items():
            line = line.replace(a, b)
        found[key].append(line.upper())
    return found, problems


def apply(found, problems):
    sections = {s[0]: s for s in _sections()}          # (binds ST)
    if any(k.startswith("KATE ") for k in found):
        # Kate's wave lines in the file are the whole list: a wave section that was
        # deleted or renumbered must not keep its built-in line
        for story in ST.RADIO:
            story["waves"].clear()
    for key, lines in found.items():
        m = re.match(r"KATE (\w+) WAVE (\d+)$", key)
        if key not in sections and m and m.group(1) in MAP_NAMES:
            if ST.RADIO[MAP_NAMES.index(m.group(1))].get("silent"):
                problems.append("[%s]: Kate's radio is dead on that map, so it was skipped" % key)
            else:
                ST.RADIO[MAP_NAMES.index(m.group(1))]["waves"][int(m.group(2))] = lines
            continue
        if key not in sections:
            problems.append("[%s] isn't a section the game knows, so it was skipped" % key)
            continue
        _, _, kind, get, put = sections[key]
        if kind == "radio":
            put(lines)
        elif not lines:
            problems.append("[%s] is empty, so the built-in lines were kept" % key)
        elif kind == "one" and len(lines) > 1:
            problems.append("[%s] can only have one line; using the first" % key)
            put(lines[:1])
        else:
            put(lines)


def load(path=None):
    path = path or PATH
    try:
        if not path.exists():
            path.write_text(default_text(), encoding="utf-8")
            return
        found, problems = parse(path.read_text(encoding="utf-8-sig", errors="replace"))
        apply(found, problems)
    except Exception as e:                      # never let the text file stop the game
        problems = ["story_lines.txt couldn't be read (%s); using the built-in lines" % e]
    try:
        if problems:
            PROBLEMS.write_text("Problems found in story_lines.txt:\n\n" + "\n".join(problems)
                                + "\n", encoding="utf-8")
        elif PROBLEMS.exists():
            PROBLEMS.unlink()
    except OSError:
        pass
