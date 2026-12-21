"""Every sound effect and music track, synthesized in code.

Sounds are generated on the first launch and cached as WAV files in cache/audio
so later launches start instantly. Bump SOUND_VERSION after changing any sound.
"""
import math
import random

from .. import config as C
from ..engine import synth as S

SOUND_VERSION = "8"
AUDIO_DIR = C.CACHE_DIR / "audio"


# ================================================================ effect helpers
def gunshot(length, noise_cut, f0, f1, thump_len, crack=0.0, tail=0.0, vol=1.0, seed=1):
    body = S.apply(S.lowpass(S.noise(length, seed=seed), noise_cut),
                   S.env_exp(S.n_samples(length), length * 0.22))
    thump = S.apply(S.sweep(f0, f1, thump_len, "sine", curve=0.6),
                    S.env_exp(S.n_samples(thump_len), thump_len * 0.35))
    parts = [body, S.scale(thump, 0.9)]
    if crack:
        c = S.apply(S.highpass(S.noise(0.035, seed=seed + 1), 3000),
                    S.env_exp(S.n_samples(0.035), 0.007))
        parts.append(S.scale(c, crack))
    out = S.mix(*parts)
    if tail:
        out = S.delay_echo(out, 0.085, tail, 3)
    return S.scale(out, vol)


def click(freq=2500, length=0.025, vol=0.5, seed=5):
    n = S.apply(S.highpass(S.noise(length, seed=seed), freq), S.env_exp(S.n_samples(length), length * 0.25))
    ping = S.apply(S.sine(freq * 1.3, length), S.env_exp(S.n_samples(length), length * 0.3))
    return S.scale(S.mix(n, S.scale(ping, 0.5)), vol)


def metal(freqs, length, vol=0.5):
    n = S.n_samples(length)
    tones = [S.apply(S.sine(f, length), S.env_exp(n, length * (0.25 + 0.1 * i)))
             for i, f in enumerate(freqs)]
    return S.scale(S.mix(*tones), vol / len(freqs) * 1.6)


def blip(notes, step=0.05, duty=0.25, vol=0.3):
    out = []
    for m in notes:
        tone = S.pulse(S.midi_freq(m), step, duty, vol)
        out += S.apply(tone, S.env_adsr(len(tone), 0.002, 0.02, 0.6, 0.01))
    return out


def groan(f0, f1, length, vol=0.5, rough=0.3, seed=11):
    tone = S.sweep(f0, f1, length, "saw", curve=1.0)
    n = len(tone)
    wob = [0.75 + 0.25 * math.sin(i / S.SR * math.tau * 7) for i in range(n)]
    tone = S.lowpass(S.apply(tone, wob), 900)
    grit = S.lowpass(S.noise(length, seed=seed), 1200)
    env = S.env_adsr(n, 0.04, 0.1, 0.8, length * 0.4)
    return S.scale(S.apply(S.mix(tone, S.scale(grit, rough)), env), vol)


def thud(freq=90, length=0.12, vol=0.6, seed=21):
    t = S.apply(S.sweep(freq * 1.6, freq * 0.6, length, "sine"), S.env_exp(S.n_samples(length), length * 0.3))
    n = S.apply(S.lowpass(S.noise(length, seed=seed), 700), S.env_exp(S.n_samples(length), length * 0.2))
    return S.scale(S.mix(t, S.scale(n, 0.7)), vol)


def swoosh(length=0.16, vol=0.4, seed=31):
    n = S.highpass(S.noise(length, seed=seed), 1500)
    count = len(n)
    env = [math.sin(math.pi * i / count) ** 2 for i in range(count)]
    return S.scale(S.apply(n, env), vol)


def explosion(length=1.1, cut=900, vol=1.0, seed=41):
    body = S.apply(S.lowpass(S.noise(length, seed=seed), cut), S.env_exp(S.n_samples(length), length * 0.28))
    rumble = S.apply(S.sweep(95, 28, length * 0.8, "sine"), S.env_exp(S.n_samples(length * 0.8), length * 0.3))
    crack = S.apply(S.highpass(S.noise(0.05, seed=seed + 1), 2000), S.env_exp(S.n_samples(0.05), 0.01))
    return S.scale(S.mix(body, S.scale(rumble, 0.9), S.scale(crack, 0.5)), vol)


def bubbles(length=0.6, vol=0.5, seed=51):
    rng = random.Random(seed)
    out = S.silence(length)
    for _ in range(9):
        start = rng.randint(0, len(out) - S.n_samples(0.08))
        b = S.apply(S.sweep(rng.uniform(200, 400), rng.uniform(500, 900), 0.06, "sine"),
                    S.env_exp(S.n_samples(0.06), 0.02))
        out[start:start + len(b)] = [x + y for x, y in zip(out[start:start + len(b)], b)]
    return S.scale(out, vol)


# ================================================================ sound effects
def _sfx():
    m = S.note_to_midi
    return {
        # weapons - each gun has its own voice
        "pistol": lambda: gunshot(0.22, 3500, 230, 70, 0.12, crack=0.55, vol=0.55, seed=1),
        "smg": lambda: gunshot(0.1, 4800, 280, 120, 0.06, crack=0.45, vol=0.38, seed=2),
        "shotgun": lambda: gunshot(0.55, 1700, 140, 38, 0.3, crack=0.6, tail=0.22, vol=0.85, seed=3),
        "rifle": lambda: gunshot(0.17, 3000, 210, 60, 0.1, crack=0.75, vol=0.5, seed=4),
        "sniper": lambda: gunshot(0.85, 2400, 170, 38, 0.36, crack=1.0, tail=0.38, vol=0.9, seed=5),
        "lmg": lambda: gunshot(0.2, 2600, 175, 48, 0.12, crack=0.7, vol=0.52, seed=9),
        "turret_lmg": lambda: gunshot(0.1, 3800, 250, 95, 0.06, crack=0.4, vol=0.24, seed=10),
        "reload_lmg": lambda: S.concat(metal([900, 1400], 0.1, 0.45), S.silence(0.5),
                                       click(1500, 0.03, 0.4), click(1700, 0.03, 0.4),
                                       click(1500, 0.03, 0.4), S.silence(0.9),
                                       thud(240, 0.07, 0.5), S.silence(0.1), metal([1600, 2500], 0.1, 0.45)),
        "turret_pistol": lambda: gunshot(0.1, 5200, 420, 170, 0.05, crack=0.3, vol=0.22, seed=6),
        "turret_rifle": lambda: gunshot(0.09, 4600, 330, 130, 0.05, crack=0.35, vol=0.22, seed=7),
        "trap_shot": lambda: gunshot(0.4, 2000, 150, 50, 0.24, crack=0.5, tail=0.2, vol=0.6, seed=8),
        "explosion": lambda: explosion(1.1, 900, 0.85),
        "knife": lambda: swoosh(0.16, 0.35),
        "knife_hit": lambda: thud(110, 0.1, 0.5),
        "dry_fire": lambda: click(3000, 0.02, 0.4),
        "switch": lambda: S.concat(click(1800, 0.02, 0.35), S.silence(0.06), click(2600, 0.02, 0.3)),
        "reload_pistol": lambda: S.concat(click(1500, 0.03, 0.4), S.silence(0.4), click(2200, 0.03, 0.5)),
        "reload_mag": lambda: S.concat(click(1300, 0.035, 0.45), S.silence(0.5), click(1900, 0.04, 0.55),
                                       S.silence(0.15), click(2600, 0.03, 0.4)),
        "reload_shotgun": lambda: S.concat(click(1600, 0.03, 0.4), S.silence(0.25), click(1600, 0.03, 0.4),
                                           S.silence(0.5), thud(300, 0.05, 0.4), S.silence(0.08),
                                           thud(360, 0.05, 0.45)),
        "reload_bolt": lambda: S.concat(metal([1800, 2700], 0.08, 0.4), S.silence(0.3),
                                        click(1400, 0.05, 0.5), S.silence(0.5), metal([2000, 3100], 0.1, 0.45)),
        # zombies
        "zombie_hit": lambda: thud(80, 0.09, 0.4),
        "zombie_die": lambda: groan(150, 70, 0.55, 0.42),
        "zombie_attack": lambda: groan(220, 160, 0.22, 0.38, rough=0.6, seed=12),
        "spit": lambda: S.scale(S.apply(S.mix(S.sweep(600, 200, 0.18, "square"),
                                              S.lowpass(S.noise(0.18, seed=13), 2000)),
                                        S.env_exp(S.n_samples(0.18), 0.05)), 0.25),
        "bloater_burst": lambda: S.mix(explosion(0.6, 500, 0.7, seed=42), bubbles(0.6, 0.4)),
        "armor_hit": lambda: metal([1250, 1830, 2610], 0.14, 0.35),
        "armor_break": lambda: S.mix(metal([900, 1370, 2200, 3100], 0.4, 0.5), click(2000, 0.1, 0.4)),
        "shield_block": lambda: metal([620, 940, 1500], 0.18, 0.35),
        "shield_break": lambda: S.mix(metal([500, 780, 1300], 0.5, 0.5), explosion(0.3, 3000, 0.3, seed=43)),
        "boss_roar": lambda: S.mix(groan(85, 55, 1.6, 0.8, rough=0.5, seed=14), groan(130, 70, 1.6, 0.4, seed=15)),
        "boss_spawn": lambda: groan(110, 80, 0.5, 0.5, seed=16),
        "boss_die": lambda: S.mix(groan(120, 35, 1.8, 0.8, rough=0.5, seed=17), explosion(1.5, 500, 0.6, seed=44)),
        "queen_roar": lambda: S.mix(groan(160, 90, 1.5, 0.6, rough=0.7, seed=19), bubbles(1.5, 0.5, seed=52)),
        "orb_launch": lambda: S.mix(S.scale(S.apply(S.sweep(200, 520, 0.35, "square"), S.env_exp(S.n_samples(0.35), 0.12)), 0.2),
                                    bubbles(0.35, 0.4, seed=53)),
        "orb_pop": lambda: S.mix(explosion(0.35, 1500, 0.4, seed=46), bubbles(0.3, 0.4, seed=54)),
        "crit": lambda: S.mix(metal([1400, 2100, 3150], 0.25, 0.5), blip([m("E6"), m("B6")], 0.04, 0.5, 0.2)),
        "heal": lambda: blip([m("C5"), m("E5"), m("G5"), m("E6")], 0.07, 0.5, 0.2),
        "grenade_throw": lambda: S.concat(click(3200, 0.02, 0.35), S.silence(0.04), swoosh(0.2, 0.3, seed=34)),
        "grenade_bounce": lambda: S.scale(thud(380, 0.06, 0.5, seed=23), 0.6),
        "low_ammo": lambda: S.concat(click(2400, 0.02, 0.35), S.silence(0.07), click(2400, 0.02, 0.35)),
        # player / camp
        "player_hurt": lambda: S.scale(S.apply(S.sweep(320, 150, 0.16, "square"),
                                               S.env_exp(S.n_samples(0.16), 0.06)), 0.25),
        "player_die": lambda: S.scale(S.apply(S.sweep(400, 60, 0.9, "square"),
                                              S.env_adsr(S.n_samples(0.9), 0.01, 0.1, 0.7, 0.4)), 0.3),
        "camp_hit": lambda: S.mix(thud(70, 0.2, 0.55, seed=22), S.scale(click(800, 0.06, 0.4), 0.6)),
        "camp_destroyed": lambda: S.mix(explosion(1.8, 600, 1.0, seed=45), groan(90, 40, 1.8, 0.4, seed=18)),
        # defenses under attack, and the tunnel breaking open
        "defense_hit": lambda: S.mix(metal([520, 830, 1310], 0.12, 0.3), thud(120, 0.08, 0.4, seed=24)),
        "defense_break": lambda: S.mix(metal([380, 610, 990, 1700], 0.6, 0.45),
                                       explosion(0.5, 1800, 0.45, seed=47)),
        "fuse": lambda: S.scale(S.apply(S.highpass(S.noise(0.6, seed=29), 2500),
                                        S.env_adsr(S.n_samples(0.6), 0.02, 0.1, 0.8, 0.2)), 0.22),
        "rumble": lambda: S.scale(S.apply(S.lowpass(S.noise(1.6, seed=48), 160),
                                          S.env_adsr(S.n_samples(1.6), 0.4, 0.2, 0.9, 0.6)), 1.6),
        "tunnel_burst": lambda: S.mix(explosion(1.6, 700, 1.0, seed=49),
                                      groan(120, 60, 1.4, 0.5, rough=0.6, seed=25),
                                      groan(170, 90, 1.2, 0.35, rough=0.6, seed=26)),
        # pickups and building
        "coin": lambda: blip([m("B5"), m("E6")], 0.055, 0.5, 0.22),
        "ammo_pickup": lambda: S.concat(click(1500, 0.03, 0.4), blip([m("C5"), m("G5")], 0.05, 0.25, 0.2)),
        "weapon_pickup": lambda: blip([m("C5"), m("E5"), m("G5"), m("C6")], 0.06, 0.25, 0.25),
        "resupply": lambda: blip([m("G4"), m("C5"), m("E5"), m("G5"), m("C6")], 0.06, 0.5, 0.22),
        "loot_open": lambda: S.concat(thud(260, 0.06, 0.45, seed=27),
                                      blip([m("C5"), m("E5"), m("G5"), m("B5"), m("D6"), m("G6")],
                                           0.05, 0.25, 0.22)),
        "build_tick": lambda: click(1200, 0.02, 0.25, seed=61),
        "build_done": lambda: S.concat(thud(200, 0.06, 0.5), blip([m("C5"), m("G5"), m("C6")], 0.06, 0.25, 0.25)),
        "denied": lambda: S.scale(S.pulse(110, 0.18, 0.5, 1.0), 0.18),
        # menus
        "menu_move": lambda: blip([m("A5")], 0.035, 0.5, 0.15),
        "menu_select": lambda: blip([m("E5"), m("A5")], 0.05, 0.25, 0.2),
        "page": lambda: swoosh(0.14, 0.25, seed=33),
        # story: Ranger Kate's radio and the typewriter captions
        # radio on and off: a short, clean two-note beep (up when she comes on, down when she goes)
        "radio_on": lambda: blip([79, 86], 0.06, 0.5, 0.22),
        "radio_off": lambda: blip([86, 79], 0.05, 0.5, 0.16),
        "type": lambda: click(3200, 0.012, 0.12, seed=73),
    }


# ================================================================ music
def _kit(vol=1.0):
    return S.Drums(vol)


def song_title():
    s = S.Song(96, 16)
    lead = S.Instrument("pulse", 0.25, 0.16, vibrato=0.008, decay=0.2, sustain=0.6, release=0.1)
    arp = S.Instrument("pulse", 0.125, 0.05, decay=0.05, sustain=0.5)
    bass = S.Instrument("tri", vol=0.28, sustain=0.9, release=0.05)
    chords = ["Am", "F", "C", "G", "Am", "F", "E", "E"]
    mel = ("A4:4 C5:4 E5:6 D5:2 | C5:4 A4:4 F4:8 | G4:4 C5:4 E5:4 G5:4 | F5:6 E5:2 D5:8 | "
           "A4:4 C5:4 E5:6 D5:2 | C5:4 A4:4 F5:6 E5:2 | D5:4 B4:4 G#4:4 B4:4 | E5:12 -:4")
    for half in (0, 8):
        s.bass(bass, chords, "4", half)
        s.arp(arp, chords, "updown", half)
    s.melody(lead, mel, 8)
    s.drums(_kit(0.8), {"kick": "x.......x.......", "snare": "....x.......x...",
                        "hat": "..x...x...x...x."}, 8)
    s.drums(_kit(0.8), {"hat": "..x...x...x...x."}, 0, 8)
    return s


def song_menu():
    s = S.Song(88, 8)
    lead = S.Instrument("pulse", 0.5, 0.11, vibrato=0.006, attack=0.01, decay=0.3, sustain=0.5, release=0.15)
    arp = S.Instrument("pulse", 0.25, 0.06, decay=0.06, sustain=0.4)
    bass = S.Instrument("tri", vol=0.26, sustain=0.9)
    chords = ["Dm", "Bb", "F", "C", "Dm", "Bb", "Gm", "A"]
    s.bass(bass, chords, "4")
    s.arp(arp, chords, "up", rate=2)
    s.melody(lead, "F5:8 E5:4 D5:4 | D5:8 F5:4 A#4:4 | C5:8 A4:8 | G4:8 E4:8 | "
                   "F5:8 E5:4 D5:4 | D5:6 E5:2 F5:4 G5:4 | A#5:8 A5:4 G5:4 | A5:12 -:4")
    s.drums(_kit(0.6), {"kick": "x...............", "hat": "x...x...x...x..."})
    return s


def song_build():
    s = S.Song(80, 8)
    lead = S.Instrument("tri", vol=0.2, attack=0.02, decay=0.3, sustain=0.6, release=0.2)
    pad = S.Instrument("pulse", 0.125, 0.035, attack=0.3, decay=0.5, sustain=0.8, release=0.4)
    arp = S.Instrument("pulse", 0.25, 0.05, decay=0.08, sustain=0.3)
    bass = S.Instrument("tri", vol=0.25, sustain=0.9, release=0.2)
    chords = ["Em", "C", "Am", "B7", "Em", "C", "D", "B7"]
    s.bass(bass, chords, "long")
    s.pad(pad, chords)
    s.arp(arp, chords, "updown", rate=2)
    s.melody(lead, "B4:8 G4:8 | E5:8 C5:8 | A4:6 B4:2 C5:8 | D#5:8 B4:8 | "
                   "B4:8 G4:4 A4:4 | G5:8 E5:8 | F#5:8 D5:4 E5:4 | D#5:12 -:4")
    s.drums(_kit(0.5), {"kick": "x.......x.......", "hat": "..x...x...x...x."})
    return s


def _combat(bpm, chords, mel, bass_pat, drums_a, drums_b, key_shift=0):
    s = S.Song(bpm, 16)
    lead = S.Instrument("pulse", 0.25, 0.14, vibrato=0.006, decay=0.1, sustain=0.55, release=0.03)
    lead2 = S.Instrument("pulse", 0.5, 0.1, vibrato=0.006, decay=0.1, sustain=0.5, release=0.03)
    arp = S.Instrument("pulse", 0.125, 0.045, decay=0.04, sustain=0.4)
    bass = S.Instrument("pulse", 0.5, 0.1, decay=0.05, sustain=0.7, release=0.02)
    sub = S.Instrument("tri", vol=0.22, sustain=0.9, release=0.02)
    kit = _kit()
    for half in (0, 8):
        s.bass(bass, chords, bass_pat, half)
        s.bass(sub, chords, bass_pat, half, octave=-1)
        s.arp(arp, chords, "up", half, octave=2)
    s.melody(lead, mel, 0, key_shift)
    s.melody(lead2, mel, 8, key_shift + 12)          # second pass an octave up
    s.melody(S.Instrument("pulse", 0.125, 0.06, decay=0.1, sustain=0.5), mel, 8, key_shift)
    s.drums(kit, drums_a, 0, 8)
    s.drums(kit, drums_b, 8, 8)
    s.drums(kit, {"crash": "x..............."}, 0, 1)
    s.drums(kit, {"crash": "x..............."}, 8, 1)
    return s


def song_combat1():
    mel = ("A4:2 A4:2 C5:2 A4:2 E5:4 D5:4 | C5:2 B4:2 A4:4 G4:4 A4:4 | "
           "F4:2 A4:2 C5:2 F5:2 E5:4 C5:4 | D5:2 B4:2 G4:4 D5:4 B4:4 | "
           "A4:2 A4:2 C5:2 A4:2 E5:4 G5:4 | F5:2 E5:2 D5:2 C5:2 B4:4 C5:4 | "
           "B4:2 G#4:2 E4:4 B4:4 D5:4 | E5:8 D5:4 B4:4")
    return _combat(132, ["Am", "Am", "F", "G", "Am", "Am", "E", "E"], mel, "8",
                   {"kick": "x.....x.x.......", "snare": "....x.......x...", "hat": "x.x.x.x.x.x.x.x."},
                   {"kick": "x.....x.x.....x.", "snare": "....x.......x...", "hat": "xoxoxoxoxoxoxoxo"})


def song_combat2():
    mel = ("D5:2 F5:2 A5:2 F5:2 D5:2 F5:2 A5:4 | G5:2 F5:2 E5:2 D5:2 E5:4 A4:4 | "
           "A#4:2 D5:2 F5:2 D5:2 A#5:4 A5:4 | G5:2 E5:2 C5:2 E5:2 G5:4 E5:4 | "
           "D5:2 F5:2 A5:2 F5:2 D6:4 C6:4 | A#5:2 A5:2 G5:2 F5:2 E5:4 D5:4 | "
           "C#5:2 E5:2 A5:2 E5:2 C#5:4 E5:4 | A5:8 G5:4 E5:4")
    return _combat(144, ["Dm", "Dm", "Bb", "C", "Dm", "Dm", "A", "A"], mel, "gallop",
                   {"kick": "x...x...x...x...", "snare": "....x.......x..x", "hat": "xoxoxoxoxoxoxoxo"},
                   {"kick": "x.x.x...x.x.x...", "snare": "....x.......x.xx", "hat": "xxxxxxxxxxxxxxxx"},
                   key_shift=-12)


def song_combat3():
    mel = ("E5:2 G5:2 B5:2 G5:2 E5:2 F5:2 E5:4 | F5:2 A5:2 C6:2 A5:2 F5:4 E5:4 | "
           "E5:2 B4:2 E5:2 G5:2 B5:4 A5:4 | F#5:2 D5:2 A4:2 D5:2 F#5:4 D5:4 | "
           "E5:2 G5:2 B5:2 E6:2 D6:2 B5:2 G5:4 | F5:2 A5:2 C6:2 F6:2 E6:4 C6:4 | "
           "D6:2 B5:2 G5:2 D5:2 G5:4 B5:4 | A5:2 F5:2 C5:2 F5:2 A5:4 F5:4")
    return _combat(156, ["Em", "F", "Em", "D", "Em", "F", "G", "F"], mel, "16",
                   {"kick": "x.x...x.x.x...x.", "snare": "....x.......x...", "hat": "xxxxxxxxxxxxxxxx"},
                   {"kick": "x.x.x.x.x.x.x.x.", "snare": "....x.......x.x.", "hat": "xxxxxxxxxxxxxxxx",
                    "tom": "..............xx"},
                   key_shift=-12)


def song_boss():
    s = S.Song(150, 16)
    lead = S.Instrument("pulse", 0.5, 0.13, vibrato=0.01, decay=0.15, sustain=0.6, release=0.05)
    harm = S.Instrument("pulse", 0.25, 0.07, vibrato=0.01, decay=0.15, sustain=0.5)
    power = S.Instrument("saw", vol=0.05, attack=0.01, decay=0.2, sustain=0.7, release=0.1)
    bass = S.Instrument("pulse", 0.5, 0.11, decay=0.05, sustain=0.7)
    sub = S.Instrument("tri", vol=0.25, sustain=0.9)
    chords = ["Cm", "Ab", "Bb", "G", "Cm", "Ab", "Bb", "G"]
    mel = ("C5:4 C5:2 D#5:2 G5:4 F5:2 D#5:2 | D#5:4 C5:4 G#4:8 | A#4:4 D5:4 F5:4 A#5:4 | "
           "B4:4 D5:4 G5:4 B5:4 | C6:4 G5:2 D#5:2 C5:4 D#5:2 G5:2 | G#5:4 G5:2 F5:2 D#5:4 C5:4 | "
           "D5:4 F5:2 A#5:2 D6:4 C6:2 A#5:2 | B5:8 G5:4 D5:4")
    kit = _kit()
    for half in (0, 8):
        s.bass(bass, chords, "8", half)
        s.bass(sub, chords, "8", half, octave=-1)
        s.pad(power, [c.rstrip("m") + "5" for c in chords], half, 0)
    s.melody(lead, mel, 0, -12)
    s.melody(lead, mel, 8, 0)
    s.melody(harm, mel, 8, -5)
    s.drums(kit, {"kick": "x..x..x.x..x..x.", "snare": "....x.......x...", "hat": "x.x.x.x.x.x.x.x."}, 0)
    for b in (3, 7, 11, 15):
        s.drums(kit, {"tom": "............x.xx"}, b, 1)
    for b in (0, 8):
        s.drums(kit, {"crash": "x..............."}, b, 1)
    return s


def song_danger():
    s = S.Song(168, 8)
    siren = S.Instrument("pulse", 0.25, 0.12, decay=0.05, sustain=0.7, release=0.01)
    bass = S.Instrument("pulse", 0.5, 0.11, decay=0.04, sustain=0.7)
    sub = S.Instrument("tri", vol=0.24, sustain=0.9)
    chords = ["Am", "Am", "Bb", "Bb", "Am", "Am", "E", "E"]
    a = "A5:2 G#5:2 A5:2 G#5:2 A5:2 E5:2 C5:2 E5:2 "
    b = "A#5:2 A5:2 A#5:2 A5:2 A#5:2 F5:2 D5:2 F5:2 "
    e = "G#5:2 B5:2 E6:2 B5:2 G#5:2 E5:2 B4:2 E5:2 "
    s.melody(siren, a + a + b + b + a + a + e + e)
    s.bass(bass, chords, "16")
    s.bass(sub, chords, "8", octave=-1)
    s.drums(_kit(), {"kick": "x...x...x...x...", "snare": "....x.......x...", "hat": "xxxxxxxxxxxxxxxx"})
    return s


def song_gameover():
    s = S.Song(70, 4)
    lead = S.Instrument("pulse", 0.25, 0.14, vibrato=0.012, attack=0.02, decay=0.4, sustain=0.5, release=0.3)
    pad = S.Instrument("tri", vol=0.12, attack=0.2, decay=0.5, sustain=0.7, release=0.5)
    chords = ["Am", "Dm", "E", "Am"]
    s.pad(pad, chords)
    s.bass(S.Instrument("tri", vol=0.22, sustain=0.9, release=0.3), chords, "long")
    s.melody(lead, "E5:8 C5:8 | D5:8 F4:8 | G#4:8 B4:8 | A4:16")
    s.drums(_kit(0.7), {"tom": "x..............."}, 3, 1)
    return s


def song_victory():
    s = S.Song(120, 8)
    lead = S.Instrument("pulse", 0.25, 0.15, vibrato=0.006, decay=0.15, sustain=0.6, release=0.05)
    harm = S.Instrument("pulse", 0.5, 0.06, decay=0.15, sustain=0.5)
    bass = S.Instrument("tri", vol=0.26, sustain=0.9)
    chords = ["C", "F", "G", "C", "Am", "F", "G", "C"]
    mel = ("C5:2 E5:2 G5:2 C6:6 G5:2 E5:2 | F5:4 A5:4 C6:8 | B5:2 A5:2 G5:2 F5:2 D5:4 B4:4 | C5:12 -:4 | "
           "E5:4 A5:4 C6:4 A5:4 | F5:4 A5:4 C6:4 F6:4 | G5:2 A5:2 B5:2 D6:2 G6:4 F6:4 | E6:12 -:4")
    s.melody(lead, mel)
    s.melody(harm, mel, 0, -12)
    s.bass(bass, chords, "4")
    s.drums(_kit(0.8), {"kick": "x.......x.......", "snare": "x.xx..x.x.xx..x.", "hat": "x...x...x...x..."})
    return s


def song_story():
    """The intro: slow and lonely, a camp fire in the dark."""
    s = S.Song(66, 8)
    lead = S.Instrument("tri", vol=0.2, vibrato=0.01, attack=0.03, decay=0.4, sustain=0.6, release=0.4)
    pad = S.Instrument("pulse", 0.125, 0.03, attack=0.4, decay=0.6, sustain=0.8, release=0.6)
    arp = S.Instrument("pulse", 0.25, 0.035, decay=0.1, sustain=0.3)
    bass = S.Instrument("tri", vol=0.22, sustain=0.9, release=0.4)
    chords = ["Am", "F", "C", "G", "Am", "F", "Dm", "E"]
    s.pad(pad, chords)
    s.bass(bass, chords, "long")
    s.arp(arp, chords, "updown")
    s.melody(lead, "E5:8 C5:8 | A4:12 -:4 | G4:8 C5:8 | B4:12 -:4 | "
                   "E5:8 A5:8 | F5:8 E5:4 C5:4 | D5:8 F5:8 | E5:12 -:4")
    return s


def song_story_calm():
    """The start of the intro: a gentle tune by the camp fire, before anything goes wrong."""
    s = S.Song(76, 8)
    lead = S.Instrument("tri", vol=0.2, vibrato=0.008, attack=0.03, decay=0.4, sustain=0.6, release=0.4)
    pluck = S.Instrument("pulse", 0.25, 0.05, decay=0.12, sustain=0.15, release=0.1)
    pad = S.Instrument("pulse", 0.125, 0.022, attack=0.5, decay=0.6, sustain=0.8, release=0.6)
    bass = S.Instrument("tri", vol=0.2, sustain=0.9, release=0.4)
    chords = ["C", "Am", "F", "G", "C", "Em", "F", "G"]
    s.pad(pad, chords)
    s.bass(bass, chords, "long")
    s.arp(pluck, chords, "updown", rate=2)
    s.melody(lead, "E5:6 D5:2 C5:4 G4:4 | A4:6 C5:2 E5:8 | F5:6 E5:2 C5:4 A4:4 | G4:8 B4:4 D5:4 | "
                   "E5:6 G5:2 E5:4 C5:4 | B4:6 C5:2 B4:4 G4:4 | A4:4 C5:4 F5:4 E5:4 | D5:12 -:4")
    s.drums(_kit(0.35), {"hat": "....o.......o..."})
    return s


def song_story_dread():
    """The intro after you wake up: a heartbeat, a low drone and something moving on the road."""
    s = S.Song(96, 8)
    drone = S.Instrument("saw", vol=0.07, attack=0.6, decay=0.5, sustain=0.9, release=0.5)
    low = S.Instrument("tri", vol=0.26, attack=0.05, sustain=0.9, release=0.3)
    creep = S.Instrument("pulse", 0.125, 0.07, vibrato=0.03, attack=0.25, decay=0.3, sustain=0.7, release=0.4)
    stab = S.Instrument("saw", vol=0.09, attack=0.005, decay=0.25, sustain=0.3, release=0.2)
    chords = ["Dm", "Dm", "Bb", "A", "Dm", "Dm", "Eb", "A"]
    s.bass(low, chords, "long")
    for bar in range(8):                               # a drone with a sour half step above it
        s.note(drone, S.note_to_midi("D3"), bar * 16, 16)
        s.note(drone, S.note_to_midi("Eb3"), bar * 16, 16)
    s.melody(creep, "-:8 A5:8 | G#5:16 | -:8 F5:8 | E5:16 | -:8 A5:8 | D6:12 C#6:4 | -:8 A#5:8 | A5:16")
    for bar, notes in ((2, ("A#3", "D4", "F4")), (3, ("A3", "C#4", "E4")),
                       (6, ("D#3", "G3", "A#3")), (7, ("A3", "C#4", "G4"))):
        for n in notes:                                # sharp stabs when the chord turns
            s.note(stab, S.note_to_midi(n), bar * 16, 3)
    kit = _kit(0.9)
    s.drums(kit, {"kick": "x..x........x..x"})      # heartbeat: ba-dum ... ba-dum
    s.drums(kit, {"tom": "..........x.x.x."}, 7, 1)
    for bar, f0, f1, ln, seed in ((1, 140, 90, 1.6, 101), (4, 175, 110, 1.3, 102), (6, 120, 75, 1.8, 103)):
        s.add(S.scale(groan(f0, f1, ln, 0.5, rough=0.5, seed=seed), 0.55), bar * 16 + 4)   # moans
    return s


def song_sting_scare():
    """The scare in the intro: a harsh stab and a deep boom when the dead appear."""
    s = S.Song(120, 1)
    stab = S.Instrument("saw", vol=0.16, attack=0.002, decay=0.5, sustain=0.35, release=0.4)
    buzz = S.Instrument("pulse", 0.5, 0.1, attack=0.002, decay=0.4, sustain=0.3, release=0.4)
    for n in ("D3", "G#3", "D4", "D#4", "A4"):        # a cluster that should not be together
        s.note(stab, S.note_to_midi(n), 0, 12)
        s.note(buzz, S.note_to_midi(n) + 12, 0, 6)
    s.add(explosion(1.4, 260, 0.9, seed=104), 0)
    s.add(S.scale(groan(110, 60, 1.4, 0.6, rough=0.6, seed=105), 0.7), 2)
    s.drums(_kit(), {"crash": "x..............."}, 0, 1)
    return s


def song_ending():
    """The rescue at sunrise: warm and hopeful."""
    s = S.Song(92, 8)
    lead = S.Instrument("pulse", 0.25, 0.13, vibrato=0.006, attack=0.01, decay=0.2, sustain=0.6, release=0.1)
    harm = S.Instrument("pulse", 0.5, 0.05, decay=0.2, sustain=0.5, release=0.1)
    pad = S.Instrument("tri", vol=0.1, attack=0.2, decay=0.5, sustain=0.7, release=0.4)
    bass = S.Instrument("tri", vol=0.24, sustain=0.9)
    chords = ["C", "G", "Am", "F", "C", "G", "F", "C"]
    mel = ("E5:4 G5:4 C6:8 | B5:4 G5:4 D5:8 | C5:4 E5:4 A5:8 | A5:4 G5:4 F5:8 | "
           "E5:4 G5:4 C6:6 D6:2 | B5:4 G5:4 D6:8 | C6:4 A5:4 F5:4 A5:4 | C6:12 -:4")
    s.pad(pad, chords)
    s.melody(lead, mel)
    s.melody(harm, mel, 0, -12)
    s.bass(bass, chords, "4")
    s.drums(_kit(0.5), {"kick": "x.......x.......", "hat": "..x...x...x...x."})
    return s


def song_sting_wave():
    s = S.Song(120, 1)
    stab = S.Instrument("pulse", 0.5, 0.14, decay=0.1, sustain=0.6, release=0.05)
    brass = S.Instrument("saw", vol=0.1, decay=0.3, sustain=0.7, release=0.3)
    low = S.Instrument("tri", vol=0.3, sustain=0.9, release=0.3)
    for step, length in ((0, 2), (3, 2)):
        for n in ("A3", "E4", "A4"):
            s.note(stab, S.note_to_midi(n), step, length)
        s.note(low, S.note_to_midi("A2"), step, length)
    for n in ("A3", "C4", "E4", "A4"):
        s.note(brass, S.note_to_midi(n), 8, 8)
        s.note(stab, S.note_to_midi(n), 8, 8)
    s.note(low, S.note_to_midi("A1"), 8, 8)
    kit = _kit()
    s.drums(kit, {"tom": "x..x............", "kick": "x..x....x.......", "crash": "........x......."})
    return s


def song_sting_clear():
    s = S.Song(150, 2)
    lead = S.Instrument("pulse", 0.25, 0.16, vibrato=0.006, decay=0.15, sustain=0.6, release=0.1)
    harm = S.Instrument("pulse", 0.5, 0.07, decay=0.15, sustain=0.6, release=0.1)
    s.melody(lead, "C5:1 E5:1 G5:1 C6:1 E5:1 G5:1 C6:1 E6:1 G6:8 -:8")
    s.melody(harm, "-:8 C6:8")
    s.bass(S.Instrument("tri", vol=0.25, sustain=0.9, release=0.1), ["C"], "long", 0)
    s.drums(_kit(), {"snare": "xxxxxxxx", "crash": "........x......."}, 0, 1)
    return s


MUSIC = {
    "title": song_title, "menu": song_menu, "build": song_build, "combat1": song_combat1,
    "combat2": song_combat2, "combat3": song_combat3, "boss": song_boss, "danger": song_danger,
    "gameover": song_gameover, "victory": song_victory, "story": song_story, "ending": song_ending,
    "story_calm": song_story_calm, "story_dread": song_story_dread,
}
STINGS = {"sting_wave": song_sting_wave, "sting_clear": song_sting_clear,
          "sting_scare": song_sting_scare}


# ================================================================ loading
def _prepare_cache():
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    marker = AUDIO_DIR / "VERSION"
    current = marker.read_text().strip() if marker.exists() else ""
    if current != SOUND_VERSION:
        for f in AUDIO_DIR.glob("*.wav"):
            f.unlink()
        marker.write_text(SOUND_VERSION)


def _cached_pcm(name, make):
    path = AUDIO_DIR / (name + ".wav")
    if path.exists():
        return S.read_wav(path), path
    pcm = make()
    S.write_wav(path, pcm)
    return pcm, path


def sound_steps(audio):
    """Loading-screen steps that build (or load) every sound and register it."""
    try:
        _prepare_cache()
    except OSError:
        return []
    steps = []
    for name, make in _sfx().items():
        def load(name=name, make=make):
            pcm, _p = _cached_pcm("sfx_" + name, lambda: S.to_pcm(make()))
            gap = 0.05 if name in ("zombie_hit", "armor_hit", "coin", "shield_block") else 0.03
            audio.add_sound(name, pcm, "sfx", gap)
        steps.append(("SOUND EFFECTS", load))
    for name, make in STINGS.items():
        def load_sting(name=name, make=make):
            pcm, _p = _cached_pcm(name, lambda: make().render())
            audio.add_sound(name, pcm, "music", 0.5)
        steps.append(("MUSIC", load_sting))
    for name, make in MUSIC.items():
        def load_music(name=name, make=make):
            _pcm, path = _cached_pcm("music_" + name, lambda: make().render())
            audio.add_music(name, path)
        steps.append(("MUSIC: %s" % name.upper(), load_music))
    return steps
