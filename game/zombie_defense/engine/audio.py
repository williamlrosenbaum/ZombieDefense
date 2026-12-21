"""Sound output without pygame.

Every backend offers the same small set of calls: play a sound effect held as
16-bit PCM, and open / play / stop / set the volume of a looping music track.

  Windows  a pool of waveOut "voices" for effects and MCI for music (winmm.dll
           through ctypes). Windows mixes the voices.
  macOS    one AudioQueue per voice and one per music track (AudioToolbox
           through ctypes). macOS mixes the queues.
  afplay   macOS fallback: each sound plays through the `afplay` command that
           ships with macOS. Laggier, but needs nothing but the system.
  silent   anything else, or when a backend fails: the game runs without sound.

Set the environment variable ZD_AUDIO to "afplay" or "off" to force a backend.
If a backend raises an error mid-game, the engine writes audio.log and goes
silent instead of crashing.
"""
import array
import ctypes
import os
import shutil
import subprocess
import sys
import time
import traceback
import wave

SAMPLE_RATE = 22050
WHDR_DONE = 0x00000001


def _log(text):
    """Note an audio problem in audio.log next to main.py (never raises)."""
    try:
        from .. import config as C
        with open(C.BASE_DIR / "audio.log", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text.rstrip() + "\n")
    except Exception:                                       # noqa: BLE001
        pass


class _SilentBackend:
    name = "silent"
    available = False

    def __init__(self, *_a, **_k):
        pass

    def play_pcm(self, buf, nbytes):
        return None

    def music_open(self, name, path):
        pass

    def music_play(self, name, loop, volume):
        pass

    def music_stop(self, name):
        pass

    def music_volume(self, name, level):
        pass

    def music_master(self, name, volume):
        pass

    def update(self):
        pass

    def close(self):
        pass


# ===================================================================== Windows
class _WinBackend(_SilentBackend):
    """Thin ctypes wrapper over winmm.dll (waveOut + MCI)."""

    name = "windows"
    available = True

    def __init__(self, voices=16):
        from ctypes import wintypes
        self.wt = wintypes
        self.winmm = ctypes.WinDLL("winmm")

        class WAVEFORMATEX(ctypes.Structure):
            _fields_ = [("wFormatTag", wintypes.WORD), ("nChannels", wintypes.WORD),
                        ("nSamplesPerSec", wintypes.DWORD), ("nAvgBytesPerSec", wintypes.DWORD),
                        ("nBlockAlign", wintypes.WORD), ("wBitsPerSample", wintypes.WORD),
                        ("cbSize", wintypes.WORD)]

        class WAVEHDR(ctypes.Structure):
            _fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", wintypes.DWORD),
                        ("dwBytesRecorded", wintypes.DWORD), ("dwUser", ctypes.c_size_t),
                        ("dwFlags", wintypes.DWORD), ("dwLoops", wintypes.DWORD),
                        ("lpNext", ctypes.c_void_p), ("reserved", ctypes.c_size_t)]

        self.WAVEHDR = WAVEHDR
        HWAVEOUT = ctypes.c_void_p
        w = self.winmm
        w.waveOutOpen.argtypes = [ctypes.POINTER(HWAVEOUT), wintypes.UINT,
                                  ctypes.POINTER(WAVEFORMATEX), ctypes.c_size_t,
                                  ctypes.c_size_t, wintypes.DWORD]
        for fn in (w.waveOutPrepareHeader, w.waveOutUnprepareHeader, w.waveOutWrite):
            fn.argtypes = [HWAVEOUT, ctypes.POINTER(WAVEHDR), wintypes.UINT]
        w.waveOutReset.argtypes = [HWAVEOUT]
        w.waveOutClose.argtypes = [HWAVEOUT]
        w.mciSendStringW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.UINT,
                                     wintypes.HANDLE]

        fmt = WAVEFORMATEX(1, 1, SAMPLE_RATE, SAMPLE_RATE * 2, 2, 16, 0)
        self.voices = []
        for _ in range(voices):
            h = HWAVEOUT()
            if w.waveOutOpen(ctypes.byref(h), 0xFFFFFFFF, ctypes.byref(fmt), 0, 0, 0) == 0:
                self.voices.append({"h": h, "hdr": None, "buf": None, "t": 0.0})
        if not self.voices:
            raise OSError("no audio output device")
        self._mci_buf = ctypes.create_unicode_buffer(256)

    def _release(self, v, reset):
        if v["hdr"] is not None:
            if reset:
                self.winmm.waveOutReset(v["h"])
            self.winmm.waveOutUnprepareHeader(v["h"], ctypes.byref(v["hdr"]),
                                              ctypes.sizeof(self.WAVEHDR))
            v["hdr"] = None
            v["buf"] = None

    def play_pcm(self, buf, nbytes):
        """Play a ctypes buffer on a free voice (stealing the oldest if needed)."""
        free = None
        for v in self.voices:
            if v["hdr"] is None or (v["hdr"].dwFlags & WHDR_DONE):
                free = v
                break
        reset = free is None
        if free is None:
            free = min(self.voices, key=lambda v: v["t"])
        self._release(free, reset)
        hdr = self.WAVEHDR()
        hdr.lpData = ctypes.cast(buf, ctypes.c_void_p)
        hdr.dwBufferLength = nbytes
        size = ctypes.sizeof(self.WAVEHDR)
        if self.winmm.waveOutPrepareHeader(free["h"], ctypes.byref(hdr), size) == 0:
            free["hdr"], free["buf"], free["t"] = hdr, buf, time.perf_counter()
            self.winmm.waveOutWrite(free["h"], ctypes.byref(hdr), size)
        return free

    # music through MCI: the "mpegvideo" device loops a WAV and can set its volume
    def mci(self, cmd):
        self.winmm.mciSendStringW(cmd, self._mci_buf, 255, None)
        return self._mci_buf.value

    @staticmethod
    def _alias(name):
        return "zd_" + name

    def music_open(self, name, path):
        self.mci('open "%s" type mpegvideo alias %s' % (path, self._alias(name)))

    def music_play(self, name, loop, volume):
        alias = self._alias(name)
        self.mci("seek %s to start" % alias)
        self.mci("play %s%s" % (alias, " repeat" if loop else ""))

    def music_stop(self, name):
        self.mci("stop %s" % self._alias(name))

    def music_volume(self, name, level):
        self.mci("setaudio %s volume to %d" % (self._alias(name), int(1000 * level)))

    def close(self):
        self.mci("close all")
        for v in self.voices:
            self._release(v, True)
            self.winmm.waveOutClose(v["h"])
        self.voices = []


# ======================================================================= macOS
class _ASBD(ctypes.Structure):
    """AudioStreamBasicDescription."""
    _fields_ = [("mSampleRate", ctypes.c_double), ("mFormatID", ctypes.c_uint32),
                ("mFormatFlags", ctypes.c_uint32), ("mBytesPerPacket", ctypes.c_uint32),
                ("mFramesPerPacket", ctypes.c_uint32), ("mBytesPerFrame", ctypes.c_uint32),
                ("mChannelsPerFrame", ctypes.c_uint32), ("mBitsPerChannel", ctypes.c_uint32),
                ("mReserved", ctypes.c_uint32)]


class _AQBuffer(ctypes.Structure):
    """AudioQueueBuffer."""
    _fields_ = [("mAudioDataBytesCapacity", ctypes.c_uint32), ("mAudioData", ctypes.c_void_p),
                ("mAudioDataByteSize", ctypes.c_uint32), ("mUserData", ctypes.c_void_p),
                ("mPacketDescriptionCapacity", ctypes.c_uint32),
                ("mPacketDescriptions", ctypes.c_void_p),
                ("mPacketDescriptionCount", ctypes.c_uint32)]


_AQBufferRef = ctypes.POINTER(_AQBuffer)
_AQ_CALLBACK = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
_LPCM = 0x6C70636D                  # 'lpcm'
_PCM_FLAGS = 0x4 | 0x8              # signed integer | packed (little-endian: Intel and Apple chips)
_AQ_VOLUME = 1                      # kAudioQueueParam_Volume


class _MacVoice:
    """One AudioQueue with one buffer, for sound effects."""

    def __init__(self, be):
        self.be = be
        self.q = be.new_queue(self)
        self.buf = None
        self.cap = 0
        self.busy = False           # the queue holds our buffer (cleared by its callback)
        self.started = False
        self.t = 0.0

    def done(self, _buf):
        self.busy = False

    def play(self, data, nbytes):
        be, lib = self.be, self.be.lib
        if self.busy:               # stealing a voice that is still playing
            self.busy = False
            lib.AudioQueueStop(self.q, True)
            self.started = False
        if nbytes > self.cap:
            if self.buf:
                lib.AudioQueueFreeBuffer(self.q, self.buf)
            self.buf = be.new_buffer(self.q, nbytes)
            self.cap = nbytes
        b = self.buf.contents
        ctypes.memmove(b.mAudioData, data, nbytes)
        b.mAudioDataByteSize = nbytes
        self.busy, self.t = True, time.perf_counter()
        if lib.AudioQueueEnqueueBuffer(self.q, self.buf, 0, None) != 0:
            # the queue still owned the buffer: restart it from scratch
            lib.AudioQueueStop(self.q, True)
            self.started = False
            if lib.AudioQueueEnqueueBuffer(self.q, self.buf, 0, None) != 0:
                self.busy = False
                return
        if not self.started:
            be.check(lib.AudioQueueStart(self.q, None), "AudioQueueStart")
            self.started = True


class _MacTrack:
    """One AudioQueue per music track. Looping keeps two copies of the track queued
    and re-queues each copy as it finishes, so the loop never runs dry."""

    def __init__(self, be, path):
        self.be = be
        with wave.open(str(path), "rb") as w:
            data = w.readframes(w.getnframes())
        self.nbytes = len(data)
        self.q = be.new_queue(self)
        self.bufs = []
        for _ in range(2):
            b = be.new_buffer(self.q, self.nbytes)
            ctypes.memmove(b.contents.mAudioData, data, self.nbytes)
            b.contents.mAudioDataByteSize = self.nbytes
            self.bufs.append(b)
        self.playing = False
        self.loop = True
        self.started = False

    def done(self, buf):
        if self.playing and self.loop and buf:
            self.be.lib.AudioQueueEnqueueBuffer(self.q, ctypes.cast(buf, _AQBufferRef), 0, None)

    def play(self, loop):
        lib = self.be.lib
        self.playing = False
        if self.started:
            lib.AudioQueueStop(self.q, True)
            self.started = False
        self.loop, self.playing = loop, True
        for b in (self.bufs if loop else self.bufs[:1]):
            lib.AudioQueueEnqueueBuffer(self.q, b, 0, None)
        self.be.check(lib.AudioQueueStart(self.q, None), "AudioQueueStart")
        self.started = True

    def stop(self):
        self.playing = False
        if self.started:
            self.be.lib.AudioQueueStop(self.q, True)
            self.started = False

    def volume(self, level):
        self.be.lib.AudioQueueSetParameter(self.q, _AQ_VOLUME, max(0.0, min(1.0, level)))


class _MacBackend(_SilentBackend):
    """AudioToolbox AudioQueues through ctypes."""

    name = "macos"
    available = True
    LIBRARY = "/System/Library/Frameworks/AudioToolbox.framework/AudioToolbox"

    def __init__(self, voices=16, lib=None):
        self.lib = lib or ctypes.CDLL(self.LIBRARY)
        self._declare()
        self.fmt = _ASBD(float(SAMPLE_RATE), _LPCM, _PCM_FLAGS, 2, 1, 2, 1, 16, 0)
        self.owners = {}                        # queue address -> voice or track
        self._callback = _AQ_CALLBACK(self._on_done)     # kept alive as long as the queues
        self.voices = [_MacVoice(self) for _ in range(voices)]
        self.tracks = {}

    def _declare(self):
        L, vp, u32 = self.lib, ctypes.c_void_p, ctypes.c_uint32
        sig = {
            "AudioQueueNewOutput": [ctypes.POINTER(_ASBD), _AQ_CALLBACK, vp, vp, vp, u32,
                                    ctypes.POINTER(vp)],
            "AudioQueueAllocateBuffer": [vp, u32, ctypes.POINTER(_AQBufferRef)],
            "AudioQueueFreeBuffer": [vp, _AQBufferRef],
            "AudioQueueEnqueueBuffer": [vp, _AQBufferRef, u32, vp],
            "AudioQueueStart": [vp, vp],
            "AudioQueueStop": [vp, ctypes.c_bool],
            "AudioQueueSetParameter": [vp, u32, ctypes.c_float],
            "AudioQueueDispose": [vp, ctypes.c_bool],
        }
        for fname, args in sig.items():
            fn = getattr(L, fname)
            fn.argtypes = args
            fn.restype = ctypes.c_int32

    @staticmethod
    def check(status, what):
        if status != 0:
            raise OSError("%s failed (OSStatus %d)" % (what, status))

    # called on an AudioQueue thread when a queue is finished with a buffer
    def _on_done(self, _user, queue, buf):
        try:
            owner = self.owners.get(queue or 0)
            if owner is not None:
                owner.done(buf)
        except Exception:                                   # noqa: BLE001
            pass

    def new_queue(self, owner):
        q = ctypes.c_void_p()
        self.check(self.lib.AudioQueueNewOutput(ctypes.byref(self.fmt), self._callback, None,
                                                None, None, 0, ctypes.byref(q)),
                   "AudioQueueNewOutput")
        self.owners[q.value] = owner
        return q

    def new_buffer(self, q, nbytes):
        b = _AQBufferRef()
        self.check(self.lib.AudioQueueAllocateBuffer(q, nbytes, ctypes.byref(b)),
                   "AudioQueueAllocateBuffer")
        return b

    def play_pcm(self, buf, nbytes):
        free = None
        for v in self.voices:
            if not v.busy:
                free = v
                break
        if free is None:
            free = min(self.voices, key=lambda v: v.t)
        free.play(buf, nbytes)
        return free

    def music_open(self, name, path):
        self.tracks[name] = _MacTrack(self, path)

    def music_play(self, name, loop, volume):
        self.tracks[name].play(loop)

    def music_stop(self, name):
        self.tracks[name].stop()

    def music_volume(self, name, level):
        self.tracks[name].volume(level)

    def close(self):
        owners = list(self.owners.items())
        self.owners = {}
        for q, _owner in owners:
            self.lib.AudioQueueDispose(q, True)
        self.voices, self.tracks = [], {}


# ===================================================================== afplay
class _AfplayBackend(_SilentBackend):
    """macOS fallback: every sound is a short-lived `afplay` process.

    Effects are written to WAV files once (per volume setting) and played from
    disk. Music loops by restarting afplay when it ends; it can't fade, so the
    tracks cut over instead of cross-fading."""

    name = "afplay"
    available = True
    MAX_SFX = 8                     # effects allowed at once; extra ones are skipped

    def __init__(self, folder=None, player=None):
        self.player = player or shutil.which("afplay")
        if not self.player:
            raise OSError("afplay not found")
        if folder is None:
            from .. import config as C
            folder = C.CACHE_DIR / "afplay"
        self.folder = folder
        os.makedirs(str(folder), exist_ok=True)
        self.files = {}             # id(buffer) -> (buffer, path); the buffer is kept so ids stay unique
        self.sfx_procs = []
        self.paths = {}             # music name -> wav path
        self.music = {}             # name -> {"proc", "loop", "volume"}

    def _spawn(self, path, volume=None):
        args = [self.player]
        if volume is not None:
            args += ["-v", "%.2f" % volume]
        return subprocess.Popen(args + [str(path)], stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _file_for(self, buf, nbytes):
        hit = self.files.get(id(buf))
        if hit is not None and hit[0] is buf:
            return hit[1]
        path = os.path.join(str(self.folder), "sfx_%d.wav" % len(self.files))
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SAMPLE_RATE)
            w.writeframes(ctypes.string_at(buf, nbytes))
        self.files[id(buf)] = (buf, path)
        return path

    def play_pcm(self, buf, nbytes):
        self.sfx_procs = [p for p in self.sfx_procs if p.poll() is None]
        if len(self.sfx_procs) >= self.MAX_SFX:
            return None
        proc = self._spawn(self._file_for(buf, nbytes))
        self.sfx_procs.append(proc)
        return proc

    def music_open(self, name, path):
        self.paths[name] = str(path)

    def _kill(self, name):
        m = self.music.pop(name, None)
        if m and m["proc"] and m["proc"].poll() is None:
            m["proc"].terminate()

    def music_play(self, name, loop, volume):
        self._kill(name)
        proc = self._spawn(self.paths[name], volume) if volume > 0.001 else None
        self.music[name] = {"proc": proc, "loop": loop, "volume": volume}

    def music_stop(self, name):
        self._kill(name)

    def music_master(self, name, volume):
        """The music volume setting changed: restart the track at the new volume."""
        m = self.music.get(name)
        if m and abs(m["volume"] - volume) > 0.001:
            self.music_play(name, m["loop"], volume)

    def update(self):
        for name, m in list(self.music.items()):
            if m["loop"] and m["proc"] and m["proc"].poll() is not None:
                m["proc"] = self._spawn(self.paths[name], m["volume"])

    def close(self):
        for name in list(self.music):
            self._kill(name)
        for p in self.sfx_procs:
            if p.poll() is None:
                p.terminate()
        self.sfx_procs = []


def _make_backend():
    choice = os.environ.get("ZD_AUDIO", "").strip().lower()
    if choice in ("off", "silent", "none"):
        return _SilentBackend()
    if sys.platform == "win32":
        try:
            return _WinBackend()
        except OSError as e:
            _log("Windows audio unavailable: %s" % e)
    elif sys.platform == "darwin":
        if choice != "afplay":
            try:
                return _MacBackend()
            except Exception:                               # noqa: BLE001
                _log("macOS AudioQueue unavailable, trying afplay:\n" + traceback.format_exc())
        try:
            return _AfplayBackend()
        except Exception:                                   # noqa: BLE001
            _log("afplay unavailable:\n" + traceback.format_exc())
    return _SilentBackend()


# ================================================================ the engine
class Sound:
    """A sound effect held as PCM, re-scaled whenever its volume changes."""

    def __init__(self, samples, bus="sfx", gap=0.03):
        self.samples = samples          # array('h')
        self.bus = bus                  # "sfx" or "music" (stings follow music volume)
        self.gap = gap                  # min seconds between two plays (spam guard)
        self.last = -1.0
        self.buffer = None
        self.nbytes = 0

    def scale(self, volume):
        if volume >= 0.999:
            data = self.samples
        else:
            data = array.array("h", (int(s * volume) for s in self.samples))
        raw = data.tobytes()
        self.buffer = ctypes.create_string_buffer(raw, len(raw))
        self.nbytes = len(raw)


class MusicPlayer:
    """Plays one looping track at a time, with a short cross-fade."""

    FADE = 0.6

    def __init__(self, call):
        self.call = call                # AudioEngine.call: runs a backend method safely
        self.tracks = {}                # name -> file path
        self.opened = set()
        self.current = None
        self.fading = []                # [name, level, level lost per second] being faded out
        self.volume = 0.7
        self.level = 0.0                # current track's fade-in level 0..1
        self.fade_in = self.FADE        # seconds the current track takes to fade in
        self.loop = True

    def register(self, name, path):
        self.tracks[name] = str(path)

    def _open(self, name):
        if name not in self.opened:
            self.call("music_open", name, self.tracks[name])
            self.opened.add(name)

    def _set_vol(self, name, level):
        self.call("music_volume", name, self.volume * level)

    def play(self, name, loop=True, restart=False, fade=None):
        """Start a track. fade: seconds to cross-fade (None = FADE, 0 = an instant cut)."""
        if name not in self.tracks:
            return
        if name == self.current and not restart:
            return
        fade = self.FADE if fade is None else fade
        self.stop(fade)
        if fade <= 0:                           # a hard cut also silences tracks still fading out
            for f in self.fading:
                if f[0] != name:
                    self.call("music_stop", f[0])
            self.fading = []
        self.fading = [f for f in self.fading if f[0] != name]
        self._open(name)
        self.current, self.loop = name, loop
        self.level = 1.0 if fade <= 0 else 0.0
        self.fade_in = max(fade, 0.01)
        self._set_vol(name, self.level)
        self.call("music_play", name, loop, self.volume)

    def stop(self, fade=None):
        """Fade the current track out over `fade` seconds (0 = stop at once)."""
        fade = self.FADE if fade is None else fade
        if self.current:
            self.fading = [f for f in self.fading if f[0] != self.current]
            if fade <= 0:
                self.call("music_stop", self.current)
            else:
                self.fading.append([self.current, self.level, self.level / fade])
            self.current = None

    def set_volume(self, volume):
        self.volume = volume
        if self.current:
            self._set_vol(self.current, self.level)
            self.call("music_master", self.current, volume)

    def update(self, dt):
        if self.current and self.level < 1.0:
            self.level = min(1.0, self.level + dt / self.fade_in)
            self._set_vol(self.current, self.level)
        for f in self.fading[:]:
            f[1] -= f[2] * dt                       # [name, level, level lost per second]
            if f[1] <= 0:
                self.call("music_stop", f[0])
                self.fading.remove(f)
            else:
                self._set_vol(f[0], f[1])


class AudioEngine:
    def __init__(self, backend=None):
        self.backend = backend if backend is not None else _make_backend()
        self.sounds = {}
        self.music = MusicPlayer(self.call)
        self.sfx_volume = 0.8
        self.music_volume = 0.7
        self.enabled = self.backend.available

    def call(self, method, *args):
        """Run a backend call; if it fails, log it and carry on in silence."""
        try:
            return getattr(self.backend, method)(*args)
        except Exception:                                   # noqa: BLE001
            _log("%s audio failed in %s, sound turned off:\n%s"
                 % (self.backend.name, method, traceback.format_exc()))
            broken, self.backend = self.backend, _SilentBackend()
            self.enabled = False
            try:
                broken.close()
            except Exception:                               # noqa: BLE001
                pass
            return None

    # ------------------------------------------------------------ loading
    def add_sound(self, name, samples, bus="sfx", gap=0.03):
        snd = Sound(samples, bus, gap)
        snd.scale(self._bus_volume(bus))
        self.sounds[name] = snd

    def add_music(self, name, path):
        self.music.register(name, path)

    def _bus_volume(self, bus):
        return self.music_volume if bus == "music" else self.sfx_volume

    # ------------------------------------------------------------ settings
    def set_volumes(self, sfx, music):
        if abs(sfx - self.sfx_volume) > 1e-6:
            self.sfx_volume = sfx
            for s in self.sounds.values():
                if s.bus == "sfx":
                    s.scale(sfx)
        if abs(music - self.music_volume) > 1e-6:
            self.music_volume = music
            for s in self.sounds.values():
                if s.bus == "music":
                    s.scale(music)
            self.music.set_volume(music)

    # ------------------------------------------------------------ playback
    def sfx(self, name):
        snd = self.sounds.get(name)
        if snd is None or snd.buffer is None or not self.enabled:
            return
        if self._bus_volume(snd.bus) <= 0.001:
            return
        now = time.perf_counter()
        if now - snd.last < snd.gap:
            return
        snd.last = now
        self.call("play_pcm", snd.buffer, snd.nbytes)

    def play_music(self, name, loop=True, restart=False, fade=None):
        self.music.play(name, loop, restart, fade)

    def stop_music(self, fade=None):
        self.music.stop(fade)

    def update(self, dt):
        self.music.update(dt)
        self.call("update")

    def close(self):
        self.backend.close()
