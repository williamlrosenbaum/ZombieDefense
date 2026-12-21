"""The story: intro and ending captions, and Ranger Kate's radio lines.

These are the built-in lines. The player can rewrite any of them in story_lines.txt
in the game folder (see story_lines.py), which is read at startup.
Keep radio lines short (about 75 characters): they are typed into a small box
at the bottom of the screen.

The story: the dead have risen. You set up camp in a quiet meadow, fall asleep,
and wake to the dead coming up the road. Halfway through the night Ranger Kate,
at a radio station on the ridge, comes on the air and talks you through the
Meadow and the Forest. At the end of the Forest night the dead reach her station
and her radio goes dead, so you hold the Wasteland junction alone, until her
helicopter comes out of the sunrise.
"""
from .art_scenes import RANGER_FIRE, JUNCTION_FIRE

# ---------------------------------------------------------------- cinematics
# art: a painted panel from art_scenes (None = black title card)
# pan: which way the picture drifts (1 = to the left, -1 = to the right)
# fire: animate flames on the camp fire (True = the meadow fire, or (x, y) in the painting)
# rotor: animate the helicopter blades
# cues: music changes when a page (0 = first) starts: "hush" fades the music away,
#       "scare" hits the scare sting and cuts straight to the dread music
INTRO_MUSIC = "story_calm"          # the intro starts peaceful...
INTRO = [
    {"art": "intro1", "pan": 1, "pages": [
        "WHEN THE DEAD ROSE, THE CITIES FELL IN A MATTER OF WEEKS.",
        "I TOOK WHAT I COULD CARRY AND HEADED FOR THE HILLS."]},
    {"art": "intro2", "pan": -1, "fire": True, "pages": [
        "ON THE THIRD DAY I FOUND A QUIET MEADOW, MILES FROM ANY TOWN.",
        "I PITCHED MY TENT, BUILT A FIRE AND STACKED SANDBAGS. JUST IN CASE."]},
    {"art": "intro3", "pan": 1, "fire": True, "pages": [
        "FOR THE FIRST TIME IN WEEKS, I FELT SAFE ENOUGH TO SLEEP."]},
    {"art": "intro4", "pan": -1, "cues": {0: "hush", 1: "scare"}, "pages": [
        "I WOKE IN THE DARK. THE FIRE WAS NEARLY OUT.",
        "SOMETHING WAS MOVING ON THE OLD ROAD. A LOT OF SOMETHINGS."]},
    {"art": "intro5", "pan": 1, "pages": [
        "THE CAMP WAS NOT AS SAFE AS I THOUGHT.",
        "THEY WERE COMING. AND I WAS NOT GOING TO RUN."]},
]

# between the maps: played before a map the first time you start it (key = map index)
INTERLUDES = {
    1: [
        {"art": "trip1a", "pan": 1, "pages": [
            "BY MORNING THE MEADOW WAS QUIET. THE CAMP WAS IN PIECES, BUT I WAS ALIVE.",
            "KATE SAID THERE WAS AN OLD RANGER CAMP UP IN THE FOREST. I PACKED WHAT WAS LEFT."]},
        {"art": "trip1b", "pan": -1, "fire": RANGER_FIRE, "pages": [
            "I GOT THERE AT SUNSET. HIGH ON THE RIDGE, KATE'S RADIO TOWER BLINKED RED.",
            "THE TREES WERE TOO QUIET. I LIT A FIRE AND GOT TO WORK."]},
        {"art": None, "title": "NIGHT TWO", "pages": ["THE FOREST"]},
    ],
    2: [
        {"art": "trip2a", "pan": 1, "pages": [
            "THE FOREST HELD, BARELY. THEN KATE'S RADIO WENT DEAD.",
            "HER LAST WORDS: GET TO THE JUNCTION. SO I FOLLOWED THE DEAD HIGHWAY."]},
        {"art": "trip2b", "pan": -1, "fire": JUNCTION_FIRE, "pages": [
            "BY DUSK I REACHED THE JUNCTION, WHERE TWO ROADS MEET. THE RADIO WAS STILL SILENT.",
            "DUST WAS RISING ON BOTH HORIZONS. THIS TIME I WAS ON MY OWN."]},
        {"art": None, "title": "THE LAST NIGHT", "pages": ["THE WASTELAND"]},
    ],
}

ENDING = [
    {"art": "end1", "pan": 1, "pages": [
        "THE SUN CAME UP OVER THE JUNCTION.",
        "ONE BY ONE, THE DEAD STOPPED COMING.",
        "I HADN'T HEARD KATE'S VOICE SINCE THE FOREST."]},
    {"art": "end2", "pan": -1, "rotor": "end2", "pages": [
        "THEN I HEARD IT. ROTORS, COMING OUT OF THE SUNRISE.",
        "SHE HAD MADE IT. KATE HAD KEPT HER PROMISE."]},
    {"art": "end3", "pan": 1, "rotor": "end3", "pages": [
        "THREE NIGHTS. THREE CAMPS. I HELD EVERY ONE OF THEM.",
        "THE NIGHT IS OVER."]},
    {"art": None, "title": "THE END", "pages": ["THANK YOU FOR PLAYING."]},
]

# ---------------------------------------------------------------- radio
RADIO_NAME = "RANGER KATE"
RADIO_DELAY = 6.0           # seconds before Kate speaks when a night starts or a save is resumed

# per map (index): start = when a new run begins, waves = said when that wave starts,
# boss / queen = when the boss shows up, tunnel = when the ground starts shaking.
# arrive: Kate isn't on the air yet when the night starts; she first speaks on her
#         earliest wave line, and says nothing at all before that.
# silent: her station has been overrun - she says nothing on this map.
RADIO = [
    {   # Meadow - night one: Kate only finds you halfway through the night
        "arrive": True,
        "start": [],
        "waves": {4: ["...ANYONE OUT THERE? THIS IS RANGER KATE, UP AT RIDGE STATION.",
                      "I'VE BEEN WATCHING YOUR FIRE FROM THE RIDGE. YOU FIGHT WELL.",
                      "THEY DROP COINS. PRESS B IN CAMP TO BUY BETTER GUNS."],
                  5: ["KEEP AN EYE ON YOUR DEFENSES - THEY BREAK."],
                  7: ["LAST WAVE BEFORE DAWN. HOLD ON!"]},
        "boss": ["SOMETHING HUGE IS ON THE ROAD. SHOOT THE GLOWING WEAK SPOT!"],
    },
    {   # Forest - night two: near the end, the dead climb toward her station
        "start": ["YOU MADE IT TO THE OLD RANGER CAMP. GOOD.",
                  "THE TREES HIDE THEM UNTIL THEY'RE CLOSE. STAY SHARP TONIGHT."],
        "waves": {3: ["RUNNERS ARE FAST. DON'T LET THEM SLIP PAST YOUR TRAPS."],
                  8: ["SOME OF THEM ARE CLIMBING THE RIDGE TOWARD MY STATION.",
                      "DON'T WORRY ABOUT ME. TWO MORE WAVES - YOU'VE GOT THIS."],
                  10: ["LAST WAVE! THE SUN IS ALMOST UP."]},
        "boss": ["ANOTHER BIG ONE. SAME TRICK - AIM FOR THE WEAK SPOT."],
        "tunnel": ["WAIT... THE GROUND IS SHAKING. THEY'RE DIGGING UNDER YOU!"],
        "queen": ["THAT'S A BROOD QUEEN! SHOOT HER ORBS DOWN OR HIDE BEHIND A WALL."],
    },
    {   # Wasteland - the last stand: her radio went dead at the end of the Forest
        "silent": True,
        "start": [],
        "waves": {},
    },
]

RADIO_RESUME = ["YOU'RE BACK ON THE AIR. KEEP THAT CAMP STANDING."]
RADIO_DOWN = ["YOU'RE DOWN! HANG ON, YOU'LL BE BACK ON YOUR FEET SOON.",
              "GRAB YOUR DROPPED COINS BEFORE THEY'RE GONE!",
              "GET UP! THAT CAMP WON'T HOLD ITSELF."]
RADIO_CAMP_LOW = ["YOUR CAMP WON'T TAKE MUCH MORE! REPAIR IT IN THE SHOP.",
                  "THEY'RE TEARING THE CAMP APART! HIT THE ONES AT THE TENTS!"]

# shown on the victory screen after each map
VICTORY_LINES = [
    "KATE: HEAD FOR THE FOREST. THERE'S AN OLD RANGER CAMP UP THERE.",
    "KATE: THEY'RE AT MY DOOR! GET TO THE JUNCTION. I'LL FIND Y-",
    "KATE: YOU'RE COMING HOME.",
]

# the player's own rewrites from story_lines.txt (changes the lists above in place)
from . import story_lines as _lines    # noqa: E402  (needs everything above)
_lines.load()
