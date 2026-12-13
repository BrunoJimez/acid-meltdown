"""ACID MELTDOWN — score generator.

Pure-numpy synthesis of a continuous 15-minute breakcore / jungle / techno mix.
Every sound is generated from scratch (no samples), then processed with Spotify
pedalboard (open-source, https://github.com/spotify/pedalboard) for filters,
reverb, compression and limiting.

Run:  python music/gen.py
Out:  music/sections/*.wav  and  assets/music.wav
"""
import os
import sys
import math
import wave
import numpy as np

SR = 48000
TWO_PI = 2 * math.pi
RNG = np.random.default_rng(2026)


# ----------------------------------------------------------------------------
# utilities
# ----------------------------------------------------------------------------
def sec(x):
    return int(round(x * SR))


def tt(dur):
    return np.arange(sec(dur), dtype=np.float64) / SR


def db(x):
    return 10 ** (x / 20.0)


def norm(x, peak=1.0):
    m = np.max(np.abs(x)) or 1.0
    return x * (peak / m)


def pan2(x, p):
    """p in [-1, 1] -> stereo pair, constant power."""
    a = (p + 1) * 0.25 * math.pi
    return np.stack([x * math.cos(a), x * math.sin(a)])


def hp(x, f, order=2):
    from scipy.signal import butter, sosfilt
    sos = butter(order, f / (SR / 2), btype="high", output="sos")
    return sosfilt(sos, x)


def lp(x, f, order=2):
    from scipy.signal import butter, sosfilt
    sos = butter(order, min(f, SR / 2 * 0.98) / (SR / 2), btype="low", output="sos")
    return sosfilt(sos, x)


def bp(x, f1, f2, order=2):
    from scipy.signal import butter, sosfilt
    sos = butter(order, [f1 / (SR / 2), min(f2, SR / 2 * 0.98) / (SR / 2)], btype="band", output="sos")
    return sosfilt(sos, x)


def env_perc(n, attack=0.002, decay=0.2, curve=3.0):
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    d = np.exp(-t / max(decay, 1e-4))
    return a * d


def env_ad(n, attack, decay, hold=0.0, sustain=1.0):
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    e = np.where(t < attack, a, 1.0)
    e = np.where(t > attack + hold, np.exp(-(t - attack - hold) / max(decay, 1e-4)) * sustain, e)
    return e


def saw(freq, dur, phase=0.0):
    t = tt(dur)
    return 2.0 * ((t * freq + phase) % 1.0) - 1.0


def polyblep_saw(freq, dur, phase=0.0):
    n = sec(dur)
    dt = freq / SR
    x = (np.arange(n) * dt + phase) % 1.0
    y = 2.0 * x - 1.0
    # polyblep correction
    m = x < dt
    y[m] -= (x[m] / dt) * 2 - (x[m] / dt) ** 2 - 1
    m = x > 1 - dt
    y[m] -= ((x[m] - 1) / dt) * 2 + ((x[m] - 1) / dt) ** 2 + 1
    return y


def sine(freq, dur, phase=0.0):
    return np.sin(TWO_PI * freq * tt(dur) + phase)


def noise(dur, seed=None):
    r = np.random.default_rng(int(seed) if seed is not None else int(RNG.integers(1 << 30)))
    return r.standard_normal(sec(dur))


def brown(dur, seed=1):
    r = np.random.default_rng(seed)
    n = sec(dur)
    x = np.cumsum(r.standard_normal(n))
    x -= np.linspace(x[0], x[-1], n)
    return norm(x)


def sat(x, drive=2.0):
    return np.tanh(x * drive) / np.tanh(drive)


def crush(x, bits=8, downsample=1):
    y = np.round(x * (2 ** (bits - 1))) / (2 ** (bits - 1))
    if downsample > 1:
        idx = (np.arange(len(y)) // downsample) * downsample
        y = y[np.minimum(idx, len(y) - 1)]
    return y


# ----------------------------------------------------------------------------
# instruments
# ----------------------------------------------------------------------------
def kick(dur=0.5, f0=180, f1=48, decay=0.28, click=0.5, drive=2.2, punch=0.035):
    n = sec(dur)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / punch)
    ph = np.cumsum(TWO_PI * f / SR)
    body = np.sin(ph) * np.exp(-t / decay)
    clk = hp(noise(dur), 2500) * np.exp(-t / 0.004) * click
    return sat(body + clk * 0.5, drive)


def kick_hard(dur=0.55, f0=260, f1=52, decay=0.22):
    k = kick(dur, f0, f1, decay, click=0.9, drive=5.0, punch=0.02)
    rumble = lp(k, 90) * 0.8
    return sat(k + rumble, 1.6)


def snare(dur=0.3, tone=185, decay=0.12, snap=1.0):
    n = sec(dur)
    t = np.arange(n) / SR
    body = (np.sin(TWO_PI * tone * t) * 0.6 + np.sin(TWO_PI * tone * 1.8 * t) * 0.3) * np.exp(-t / 0.05)
    nz = bp(noise(dur, 12), 1200, 9000) * np.exp(-t / decay) * snap
    return sat(body * 0.8 + nz, 1.8)


def clap(dur=0.35):
    n = sec(dur)
    out = np.zeros(n)
    for k, off in enumerate([0.0, 0.011, 0.023, 0.036]):
        s = sec(0.03)
        i = sec(off)
        seg = bp(noise(0.03, 20 + k), 900, 6000) * np.exp(-np.arange(s) / SR / 0.012)
        out[i:i + s] += seg * (1.0 if k == 0 else 0.8)
    tail = bp(noise(dur, 9), 800, 5000) * env_perc(n, 0.01, 0.12)
    return out + tail * 0.5


def hat(dur=0.06, decay=0.03, open_=False):
    n = sec(dur if not open_ else max(dur, 0.28))
    x = hp(noise(dur, int(RNG.integers(1e6))), 7000)
    e = np.exp(-np.arange(sec(dur)) / SR / (0.09 if open_ else decay))
    y = x[:len(e)] * e
    return y


def ride(dur=0.9, decay=0.35):
    t = tt(dur)
    metal = np.zeros(len(t))
    for f, a in [(3150, 0.5), (4270, 0.4), (5630, 0.3), (7410, 0.25), (9230, 0.2)]:
        metal += a * np.sin(TWO_PI * f * t + RNG.uniform(0, 6))
    nz = hp(noise(dur, 31), 6000)
    return (metal * 0.4 + nz * 0.8) * np.exp(-t / decay)


def sub808(freq=42, dur=0.9, glide=1.0, drive=1.4):
    n = sec(dur)
    t = np.arange(n) / SR
    f = freq * (1 + (glide - 1) * np.exp(-t / 0.03))
    ph = np.cumsum(TWO_PI * f / SR)
    x = np.sin(ph) * np.exp(-t / (dur * 0.55))
    return sat(x, drive)


def reese(freq, dur, detune=0.012, cutoff=420, res=0.5, drive=2.0):
    x = np.zeros(sec(dur))
    for d in (-detune, 0.0, detune):
        x += polyblep_saw(freq * (1 + d), dur, phase=RNG.uniform())
    x /= 3
    y = lp(x, cutoff, 4) * 1.8
    return sat(y, drive)


def acid(freq, dur, cut=(1200, 400), res=0.6, drive=2.4):
    """Static-filtered saw with a two-stage brightness crossfade = envelope squelch."""
    x = polyblep_saw(freq, dur)
    n = len(x)
    bright = bp(x, 200, cut[0])
    dark = bp(x, 80, cut[1])
    e1 = np.exp(-np.arange(n) / SR / 0.02)
    e2 = 1 - e1
    y = bright * (0.55 + 0.45 * e1) + dark * e2
    return sat(y, drive)


def supersaw(freqs, dur, detune=0.02, voices=5, cutoff=3800, attack=0.01, release=0.3, spread=0.7):
    out = np.zeros(sec(dur))
    for f in freqs:
        for v in range(voices):
            d = (v / max(voices - 1, 1) - 0.5) * 2 * detune
            w = polyblep_saw(f * (1 + d), dur, phase=RNG.uniform())
            out += w * (0.6 + 0.4 * math.cos(v))
    out /= (len(freqs) * voices) * 0.7
    y = lp(out, cutoff, 2) * 2.2
    e = env_ad(len(y), attack, release, hold=dur * 0.15, sustain=0.85)
    return y * e


def pad(freqs, dur, cutoff=1600, attack=0.8, release=1.6):
    y = supersaw(freqs, dur, detune=0.012, voices=4, cutoff=cutoff, attack=attack, release=release)
    return y


def hoover(freq, dur, bend=1.5):
    n = sec(dur)
    t = np.arange(n) / SR
    f = freq * (1 + bend * np.exp(-t / 0.12))
    ph = np.cumsum(TWO_PI * f / SR)
    x = 2 * (ph / TWO_PI % 1) - 1
    x2 = 2 * ((ph * 1.005) / TWO_PI % 1) - 1
    y = bp(x + x2, 300, 4200) * np.exp(-t / (dur * 0.6))
    return sat(y, 2.6)


def stab(freqs, dur=0.22, cutoff=2600):
    y = supersaw(freqs, dur, detune=0.015, voices=3, cutoff=cutoff, attack=0.002, release=0.1)
    return sat(y * 1.4, 1.8)


def piano(freq, dur=1.2, vel=1.0):
    t = tt(dur)
    out = np.zeros(len(t))
    for k in range(1, 7):
        amp = vel * (1.0 / (k ** 1.3)) * np.exp(-t / (dur * 0.5 / k))
        out += amp * np.sin(TWO_PI * freq * k * t + RNG.uniform(0, 0.3))
    out *= np.exp(-t / (dur * 0.4)) * 0.5
    return lp(out, 4200)


def metal_hit(dur=0.5, base=240, decay=0.12):
    t = tt(dur)
    mod = 1.0
    for f, a in [(1.0, 1.0), (2.41, 0.6), (3.77, 0.45), (5.19, 0.3), (7.03, 0.2)]:
        mod = mod + a * np.sin(TWO_PI * base * f * t + RNG.uniform(0, 6))
    out = np.sin(TWO_PI * base * t * 1.0 + mod * 1.4) * np.exp(-t / decay)
    return out


def riser(dur=4.0, f0=200, f1=6000):
    """Rising noise, built from four static bands crossfaded by envelopes."""
    t = tt(dur)
    nz = noise(dur, 44)
    bands = [(f0, f0 * 2.5), (f0 * 2.5, f0 * 6), (f0 * 6, f0 * 14), (f0 * 14, min(f1 * 2.2, 19000))]
    out = np.zeros(len(t))
    for i, (a, b) in enumerate(bands):
        centre = math.sqrt(a * b)
        w = np.exp(-((t / dur - (i + 0.5) / len(bands)) ** 2) / 2 / (0.22 / len(bands)) ** 2)
        out += bp(nz, a, b) * w
    env = (t / dur) ** 1.6
    return out * env * 0.9


def impact(dur=2.2):
    t = tt(dur)
    boom = np.sin(TWO_PI * (55 * np.exp(-t / 0.5) + 32) * t) * np.exp(-t / 0.7)
    nz = lp(noise(dur, 77), 3000) * np.exp(-t / 0.5)
    return sat(boom + nz * 0.5, 2.0)


def stutter(x, slices=16, div=4):
    """Chop into slices and repeat with decreasing length."""
    n = len(x)
    out = np.zeros(n)
    seg = n // slices
    pos = 0
    k = 0
    while pos < n:
        ln = max(seg // (1 + k % div), 64)
        src = x[(k % slices) * seg:(k % slices) * seg + ln]
        ln = min(ln, n - pos, len(src))
        out[pos:pos + ln] += src[:ln]
        pos += ln
        k += 1
    return out


# ----------------------------------------------------------------------------
# sequencer
# ----------------------------------------------------------------------------
class Song:
    def __init__(self, bpm, seconds, name):
        self.bpm = bpm
        self.seconds = seconds
        self.name = name
        self.spb = 60.0 / bpm
        self.bar = 4 * self.spb
        self.buf = np.zeros((2, sec(seconds)))
        self.n = sec(seconds)

    def add(self, sig, at, gain=1.0, p=0.0):
        i = int(at * SR)
        if i >= self.n:
            return
        sig = sig[: max(0, self.n - i)]
        if len(sig) == 0:
            return
        pair = pan2(sig, p)
        self.buf[:, i:i + len(sig)] += pair * gain

    def bars(self):
        return self.seconds / self.bar

    def export(self, path):
        y = self.buf.copy()
        # safety DC / rumble
        y[0] = hp(y[0], 22)
        y[1] = hp(y[1], 22)
        peak = np.max(np.abs(y))
        if peak > 0.98:
            y *= 0.98 / peak
        write_wav(path, y)


def write_wav(path, y):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    y = np.clip(y, -1, 1)
    pcm = (y.T * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


# ----------------------------------------------------------------------------
# drum kits / breaks
# ----------------------------------------------------------------------------
KICK = None
SNARE = None
CLAP = None
HAT = None
OHAT = None
RIDE = None


def init_kit():
    global KICK, SNARE, CLAP, HAT, OHAT, RIDE
    KICK = kick(0.5, 190, 50, 0.30, click=0.7, drive=2.6)
    SNARE = snare(0.34, 190, 0.10, 1.0)
    CLAP = clap(0.4)
    HAT = hat(0.09, 0.025)
    OHAT = hat(0.32, 0.09, True)
    RIDE = ride(0.9, 0.3)


def render_break(bpm, bars=2, seed=1, variant=0):
    """Renders a drum break (mono) on a 16th grid, 2 bars long."""
    spb = 60 / bpm
    step = spb / 4
    n = sec(bars * 4 * spb) + sec(1.0)
    out = np.zeros(n)

    def put(sig, s, g=1.0):
        i = sec(s * step)
        out[i:i + len(sig)] += sig[: max(0, n - i)] * g

    if variant == 0:
        kicks = [(0, 1.0), (10, 0.85), (16, 1.0), (22, 0.8), (26, 0.7)]
        snares = [(4, 1.0), (12, 0.95), (20, 1.0), (28, 0.95), (30, 0.4)]
    elif variant == 1:
        kicks = [(0, 1.0), (6, 0.9), (10, 0.8), (16, 1.0), (24, 0.85)]
        snares = [(4, 1.0), (12, 0.9), (20, 1.0), (27, 0.5), (30, 0.9)]
    else:
        kicks = [(0, 1.0), (3, 0.7), (10, 0.9), (16, 1.0), (19, 0.7), (26, 0.9)]
        snares = [(4, 1.0), (12, 1.0), (20, 1.0), (23, 0.45), (29, 0.6), (31, 0.9)]

    for s, g in kicks:
        put(KICK, s, g * 0.9)
    for s, g in snares:
        put(SNARE, s, g * 0.85)
    for s in range(0, bars * 16):
        if s % 4 == 0:
            put(HAT, s, 0.30 + 0.12 * (s % 8 == 0))
        elif s % 2 == 1:
            put(HAT, s, 0.16)
        if s % 8 == 6:
            put(OHAT, s, 0.35)
    return norm(out, 0.9)


def chop_break(brk, bpm, pattern, gain=1.0, double=False):
    """pattern: list of (slice_index 0..31, 16th position 0..15, gain, pitch_mult).
    Each slice is a 16th of a two-bar break; the pattern repeats over both bars."""
    spb = 60 / bpm
    step = spb / 4
    sl = len(brk) // 32
    out = np.zeros(sec(8 * spb) + sec(1.0))
    for rep in range(2):
        for idx, pos, g, pm in pattern:
            si = (idx + rep * 7) % 32
            src = brk[si * sl:(si + 1) * sl]
            if pm != 1.0:
                newlen = int(len(src) / pm)
                xp = np.linspace(0, len(src) - 1, newlen)
                src = np.interp(xp, np.arange(len(src)), src)
            i = sec((rep * 16 + pos) * step)
            if i < len(out):
                out[i:i + len(src)] += src[: len(out) - i] * g
            if double:
                j = i + sec(step / 2)
                if j < len(out):
                    out[j:j + len(src)] += src[: len(out) - j] * g * 0.55
    return out * gain


# ----------------------------------------------------------------------------
# sections
# ----------------------------------------------------------------------------
def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def build_drone(name, seconds, bpm=72, dark=True, heartbeat=False, final=False):
    s = Song(bpm, seconds, name)
    # sub drone
    root = midi(33)  # A1
    for f, g in [(root, 0.5), (root * 1.5, 0.18), (root * 2.01, 0.12)]:
        d = sec(seconds)
        t = np.arange(d) / SR
        ph = np.cumsum(TWO_PI * f * (1 + 0.0015 * np.sin(TWO_PI * 0.05 * t)) / SR)
        x = np.sin(ph) * (0.7 + 0.3 * np.sin(TWO_PI * 0.03 * t))
        s.add(x, 0, g, 0)
    # metallic shimmer
    t = tt(seconds)
    sh = np.zeros(sec(seconds))
    for f, a in [(870, 0.2), (1310, 0.14), (1970, 0.1), (2910, 0.07)]:
        sh += a * np.sin(TWO_PI * f * t + RNG.uniform(0, 6)) * (0.5 + 0.5 * np.sin(TWO_PI * 0.07 * t + f))
    sh *= 0.12 * (0.5 + 0.5 * np.sin(TWO_PI * 0.02 * t))
    s.add(sh, 0, 0.35)
    # tape hiss
    hiss = hp(noise(seconds, 5), 3000) * 0.012
    s.add(hiss, 0, 1.0)
    # heartbeat
    if heartbeat:
        beat = 60 / bpm
        for i in range(int(seconds / beat)):
            s.add(lp(kick(0.4, 90, 40, 0.18, 0.1, 1.2), 120), i * beat, 0.55)
    if final:
        # closing chord, slow fade
        ch = [midi(45), midi(52), midi(57), midi(60), midi(64)]
        for i, f in enumerate(ch):
            x = sine(f, seconds) * 0.12
            x *= np.linspace(0.2, 1.0, len(x)) ** 2
            s.add(x, 0, 0.5, (i / len(ch) - 0.5) * 0.6)
        s.add(lp(noise(seconds, 66), 800) * 0.02, 0, 1)
    return s


def build_industrial(seconds):
    bpm = 132
    s = Song(bpm, seconds, "cancelled")
    bar = s.bar
    nb = int(seconds / bar)
    root = midi(33)
    stab_ch = [midi(57), midi(60), midi(64)]

    for b in range(nb):
        t0 = b * bar
        # kick 4/4 (drop out in break)
        if not (16 <= b < 24) and not (58 <= b < 62):
            for k in range(4):
                s.add(KICK, t0 + k * s.spb, 0.95)
        # offbeat open hat
        if b >= 4:
            for k in range(4):
                s.add(OHAT, t0 + (k + 0.5) * s.spb, 0.30 + (0.1 if b % 8 >= 4 else 0))
        # 16th hats
        if b >= 24 and not (40 <= b < 48):
            for k in range(16):
                s.add(HAT, t0 + k * s.spb / 4, 0.12 + 0.10 * (k % 4 == 0))
        # clap 2 & 4
        if b >= 4 and not (16 <= b < 24):
            s.add(CLAP, t0 + s.spb, 0.45)
            s.add(CLAP, t0 + 3 * s.spb, 0.5)
        # metallic percussion
        if b >= 8:
            for k in [3, 6, 11, 14]:
                if (b + k) % 5 != 0:
                    s.add(metal_hit(0.35, 300 + 40 * (k % 3), 0.07), t0 + k * s.spb / 4, 0.22, (k % 2) * 0.6 - 0.3)
        # bass stabs
        if b >= 8 and not (16 <= b < 24):
            for k in [0, 3, 6, 10, 12]:
                s.add(reese(root, 0.24, cutoff=300 + 120 * (b % 4), drive=2.4), t0 + k * s.spb / 4, 0.55)
        # saw stabs
        if b >= 12 and b % 2 == 0 and not (40 <= b < 48):
            s.add(stab(stab_ch, 0.30, 1800), t0 + 2.5 * s.spb, 0.35, -0.25)
            s.add(stab([f * 2 for f in stab_ch], 0.22, 2400), t0 + 3.5 * s.spb, 0.22, 0.25)
        # alarm lead in break
        if 16 <= b < 24:
            f = midi(69) * (1 + 0.5 * math.sin(b * 0.7))
            s.add(hp(sine(f, bar * 0.5), 400) * 0.15, t0, 0.5, 0.2)

    # risers into 24 and 48
    for target in (24, 48):
        s.add(riser(bar * 2, 300, 7000), (target - 2) * bar, 0.5)
    # impacts
    for b in (24, 48, 62):
        s.add(impact(2.0), b * bar, 0.7)
    # end fill
    for k in range(8):
        s.add(SNARE, (nb - 1) * bar + k * s.spb / 2, 0.3 + k * 0.06)
    return s


def build_breakcore(seconds):
    bpm = 176
    s = Song(bpm, seconds, "meltdown")
    bar = s.bar
    nb = int(seconds / bar)
    brk0 = render_break(bpm, 2, variant=0)
    brk1 = render_break(bpm, 2, variant=1)
    brk2 = render_break(bpm, 2, variant=2)
    root = midi(31)

    # break chop patterns (slice, target step, gain, pitch)
    chop_a = [(0,0,1,1),(2,1,0.8,1),(4,2,1,1),(7,3,0.6,1.2),(8,4,0.9,1),
              (10,5,0.7,1),(12,6,1,1),(14,7,0.6,0.9),(3,8,0.8,1),(5,9,0.9,1),
              (6,10,0.7,1.1),(8,11,1,1),(11,12,0.6,1),(12,13,0.9,1),(13,14,0.8,1),(15,15,0.7,1)]
    chop_b = [(0,0,1,1),(4,1,1,1),(6,2,0.7,1.1),(8,3,0.9,1),(10,4,0.8,1),
              (12,5,1,1),(14,6,0.7,1),(2,7,0.6,1.2),(3,8,0.9,1),(7,9,0.7,1),
              (9,10,0.8,1),(11,11,1,1),(13,12,0.6,0.9),(15,13,0.8,1),(1,14,0.7,1),(5,15,0.9,1)]

    for b in range(nb):
        t0 = b * bar
        section = "intro" if b < 8 else "main" if b < 32 else "break" if b < 40 else "drop" if b < 72 else "var" if b < 88 else "collapse"
        if section == "intro":
            s.add(chop_break(brk0, bpm, chop_a, 0.35), t0, 0.6)
            s.add(reese(root, bar, cutoff=180, drive=3), t0, 0.5)
            if b % 2 == 1:
                s.add(metal_hit(1.2, 180, 0.4), t0, 0.3, 0.4)
        elif section == "main":
            pat = chop_a if b % 4 < 2 else chop_b
            src = brk0 if b % 8 < 4 else brk1
            s.add(chop_break(src, bpm, pat, 0.75), t0, 0.85)
            for k in range(4):
                s.add(KICK, t0 + k * s.spb, 0.55)
            s.add(sub808(root, 0.6, 1.0, 2.2), t0, 0.55)
            s.add(sub808(root, 0.5, 1.0, 1.8), t0 + 2.5 * s.spb, 0.4)
            if b % 4 == 3:
                s.add(stutter(chop_break(brk2, bpm, chop_b, 1.0), 12, 6), t0 + 2 * s.spb, 0.5)
            if b % 8 >= 4:
                s.add(stab([midi(45), midi(48), midi(52)], 0.2, 2600), t0 + 3 * s.spb, 0.25, 0.3)
        elif section == "break":
            s.add(pad([midi(57), midi(60), midi(64), midi(67)], bar, 900, 0.9, 2.0), t0, 0.5)
            s.add(hp(noise(bar, 3), 2000) * 0.06, t0, 1)
            if b % 2 == 0:
                s.add(metal_hit(2.0, 140, 0.9), t0, 0.3, -0.4)
                s.add(metal_hit(2.0, 211, 0.9), t0 + 2 * s.spb, 0.2, 0.4)
            if b == 39:
                s.add(riser(bar, 200, 9000), t0, 0.8)
        elif section == "drop":
            s.add(chop_break(brk2, bpm, chop_b, 0.95), t0, 0.95)
            s.add(chop_break(brk0, bpm, chop_a, 0.30), t0, 0.5)
            for k in range(8):
                s.add(KICK, t0 + k * s.spb / 2, 0.4 if k % 2 else 0.6)
            s.add(sub808(root, 0.7, 1.8, 3.0), t0, 0.7)
            s.add(sub808(root, 0.5, 1.2, 2.4), t0 + 2 * s.spb, 0.45)
            if b % 4 == 0:
                s.add(impact(1.4), t0, 0.4)
            if b % 8 == 7:
                s.add(stutter(chop_break(brk1, bpm, chop_a, 1.0), 16, 4), t0 + 2 * s.spb, 0.6)
            if b % 16 >= 8:
                s.add(hoover(midi(45), 0.5, 2.2), t0 + 3 * s.spb, 0.16, 0.4)
        elif section == "var":
            s.add(chop_break(brk1, bpm, chop_a, 0.8), t0, 0.8)
            for k in range(16):
                if (k + b) % 3 != 0:
                    s.add(acid(root * 4 * 2 ** ((k % 4) / 12), 0.09, (2200, 700)), t0 + k * s.spb / 4, 0.18)
            for k in range(4):
                s.add(KICK, t0 + k * s.spb, 0.5)
        else:  # collapse
            s.add(impact(2.5), t0, 0.5)
            s.add(lp(noise(bar, 9), 600) * 0.15, t0, 1)
            if b % 2 == 0:
                s.add(metal_hit(2.2, 90, 1.2), t0 + s.spb, 0.35)

    # transitions
    s.add(riser(bar * 2, 200, 8000), 6 * bar, 0.5)
    s.add(impact(2.0), 8 * bar, 0.6)
    s.add(impact(2.0), 40 * bar, 0.8)
    s.add(impact(2.0), 72 * bar, 0.7)
    return s


def build_jungle(seconds):
    bpm = 168
    s = Song(bpm, seconds, "hauntology")
    bar = s.bar
    nb = int(seconds / bar)
    brk = render_break(bpm, 2, variant=2)
    brk2 = render_break(bpm, 2, variant=1)
    root = midi(33)
    chords = [[57, 60, 64, 67, 71], [53, 57, 60, 64, 67], [55, 59, 62, 65, 69], [52, 55, 59, 62, 65]]

    for b in range(nb):
        t0 = b * bar
        if b >= 76:
            break
        # pads
        ch = chords[(b // 4) % 4]
        s.add(pad([midi(m) for m in ch], bar * 1.02, 1200, 1.2, 2.2), t0, 0.34 if b >= 8 else 0.45)
        # vinyl crackle
        s.add(hp(noise(bar, 100 + b), 4000) * 0.012, t0, 1)
        if b < 8:
            if b % 2 == 0:
                s.add(metal_hit(2.5, 160, 0.8), t0, 0.18, 0.3)
            continue
        # breaks
        if not (40 <= b < 48):
            pat_a = [(0,0,1,1),(2,1,0.7,1),(4,2,0.9,1),(7,3,0.5,1.15),(8,4,0.9,1),
                     (10,5,0.6,1),(12,6,0.9,1),(14,7,0.5,0.9),(3,8,0.7,1),(6,9,0.8,1),
                     (9,10,0.6,1.1),(12,11,0.9,1),(13,12,0.5,1),(14,13,0.8,1),(15,14,0.6,1),(5,15,0.7,1)]
            pat_b = [(0,0,1,1),(3,1,0.6,1.1),(4,2,0.9,1),(8,3,0.9,1),(10,4,0.6,1),
                     (12,5,0.9,1),(2,6,0.7,1.2),(6,7,0.6,1),(7,8,0.8,1),(11,9,0.6,1),
                     (13,10,0.9,1),(14,11,0.5,0.9),(15,12,0.7,1),(1,13,0.6,1),(5,14,0.8,1),(9,15,0.6,1)]
            pat = pat_a if b % 4 < 2 else pat_b
            src = brk if b % 8 < 4 else brk2
            s.add(chop_break(src, bpm, pat, 0.62), t0, 0.9)
            s.add(KICK, t0, 0.45)
            s.add(KICK, t0 + 2.5 * s.spb, 0.35)
            # reese sub
            s.add(reese(root, s.spb * 1.5, cutoff=220, drive=2.0), t0, 0.55)
            s.add(reese(root * 1.5, s.spb * 1.2, cutoff=260, drive=2.0), t0 + 2 * s.spb, 0.4)
        else:
            s.add(pad([midi(m) for m in chords[0]], bar, 700, 1.5, 3.0), t0, 0.7)
            s.add(reverse_pad(bar, [midi(57), midi(60), midi(64)]), t0, 0.4)
        # sparse melody
        if b % 8 in (2, 5) and b >= 16:
            m = [69, 72, 71, 67][(b // 8) % 4]
            s.add(piano(midi(m), 1.6, 0.5), t0 + 2 * s.spb, 0.22, 0.2)

    # final wash
    s.add(pad([midi(45), midi(57), midi(60), midi(64), midi(67)], seconds - nb * bar + bar, 600, 3, 4), (nb - 1) * bar, 0.6)
    return s


def reverse_pad(dur, freqs):
    x = pad(freqs, dur, 700, 0.05, 0.05)
    return x[::-1]


def build_punk(seconds):
    bpm = 150
    s = Song(bpm, seconds, "ontology")
    bar = s.bar
    nb = int(seconds / bar)
    root = midi(28)
    shout = [midi(40), midi(43), midi(46)]

    for b in range(nb):
        t0 = b * bar
        main = 4 <= b < 36
        brk = 36 <= b < 44
        drop = 44 <= b < 64
        if main or drop:
            for k in range(4):
                s.add(KICK, t0 + k * s.spb, 1.0)
            for k in range(8):
                s.add(HAT, t0 + k * s.spb / 2, 0.10 + (0.08 if k % 2 else 0))
            s.add(CLAP, t0 + s.spb, 0.5)
            s.add(CLAP, t0 + 3 * s.spb, 0.5)
            # shouted stab
            for k in [0, 2]:
                s.add(stab(shout, 0.18, 1400), t0 + k * s.spb * 1.5, 0.3, -0.3 if k else 0.3)
            # raw bass
            for k in [0, 3, 6, 8, 10, 12, 14]:
                s.add(reese(root, 0.12, cutoff=350, drive=4.0), t0 + k * s.spb / 4, 0.5)
            # distorted feedback
            if b % 4 == 0:
                s.add(bp(noise(bar, 22 + b), 800, 4000) * 0.05, t0, 0.6)
        if brk:
            s.add(brown(bar, 7) * 0.12, t0, 0.8)
            s.add(metal_hit(1.8, 110, 0.7), t0 + s.spb, 0.3)
            s.add(riser(bar, 300, 9000), t0, 0.5)
        if b >= 64:
            s.add(impact(1.5), t0, 0.5)

    # double kick ending
    for k in range(16):
        s.add(KICK, (nb - 2) * bar + k * s.spb / 4, 0.3 + k * 0.03)
    return s


def build_hardtechno(seconds):
    bpm = 156
    s = Song(bpm, seconds, "accelerate")
    bar = s.bar
    nb = int(seconds / bar)
    root = midi(29)
    ch = [midi(57), midi(60), midi(64)]
    lead = [69, 72, 76, 74, 72, 69, 67, 69]

    for b in range(nb):
        t0 = b * bar
        drop = 8 <= b < 56
        brk = 56 <= b < 62
        if drop:
            for k in range(4):
                s.add(kick_hard(0.55, 250, 50, 0.20) if b >= 40 else KICK, t0 + k * s.spb, 1.0)
            for k in range(4):
                s.add(OHAT, t0 + (k + 0.5) * s.spb, 0.33)
            for k in range(16):
                s.add(HAT, t0 + k * s.spb / 4, 0.08 + 0.09 * (k % 4 == 0))
            # offbeat bass
            for k in range(4):
                s.add(reese(root, 0.2, cutoff=260, drive=3.0), t0 + (k + 0.5) * s.spb, 0.65)
            # trance lead every 8 bars
            if 16 <= b < 48:
                for k, m in enumerate(lead):
                    s.add(supersaw([midi(m)], s.spb * 0.9, 0.02, 4, 4200, 0.005, 0.15), t0 + k * s.spb / 2, 0.10, 0.2)
            # hoover
            if b % 8 == 7:
                s.add(hoover(midi(45), 0.6, 2.4), t0 + 3 * s.spb, 0.25, 0.3)
            # rave stab
            if b % 4 == 2:
                s.add(stab(ch, 0.35, 2200), t0 + 2 * s.spb, 0.3, -0.3)
        if brk:
            s.add(pad([midi(45), midi(57), midi(60)], bar, 1500, 0.8, 2), t0, 0.6)
            s.add(riser(bar, 300, 10000), t0, 0.6)
            if b == 61:
                for k in range(16):
                    s.add(SNARE, t0 + k * s.spb / 4, 0.25 + k * 0.04)

    s.add(impact(2.2), 8 * bar, 0.8)
    s.add(impact(2.2), 62 * bar, 0.7)
    return s


def build_acidtrance(seconds):
    bpm = 140
    s = Song(bpm, seconds, "acid")
    bar = s.bar
    nb = int(seconds / bar)
    root = midi(33)
    chords = [[57, 60, 64], [53, 57, 60], [55, 59, 62], [52, 55, 59]]
    acid_pat = [0, 0, 12, 0, 3, 0, 7, 10, 0, 0, 12, 7, 3, 0, 10, 7]

    for b in range(nb):
        t0 = b * bar
        drop = 8 <= b < 56
        if drop:
            for k in range(4):
                s.add(KICK, t0 + k * s.spb, 0.95)
            for k in range(4):
                s.add(OHAT, t0 + (k + 0.5) * s.spb, 0.35)
            for k in range(16):
                s.add(HAT, t0 + k * s.spb / 4, 0.1)
            s.add(CLAP, t0 + s.spb, 0.45)
            s.add(CLAP, t0 + 3 * s.spb, 0.45)
            # acid line
            for k, d in enumerate(acid_pat):
                acc = k % 4 == 0
                s.add(acid(root * 4 * 2 ** (d / 12), s.spb / 4 * 0.9,
                           (2600 if acc else 1500, 500), 0.5, 2.6),
                      t0 + k * s.spb / 4, 0.22 + (0.10 if acc else 0))
            # supersaw chords
            ch = chords[(b // 4) % 4]
            if b >= 20:
                s.add(supersaw([midi(m) for m in ch], bar * 0.98, 0.018, 5, 3200, 0.01, 0.2), t0, 0.30)
            # piano rave stab
            if b % 8 in (3, 7) and b >= 28:
                for m in ch:
                    s.add(piano(midi(m + 12), 0.9, 0.8), t0 + 3 * s.spb, 0.18, 0.3)
            # sub
            s.add(sub808(root, 0.3, 1.0, 1.5), t0, 0.35)
        if b < 8:
            s.add(pad([midi(m) for m in chords[(b // 4) % 4]], bar, 1300, 1.4, 2.5), t0, 0.55)
            if b >= 6:
                s.add(acid(root * 4, s.spb / 2, (1200, 400)), t0 + 2 * s.spb, 0.16)
        if 56 <= b < 62:
            s.add(pad([midi(m) for m in chords[0]], bar, 1200, 1.0, 3.0), t0, 0.65)
            s.add(riser(bar, 300, 9000), t0, 0.5)
        if b >= 62:
            for k in range(4):
                s.add(KICK, t0 + k * s.spb, 0.9)

    s.add(impact(2.0), 8 * bar, 0.7)
    s.add(impact(2.0), 62 * bar, 0.6)
    return s


def build_dnb(seconds):
    bpm = 172
    s = Song(bpm, seconds, "outside")
    bar = s.bar
    nb = int(seconds / bar)
    brk = render_break(bpm, 2, variant=1)
    root = midi(31)
    chords = [[57, 60, 64, 67], [55, 59, 62, 65], [53, 57, 60, 64], [52, 55, 59, 62]]

    collapse = nb - 8
    for b in range(nb):
        t0 = b * bar
        if b >= collapse:
            s.add(lp(noise(bar, 70 + b), 400) * 0.12, t0, 1)
            if b == collapse:
                s.add(impact(3.0), t0, 0.8)
            continue
        s.add(pad([midi(m) for m in chords[(b // 4) % 4]], bar, 900, 1.6, 2.6), t0, 0.4)
        pat = [(0,0,1,1),(2,1,0.6,1.1),(4,2,0.9,1),(7,3,0.5,1.2),(8,4,0.9,1),
               (10,5,0.6,1),(12,6,0.9,1),(14,7,0.5,0.9),(3,8,0.7,1),(6,9,0.8,1),
               (9,10,0.6,1.1),(12,11,0.9,1),(13,12,0.5,1),(14,13,0.9,1),(15,14,0.6,1),(5,15,0.7,1)]
        s.add(chop_break(brk, bpm, pat, 0.7), t0, 0.85)
        s.add(KICK, t0, 0.5)
        s.add(reese(root, s.spb, cutoff=200, drive=2.4), t0, 0.6)
        s.add(sub808(root, 0.4, 1.0, 1.6), t0 + 2.5 * s.spb, 0.35)
        if b >= 24:
            s.add(metal_hit(2.0, 220, 1.0), t0 + 3 * s.spb, 0.14, -0.3)
    return s


def build_coda(seconds):
    s = Song(80, seconds, "coda")
    # final chord + tape
    ch = [midi(45), midi(52), midi(57), midi(60), midi(64), midi(69)]
    for i, m in enumerate(ch):
        s.add(piano(midi(m), seconds * 0.95, 0.7), 0.5, 0.30, (i / len(ch) - 0.5) * 0.7)
    s.add(lp(noise(seconds, 88), 1200) * 0.02, 0, 1)
    s.add(sine(midi(33), seconds) * 0.08, 0, 0.6)
    return s


# ----------------------------------------------------------------------------
# mastering
# ----------------------------------------------------------------------------
def master(y):
    from pedalboard import (Pedalboard, Compressor, Limiter, Reverb, Gain,
                            LadderFilter, LowShelfFilter, HighShelfFilter,
                            PeakFilter, HighpassFilter)
    board = Pedalboard([
        HighpassFilter(cutoff_frequency_hz=22),
        LowShelfFilter(cutoff_frequency_hz=95, gain_db=-3.2, q=0.7),
        PeakFilter(cutoff_frequency_hz=420, gain_db=1.6, q=0.9),
        PeakFilter(cutoff_frequency_hz=1500, gain_db=2.4, q=0.8),
        HighShelfFilter(cutoff_frequency_hz=7000, gain_db=1.8, q=0.7),
        Compressor(threshold_db=-19, ratio=2.0, attack_ms=14, release_ms=200),
        LadderFilter(mode=LadderFilter.Mode.LPF24, cutoff_hz=18500, resonance=0.08),
        Limiter(threshold_db=-1.0, release_ms=120),
    ])
    y = board(y, SR)
    peak = np.max(np.abs(y))
    if peak > 0:
        y = y / peak * 0.95
    return y


GAINS = {
    "boot": -6.0, "cancelled": -2.5, "meltdown": 0.0, "hauntology": -3.5,
    "ontology": -1.5, "accelerate": 0.5, "acid": 0.0, "outside": -2.5, "coda": 0.0,
}


def concat(sections):
    """sections: list of (path, seconds)"""
    total = sec(sum(d for _, d in sections))
    out = np.zeros((2, total))
    pos = 0
    for path, d in sections:
        y = read_wav(path)
        n = min(y.shape[1], sec(d))
        name = os.path.splitext(os.path.basename(path))[0]
        g = db(GAINS.get(name, 0.0))
        out[:, pos:pos + n] = y[:, :n] * g
        pos += sec(d)
    return out


def read_wav(path):
    with wave.open(path, "rb") as w:
        n = w.getnframes()
        data = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float64) / 32767
        data = data.reshape(-1, 2).T
    return data


def main():
    init_kit()
    os.makedirs("music/sections", exist_ok=True)
    sections = [
        ("boot", 0, 80, lambda s: build_drone("boot", s, 72, True, True)),
        ("cancelled", 80, 200, build_industrial),
        ("meltdown", 200, 330, build_breakcore),
        ("hauntology", 330, 450, build_jungle),
        ("ontology", 450, 560, build_punk),
        ("accelerate", 560, 670, build_hardtechno),
        ("acid", 670, 790, build_acidtrance),
        ("outside", 790, 860, build_dnb),
        ("coda", 860, 900, lambda s: build_coda(s)),
    ]
    paths = []
    for name, a, b, fn in sections:
        dur = b - a
        print(f"[{name}] {dur}s ...", flush=True)
        song = fn(dur)
        path = f"music/sections/{name}.wav"
        song.export(path)
        paths.append((path, dur))
        print(f"   -> {path}", flush=True)

    print("concatenating ...", flush=True)
    mix = concat(paths)
    print("mastering ...", flush=True)
    mix = master(mix)
    # trim / pad to exactly 900 s
    target = sec(900)
    if mix.shape[1] < target:
        mix = np.pad(mix, ((0, 0), (0, target - mix.shape[1])))
    else:
        mix = mix[:, :target]
    # final fade out over the last 6 s
    fade = sec(6)
    mix[:, -fade:] *= np.linspace(1, 0, fade) ** 1.5
    write_wav("music/mix.wav", mix)
    print("wrote music/mix.wav", mix.shape, flush=True)


if __name__ == "__main__":
    main()
