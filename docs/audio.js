// Sound in the browser. The game decides what plays and how loud; this file fetches the
// sounds that build.py baked, unpacks them, and plays them through Web Audio.
//
// Sounds are 22,050 Hz mono, packed about 2:1: each 32 samples are one byte of step size and
// 32 signed bytes. Effects come in one file; each music track has its own, fetched in the
// background.

const RATE = 22050;
const VOICES = 16;                      // like the desktop game: the oldest effect makes room
const BLOCK = 32;

export function unpack(bytes, count) {
  const out = new Float32Array(count);
  let at = 0, scale = 0;
  for (let i = 0; i < count; i++) {
    if (i % BLOCK === 0) scale = (bytes[at++] + 1) / 32768;
    out[i] = ((bytes[at++] << 24) >> 24) * scale;       // the byte as a signed number
  }
  return out;
}

export class GameAudio {
  constructor(muted) {
    this.muted = muted;                 // ?mute in the address: for testing in silence
    this.ctx = null;
    this.effects = null;                // the effects file, once it has arrived
    this.index = { sounds: {}, music: {} };
    this.buffers = new Map();
    this.voices = [];
    this.tracks = new Map();
    this.played = {};                   // name -> times played (for testing)
  }

  /** Start downloading. Never holds the game up, and never stops it from running. */
  load(index) {
    this.index = index;
    for (const name of Object.keys(index.music)) {
      this.tracks.set(name, { name, level: 0, wanted: false, loop: true, src: null, gain: null,
        data: null });
    }
    this.get(index.files.sounds).then((b) => { this.effects = b; }).catch(console.warn);
    (async () => {                      // one at a time, in the order a visitor hears them
      for (const t of this.tracks.values()) await this.fetchTrack(t).catch(console.warn);
    })();
  }

  async get(file) {
    const r = await fetch(file);
    if (!r.ok) throw new Error(`${file}: ${r.status}`);
    return new Uint8Array(await r.arrayBuffer());
  }

  fetchTrack(t) {
    t.data ??= this.get(this.index.files[t.name]).catch((e) => { t.data = null; throw e; });
    return t.data;
  }

  /** Browsers only allow sound after a click, so this runs when Play is pressed. */
  unlock() {
    if (this.ctx) return;
    const Ctx = window.AudioContext ?? window.webkitAudioContext;
    if (!Ctx) return;
    this.ctx = new Ctx();
    // everything -> limiter (many shots at once must not crackle) -> speakers
    this.mix = new DynamicsCompressorNode(this.ctx, { threshold: -3, knee: 0, ratio: 20,
      attack: 0.002, release: 0.1 });
    this.out = new GainNode(this.ctx, { gain: this.muted ? 0 : 1 });
    this.mix.connect(this.out).connect(this.ctx.destination);
    this.ctx.resume();
    document.addEventListener("visibilitychange", () => {      // the game stops in a hidden tab
      if (document.hidden) this.ctx.suspend(); else this.ctx.resume();
    });
    for (const t of this.tracks.values()) if (t.wanted) this.start(t);
  }

  buffer(name, bytes, count) {
    let b = this.buffers.get(name);
    if (!b) {
      b = new AudioBuffer({ length: count, sampleRate: RATE });
      b.copyToChannel(unpack(bytes, count), 0);
      this.buffers.set(name, b);
    }
    return b;
  }

  // ---------------------------------------------------------------- effects
  sfx(name, volume) {
    const at = this.index.sounds[name];
    if (!this.ctx || !this.effects || !at) return;
    if (this.voices.length >= VOICES) this.voices.shift().stop();
    const src = new AudioBufferSourceNode(this.ctx, {
      buffer: this.buffer(name, this.effects.subarray(at[0]), at[1]) });
    const gain = new GainNode(this.ctx, { gain: volume });
    src.connect(gain).connect(this.mix);
    src.onended = () => {
      gain.disconnect();
      const i = this.voices.indexOf(src);
      if (i >= 0) this.voices.splice(i, 1);
    };
    this.voices.push(src);
    src.start();
    this.played[name] = (this.played[name] ?? 0) + 1;
  }

  // ---------------------------------------------------------------- music
  async start(t) {
    const bytes = await this.fetchTrack(t).catch(() => null);
    if (!bytes || !this.ctx || !t.wanted || t.src) return;     // it may have changed meanwhile
    t.gain ??= new GainNode(this.ctx);
    t.gain.gain.value = t.level;
    t.gain.connect(this.mix);
    t.src = new AudioBufferSourceNode(this.ctx, { loop: t.loop,
      buffer: this.buffer("music_" + t.name, bytes, this.index.music[t.name]) });
    t.src.connect(t.gain);
    t.src.start();
    this.played["music_" + t.name] = (this.played["music_" + t.name] ?? 0) + 1;
  }

  musicPlay(name, loop) {
    const t = this.tracks.get(name);
    if (!t) return;
    this.musicStop(name);
    t.wanted = true;
    t.loop = loop;
    if (this.ctx) this.start(t);
  }

  musicStop(name) {
    const t = this.tracks.get(name);
    if (!t) return;
    t.wanted = false;
    if (t.src) { t.src.stop(); t.src.disconnect(); t.src = null; }
  }

  musicVolume(name, level) {
    const t = this.tracks.get(name);
    if (!t) return;
    t.level = level;
    t.gain?.gain.setTargetAtTime(level, this.ctx.currentTime, 0.015);
  }
}
