"""A tiny chiptune synthesizer in pure Python.

Waveforms (pulse, triangle, saw, noise), envelopes and one-pole filters for
sound effects, plus a step sequencer (Song) for multi-channel music in the
style of 16-bit consoles. Output is mono 16-bit PCM at SAMPLE_RATE.
"""
import array
import itertools
import math
import operator
import random
import wave

SAMPLE_RATE = 22050
SR = SAMPLE_RATE

NOTE_NAMES = {"C": 0, "C#": 1, "DB": 1, "D": 2, "D#": 3, "EB": 3, "E": 4, "F": 5, "F#": 6,
              "GB": 6, "G": 7, "G#": 8, "AB": 8, "A": 9, "A#": 10, "BB": 10, "B": 11}


def note_to_midi(name):
    """'A4' -> 69, 'C#3' -> 49."""
    name = name.upper()
    pitch, octave = name[:-1], int(name[-1])
    return 12 * (octave + 1) + NOTE_NAMES[pitch]


def midi_freq(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


# ---------------------------------------------------------------- raw waves
def n_samples(seconds):
    return max(1, int(seconds * SR))


def pulse(freq, seconds, duty=0.5, vol=1.0):
    inc = freq / SR
    return [vol if (i * inc) % 1.0 < duty else -vol for i in range(n_samples(seconds))]


def triangle(freq, seconds, vol=1.0):
    inc = freq / SR
    return [vol * (4.0 * abs((i * inc) % 1.0 - 0.5) - 1.0) for i in range(n_samples(seconds))]


def saw(freq, seconds, vol=1.0):
    inc = freq / SR
    return [vol * (2.0 * ((i * inc) % 1.0) - 1.0) for i in range(n_samples(seconds))]


def sine(freq, seconds, vol=1.0):
    w = math.tau * freq / SR
    return [vol * math.sin(w * i) for i in range(n_samples(seconds))]


def noise(seconds, vol=1.0, seed=None):
    rng = random.Random(seed)
    return [vol * (rng.random() * 2 - 1) for _ in range(n_samples(seconds))]


def sweep(f0, f1, seconds, shape="sine", vol=1.0, curve=1.0):
    """A tone whose pitch glides from f0 to f1 (exponential-ish when curve > 1)."""
    n = n_samples(seconds)
    incs = [(f0 + (f1 - f0) * ((i / n) ** curve)) / SR for i in range(n)]
    phases = list(itertools.accumulate(incs))
    if shape == "sine":
        return [vol * math.sin(math.tau * p) for p in phases]
    if shape == "square":
        return [vol if p % 1.0 < 0.5 else -vol for p in phases]
    if shape == "saw":
        return [vol * (2.0 * (p % 1.0) - 1.0) for p in phases]
    return [vol * (4.0 * abs(p % 1.0 - 0.5) - 1.0) for p in phases]


# ---------------------------------------------------------------- shaping
def env_adsr(n, attack=0.005, decay=0.05, sustain=0.7, release=0.05):
    a, d, r = n_samples(attack), n_samples(decay), n_samples(release)
    out = []
    for i in range(n):
        if i < a:
            v = i / a
        elif i < a + d:
            v = 1.0 - (1.0 - sustain) * (i - a) / d
        else:
            v = sustain
        if i > n - r:
            v *= max(0.0, (n - i) / r)
        out.append(v)
    return out


def env_exp(n, decay_time):
    """Exponential decay envelope (drums, gunshots)."""
    k = math.exp(-1.0 / max(1.0, decay_time * SR))
    return list(itertools.accumulate([1.0] + [k] * (n - 1), operator.mul))


def apply(samples, env):
    return list(map(operator.mul, samples, env))


def lowpass(samples, cutoff):
    a = 1.0 - math.exp(-math.tau * cutoff / SR)
    out, y = [], 0.0
    for x in samples:
        y += a * (x - y)
        out.append(y)
    return out


def highpass(samples, cutoff):
    low = lowpass(samples, cutoff)
    return list(map(operator.sub, samples, low))


def mix(*tracks):
    n = max(len(t) for t in tracks)
    out = [0.0] * n
    for t in tracks:
        out[:len(t)] = map(operator.add, out[:len(t)], t)
    return out


def delay_echo(samples, seconds, feedback=0.35, repeats=3):
    d = n_samples(seconds)
    out = samples + [0.0] * (d * repeats)
    gain = feedback
    for r in range(1, repeats + 1):
        start = d * r
        out[start:start + len(samples)] = map(operator.add, out[start:start + len(samples)],
                                              [s * gain for s in samples])
        gain *= feedback
    return out


def silence(seconds):
    return [0.0] * n_samples(seconds)


def concat(*parts):
    out = []
    for p in parts:
        out += p
    return out


def scale(samples, vol):
    return [s * vol for s in samples]


def to_pcm(samples, peak=0.95):
    """Normalize gently (only if clipping) and convert to 16-bit."""
    top = max((abs(s) for s in samples), default=0.0)
    g = 1.0 if top <= peak else peak / top
    g *= 32000
    return array.array("h", (int(s * g) for s in samples))


def write_wav(path, pcm):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        data = array.array("h")
        data.frombytes(w.readframes(w.getnframes()))
        return data


# ---------------------------------------------------------------- music
CHORD_SHAPES = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10),
                "dim": (0, 3, 6), "sus": (0, 5, 7), "5": (0, 7, 12)}


def parse_chord(name):
    """'Am' -> (root midi in octave 3, intervals)."""
    root = name[0].upper()
    rest = name[1:]
    if rest[:1] in ("#", "b"):
        root += "#" if rest[0] == "#" else "B"
        rest = rest[1:]
    return note_to_midi(root + "3"), CHORD_SHAPES[rest]


class Instrument:
    """Renders one note to a list of floats. Results are cached per (note, length)."""

    def __init__(self, kind="pulse", duty=0.5, vol=0.2, attack=0.004, decay=0.08, sustain=0.6,
                 release=0.04, vibrato=0.0, octave=0, slide=0.0):
        self.kind = kind
        self.duty = duty
        self.vol = vol
        self.attack, self.decay, self.sustain, self.release = attack, decay, sustain, release
        self.vibrato = vibrato
        self.octave = octave
        self.slide = slide
        self.cache = {}

    def render(self, midi, n):
        key = (midi, n)
        buf = self.cache.get(key)
        if buf is not None:
            return buf
        f = midi_freq(midi + 12 * self.octave)
        if self.vibrato and n > SR * 0.18:
            w = math.tau * 5.5 / SR
            depth = self.vibrato
            onset = int(SR * 0.12)
            incs = [f / SR * (1 + (depth * math.sin(w * i) if i > onset else 0.0))
                    for i in range(n)]
            ph = list(itertools.accumulate(incs))
            raw = self._shape_phases(ph)
        else:
            inc = f / SR
            raw = self._shape_phases([i * inc for i in range(n)])
        env = env_adsr(n, self.attack, self.decay, self.sustain, self.release)
        buf = [s * e * self.vol for s, e in zip(raw, env)]
        self.cache[key] = buf
        return buf

    def _shape_phases(self, ph):
        if self.kind == "pulse":
            d = self.duty
            return [1.0 if p % 1.0 < d else -1.0 for p in ph]
        if self.kind == "tri":
            return [4.0 * abs(p % 1.0 - 0.5) - 1.0 for p in ph]
        if self.kind == "saw":
            return [2.0 * (p % 1.0) - 1.0 for p in ph]
        return [math.sin(math.tau * p) for p in ph]


class Drums:
    """Pre-rendered drum hits."""

    def __init__(self, vol=1.0):
        self.kick = scale(apply(sweep(160, 45, 0.18, "sine", curve=0.5), env_exp(n_samples(0.18), 0.06)),
                          0.55 * vol)
        snare_noise = apply(highpass(noise(0.16, seed=7), 900), env_exp(n_samples(0.16), 0.05))
        snare_tone = apply(sine(190, 0.08), env_exp(n_samples(0.08), 0.03))
        self.snare = scale(mix(snare_noise, snare_tone), 0.32 * vol)
        self.hat = scale(apply(highpass(noise(0.05, seed=3), 5000), env_exp(n_samples(0.05), 0.012)),
                         0.16 * vol)
        self.open_hat = scale(apply(highpass(noise(0.2, seed=4), 4500),
                                    env_exp(n_samples(0.2), 0.06)), 0.12 * vol)
        self.crash = scale(apply(highpass(noise(1.2, seed=9), 2500), env_exp(n_samples(1.2), 0.4)),
                           0.18 * vol)
        self.tom = scale(apply(sweep(220, 90, 0.2, "sine"), env_exp(n_samples(0.2), 0.08)), 0.4 * vol)


class Song:
    """A step sequencer: 16 steps per bar, any number of channels."""

    def __init__(self, bpm, bars, steps_per_bar=16):
        self.bpm = bpm
        self.bars = bars
        self.spb = steps_per_bar
        self.step_samples = SR * 60.0 / bpm / 4.0           # one 16th note
        self.length = int(round(self.step_samples * steps_per_bar * bars))
        self.out = [0.0] * self.length

    def _at(self, step):
        return int(round(step * self.step_samples))

    def add(self, buf, step):
        s = self._at(step)
        if s >= self.length:
            return
        e = min(self.length, s + len(buf))
        self.out[s:e] = map(operator.add, self.out[s:e], buf[:e - s])

    def note(self, inst, midi, step, length_steps):
        n = max(1, int(self.step_samples * length_steps))
        self.add(inst.render(midi, n), step)

    # ------------------------------------------------------------ helpers
    def melody(self, inst, text, start_bar=0, transpose=0):
        """Notes like 'A4:4 C5:2 -:2' (name:length-in-16ths, '-' is a rest).

        A '|' is ignored (bar marks for readability). Returns steps used.
        """
        step = start_bar * self.spb
        for tok in text.split():
            if tok == "|":
                continue
            name, _, ln = tok.partition(":")
            length = int(ln) if ln else 2
            if name != "-":
                self.note(inst, note_to_midi(name) + transpose, step, length)
            step += length
        return step - start_bar * self.spb

    def bass(self, inst, chords, pattern="8", start_bar=0, octave=-1):
        for bi, ch in enumerate(chords):
            root, shape = parse_chord(ch)
            root += 12 * octave
            base = (start_bar + bi) * self.spb
            if pattern == "8":
                for k in range(8):
                    m = root + (12 if k % 4 == 3 else 0)
                    self.note(inst, m, base + k * 2, 2)
            elif pattern == "4":
                for k in range(4):
                    self.note(inst, root + (shape[2] if k == 2 else 0), base + k * 4, 4)
            elif pattern == "16":
                for k in range(16):
                    self.note(inst, root + (12 if k % 8 == 6 else 0), base + k, 1)
            elif pattern == "long":
                self.note(inst, root, base, self.spb)
            elif pattern == "gallop":
                for k in range(4):
                    for off, ln in ((0, 2), (2, 1), (3, 1)):
                        self.note(inst, root, base + k * 4 + off, ln)

    def arp(self, inst, chords, pattern="up", start_bar=0, octave=1, rate=1):
        for bi, ch in enumerate(chords):
            root, shape = parse_chord(ch)
            tones = [root + 12 * octave + i for i in shape]
            tones = tones + [tones[0] + 12]
            if pattern == "updown":
                seq = tones + tones[-2:0:-1]
            elif pattern == "down":
                seq = tones[::-1]
            else:
                seq = tones
            base = (start_bar + bi) * self.spb
            for k in range(0, self.spb, rate):
                self.note(inst, seq[(k // rate) % len(seq)], base + k, rate)

    def pad(self, inst, chords, start_bar=0, octave=1):
        for bi, ch in enumerate(chords):
            root, shape = parse_chord(ch)
            for i in shape[:3]:
                self.note(inst, root + 12 * octave + i, (start_bar + bi) * self.spb, self.spb)

    def drums(self, kit, patterns, start_bar=0, bars=None):
        """patterns: dict of 'kick'/'snare'/'hat'/'open'/'crash'/'tom' -> 16-char string."""
        bars = bars or self.bars - start_bar
        for b in range(bars):
            base = (start_bar + b) * self.spb
            for name, pat in patterns.items():
                buf = getattr(kit, "open_hat" if name == "open" else name)
                for k, ch in enumerate(pat):
                    if ch == "x":
                        self.add(buf, base + k)
                    elif ch == "o":
                        self.add(scale(buf, 0.5), base + k)

    def render(self):
        return to_pcm(self.out, peak=0.9)
