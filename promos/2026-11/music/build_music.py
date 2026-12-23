#!/usr/bin/env python3
"""MPC Sample Secrets — Nov 2026 promo: five-genre beat sequencer.

Builds the 30 s music bed from the user's Matiere_Drum_Lab one-shots and Matiere_ACE_Step
drones/textures (plus a few small synths for subs, keys and FX), and writes events.json:
every pad hit and control move with the hand + finger that plays it. The Blender animation
reads the same events, so pad lights and finger strikes land on the exact audio sample.

Key: F minor (Matiere drones sit on F). Ambient section uses F Persian on 16 LEVELS.
Run:  .venv/bin/python -I music/build_music.py
"""
import json
import os
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

SR, FPS, DUR = 48000, 30, 30.0
N = int(SR * DUR)
HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
# Google Drive for desktop mount (override with MPC_DRIVE=/path/to/My Drive)
DRIVE = Path(os.environ["MPC_DRIVE"]) if "MPC_DRIVE" in os.environ else next(
    iter(sorted(Path.home().glob("Library/CloudStorage/GoogleDrive-*/My Drive"))), Path.home() / "My Drive")
KIT = DRIVE / "Matiere_Drum_Lab/Run_2026-10-28_0902/MPC_Kit"
ACE = DRIVE / "Matiere_ACE_Step"
rng = np.random.default_rng(1404)

# ----------------------------------------------------------------------------- timeline
SECTIONS = [  # id, name, t0, t1, bpm, main colour, alt colour
    ("S0", "HOOK", 0.0, 1.8, 90, (1.00, 0.69, 0.00), (1.00, 0.35, 0.12)),
    ("S1", "HIP-HOP", 1.8, 1.8 + 8 * 60 / 90, 90, (1.00, 0.69, 0.00), (1.00, 0.35, 0.12)),
    ("S2", "LO-FI", None, None, 75, (0.71, 0.51, 1.00), (1.00, 0.55, 0.75)),
    ("S3", "AMBIENT", None, None, 75, (0.12, 0.56, 0.90), (0.30, 0.85, 1.00)),
    ("S4", "GLITCH BASS", None, None, 120, (0.22, 0.88, 0.54), (0.89, 0.00, 0.17)),
    ("S5", "DEEP HOUSE", None, None, 120, (1.00, 0.16, 0.31), (0.12, 0.56, 0.90)),
    ("S6", "TECHNO", None, None, 900 / 7, (0.89, 0.00, 0.17), (0.93, 0.91, 0.89)),
    ("S7", "END CARD", None, 30.0, 90, (0.89, 0.00, 0.17), (1.00, 0.69, 0.00)),
]
_len = {"S2": 4 * 60 / 75, "S3": 4 * 60 / 75, "S4": 8 * 60 / 120, "S5": 12 * 60 / 120, "S6": 8 * 60 / (900 / 7)}
SEC = {}
t = 0.0
for sid, name, t0, t1, bpm, c1, c2 in SECTIONS:
    t0 = t if t0 is None else t0
    t1 = (t0 + _len[sid]) if t1 is None else t1
    SEC[sid] = dict(id=sid, name=name, t0=round(t0, 6), t1=round(t1, 6), bpm=bpm, color=c1, alt=c2)
    t = t1
for s in SEC.values():  # sanity: every boundary on an integer frame
    assert abs(s["t0"] * FPS - round(s["t0"] * FPS)) < 1e-3, s


def step_t(sid, step, swing=0.5, sub=4):
    """Absolute time of a 16th-note step (sub=4) within a section, with MPC-style swing."""
    s = SEC[sid]
    q = 60 / s["bpm"] / sub
    base = s["t0"] + step * q
    if sub == 4 and int(step) % 2 == 1 and float(step).is_integer():
        base += (swing - 0.5) * 2 * q
    return base


# ----------------------------------------------------------------------------- notes
A4 = 440.0


def hz(note):
    names = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6,
             "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11, "Cb": 11}
    n, o = (note[:-1], int(note[-1]))
    return A4 * 2 ** ((names[n] + 12 * (o + 1) - 69) / 12)


# ----------------------------------------------------------------------------- sample io
def load(path, mono=False):
    x, sr = sf.read(str(path), always_2d=True, dtype="float64")
    if sr != SR:
        g = np.gcd(SR, sr)
        x = signal.resample_poly(x, SR // g, sr // g, axis=0)
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    x = x[:, :2]
    if mono:
        return x.mean(1)
    return x


def features(m):
    n = min(len(m), int(SR * 0.25))
    seg = m[:n] * np.hanning(n)
    S = np.abs(np.fft.rfft(seg))
    f = np.fft.rfftfreq(n, 1 / SR)
    cent = (S * f).sum() / (S.sum() + 1e-9)
    low = S[f < 120].sum() / (S.sum() + 1e-9)
    rms = np.sqrt((m ** 2).mean())
    return cent, low, rms, len(m) / SR


def pick(kit, cat, score, k=1):
    cands = []
    for p in sorted((KIT / cat).glob(f"{kit}_{cat.rstrip('s') if cat == 'Chops' else cat}_*.wav")):
        x = load(p)
        m = x.mean(1)
        cent, low, rms, dur = features(m)
        cands.append((score(cent, low, rms, dur), p, x))
    cands.sort(key=lambda c: -c[0])
    picks = []
    for sc, p, x in cands[:k]:
        x = x / (np.abs(x).max() + 1e-9)
        on = int(np.argmax(np.abs(x).max(1) > 0.06))
        x = x[max(0, on - int(0.0008 * SR)):]
        picks.append(dict(name=p.name, x=x, score=round(float(sc), 3)))
    return picks


S_KICK = lambda c, lo, r, d: 3 * lo + 2 * r - abs(d - 0.32) - (c > 1500) * 2
S_SNARE = lambda c, lo, r, d: 2 * r - abs(np.log(c / 3200)) - (d < 0.12) * 2 - (d > 0.6)
S_HAT = lambda c, lo, r, d: c / 9000 - 3 * max(0, d - 0.12) + r - (c < 5500) * 2
S_OHAT = lambda c, lo, r, d: -abs(np.log(c / 7000)) + r
S_PERC = lambda c, lo, r, d: r - abs(np.log(c / 2500)) * 0.5
S_CLAP = lambda c, lo, r, d: 2 * r - abs(np.log(c / 2200)) - (d < 0.1)

# ----------------------------------------------------------------------------- synths
def t_axis(n):
    return np.arange(n) / SR


def fade(x, a=0.002, r=0.01):
    x = x.copy()
    na, nr = max(1, int(a * SR)), max(1, int(r * SR))
    x[:na] *= np.linspace(0, 1, na)[:, None] if x.ndim == 2 else np.linspace(0, 1, na)
    x[-nr:] *= np.linspace(1, 0, nr)[:, None] if x.ndim == 2 else np.linspace(1, 0, nr)
    return x


def sub808(f, dur=0.9, drive=1.8, decay=0.5):
    n = int(dur * SR)
    t = t_axis(n)
    fe = f * (1 + 1.6 * np.exp(-t / 0.028))
    y = np.sin(2 * np.pi * np.cumsum(fe) / SR) * np.exp(-t / (dur * decay))
    return fade(np.tanh(drive * y) / np.tanh(drive), 0.001, 0.03)


def ep_note(f, dur):
    n = int(dur * SR)
    t = t_axis(n)
    idx = 1.6 * np.exp(-t / 0.22) + 0.22
    car = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * t))
    tine = 0.22 * np.sin(2 * np.pi * f * 7.0 * t) * np.exp(-t / 0.04)
    amp = np.exp(-t / 1.7) * (1 - np.exp(-t / 0.002))
    return fade((car + tine) * amp * (1 + 0.1 * np.sin(2 * np.pi * 4.2 * t)), 0.001, 0.08)


def ep_chord(notes, dur, strum=0.012, pan_spread=0.5):
    n = int((dur + strum * len(notes)) * SR)
    out = np.zeros((n, 2))
    for i, nt in enumerate(notes):
        y = ep_note(hz(nt), dur) / len(notes) ** 0.6
        o = int(i * strum * SR)
        th = (pan_spread * (i / max(1, len(notes) - 1) * 2 - 1) + 1) * np.pi / 4
        out[o:o + len(y), 0] += y * np.cos(th)
        out[o:o + len(y), 1] += y * np.sin(th)
    return out


def bl_saw(f, n, detune_cents=0.0, phase0=0.0):
    t = t_axis(n)
    f = f * 2 ** (detune_cents / 1200)
    y = np.zeros(n)
    k = 1
    while k * f < min(SR / 2 - 1000, 12000):
        y += np.sin(2 * np.pi * k * f * t + phase0 * k) / k
        k += 1
    return y * 0.55


def house_stab(notes, dur=0.42):
    n = int(dur * SR)
    t = t_axis(n)
    raw = np.zeros((n, 2))
    for i, nt in enumerate(notes):
        f = hz(nt)
        for j, dc in enumerate((-9, 0, 9)):
            y = bl_saw(f, n, dc, rng.uniform(0, 6.28))
            raw[:, j % 2] += y
            raw[:, (j + 1) % 2] += 0.6 * y
    raw /= np.abs(raw).max() + 1e-9
    bright = signal.sosfilt(signal.butter(2, 3800, "low", fs=SR, output="sos"), raw, axis=0)
    dark = signal.sosfilt(signal.butter(2, 650, "low", fs=SR, output="sos"), raw, axis=0)
    e = np.exp(-t / 0.07)[:, None]
    y = bright * e + dark * (1 - e)
    y *= (np.exp(-t / 0.22) * (1 - np.exp(-t / 0.002)))[:, None]
    return fade(y, 0.001, 0.05)


def bass_note(f, dur, drive=1.4, pluck=0.12):
    n = int(dur * SR)
    t = t_axis(n)
    y = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / pluck)
    y *= np.minimum(1, t / 0.004) * np.exp(-t / (dur * 0.9))
    return fade(np.tanh(drive * y) / np.tanh(drive), 0.001, 0.02)


def karplus(f, dur, bright=0.996, detune=3.0):
    """Santur-like double-course plucked string (block-vectorised Karplus–Strong)."""
    n = int(dur * SR)
    out = np.zeros(n)
    for dc in (-detune, detune):
        ff = f * 2 ** (dc / 1200)
        P = max(2, int(round(SR / ff)))
        y = np.zeros(n + P + 1)
        burst = rng.uniform(-1, 1, P)
        burst = signal.lfilter([0.6, 0.4], [1], burst)  # hammer softness
        y[1:P + 1] = burst
        k = 1
        while (k + 1) * P + 1 <= n + P + 1:
            a, b = k * P + 1, (k + 1) * P + 1
            y[a:b] = bright * 0.5 * (y[a - P:b - P] + y[a - P - 1:b - P - 1])
            k += 1
        out += y[1:n + 1]
    t = t_axis(n)
    out *= np.exp(-t / (dur * 0.6))
    return fade(out / (np.abs(out).max() + 1e-9), 0.0005, 0.05)


def noise(n, color="white"):
    w = rng.standard_normal(n)
    if color == "pink":
        b, a = [0.049922, -0.095993, 0.050612, -0.004408], [1, -2.494956, 2.017265, -0.522189]
        w = signal.lfilter(b, a, w)
    return w / (np.abs(w).max() + 1e-9)


def riser(dur, f0=180, f1=2400):
    n = int(dur * SR)
    t = t_axis(n)
    u = t / dur
    fs = f0 * (f1 / f0) ** u
    tone = np.sin(2 * np.pi * np.cumsum(fs) / SR) * 0.35
    nz = noise(n)
    hp_lo = signal.sosfilt(signal.butter(2, 400, "high", fs=SR, output="sos"), nz)
    hp_hi = signal.sosfilt(signal.butter(2, 5000, "high", fs=SR, output="sos"), nz)
    y = tone + hp_lo * (1 - u) * 0.6 + hp_hi * u * 0.9
    y *= u ** 2.2
    st = np.stack([y, np.roll(y, 37)], 1)
    return fade(st, 0.01, 0.005)


def impact(dur=1.4):
    n = int(dur * SR)
    t = t_axis(n)
    fe = 95 * np.exp(-t / 0.35) + 32
    boom = np.sin(2 * np.pi * np.cumsum(fe) / SR) * np.exp(-t / 0.55)
    burst = signal.sosfilt(signal.butter(2, 1800, "low", fs=SR, output="sos"), noise(n)) * np.exp(-t / 0.05)
    y = np.tanh(1.6 * (boom + 0.5 * burst))
    return fade(np.stack([y, y], 1), 0.0005, 0.05)


def shutter():
    n = int(0.16 * SR)
    t = t_axis(n)
    y = np.zeros(n)
    for o, g in ((0.0, 1.0), (0.075, 0.7)):
        i = int(o * SR)
        m = int(0.03 * SR)
        y[i:i + m] += noise(m) * np.exp(-np.arange(m) / (0.006 * SR)) * g
    y = signal.sosfilt(signal.butter(2, [1500, 9000], "band", fs=SR, output="sos"), y)
    y /= np.abs(y).max() + 1e-9
    return np.stack([y, y], 1)


def ui_tick(f=2600):
    n = int(0.012 * SR)
    t = t_axis(n)
    y = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.003)
    return np.stack([y, y], 1)


def blip(f0, f1, dur=0.06, sq=True):
    n = int(dur * SR)
    t = t_axis(n)
    fs = np.linspace(f0, f1, n)
    ph = 2 * np.pi * np.cumsum(fs) / SR
    y = np.sign(np.sin(ph)) if sq else np.sin(ph)
    y = y * np.exp(-t / (dur * 0.5)) * 0.5
    return fade(np.stack([y, y], 1), 0.0005, 0.005)


def vinyl(n, rate=24, level=1.0):
    y = noise(n, "pink") * 0.05
    k = rng.poisson(rate * n / SR)
    pos = rng.integers(0, n - 64, k)
    for p in pos:
        L = int(rng.integers(8, 40))
        y[p:p + L] += rng.uniform(-1, 1) * np.exp(-np.arange(L) / 6) * rng.uniform(0.2, 1.0)
    y = signal.sosfilt(signal.butter(2, [300, 7000], "band", fs=SR, output="sos"), y)
    y = y / (np.abs(y).max() + 1e-9) * level
    return np.stack([y, np.roll(y, 211)], 1)


def make_ir(rt60, pre=0.012, lp=6500, width=1.0):
    n = int(rt60 * 1.3 * SR)
    t = t_axis(n)
    ir = rng.standard_normal((n, 2)) * np.exp(-6.91 * t / rt60)[:, None]
    ir[:, 1] = width * ir[:, 1] + (1 - width) * ir[:, 0]
    ir = signal.sosfilt(signal.butter(1, lp, "low", fs=SR, output="sos"), ir, axis=0)
    ir[: int(pre * SR)] = 0
    return ir / np.sqrt((ir ** 2).sum())


def reverb(x, ir, wet):
    y = np.stack([signal.fftconvolve(x[:, c], ir[:, c])[: len(x)] for c in range(2)], 1)
    return x * (1 - wet * 0.35) + y * wet


def lowpass(x, fc, order=2):
    return signal.sosfilt(signal.butter(order, fc, "low", fs=SR, output="sos"), x, axis=0)


def highpass(x, fc, order=2):
    return signal.sosfilt(signal.butter(order, fc, "high", fs=SR, output="sos"), x, axis=0)


def crush(x, bits=10, ds=2):
    q = 2 ** (bits - 1)
    y = np.round(x * q) / q
    if ds > 1:
        y = np.repeat(y[::ds], ds, axis=0)[: len(x)]
    return y


def wow(x, depth_ms=2.2, rate=0.55):
    n = len(x)
    t = t_axis(n)
    d = depth_ms / 1000 * SR * (1 + np.sin(2 * np.pi * rate * t) + 0.3 * np.sin(2 * np.pi * 6.1 * t)) / 2
    idx = np.clip(np.arange(n) - d, 0, n - 1)
    return np.stack([np.interp(idx, np.arange(n), x[:, c]) for c in range(2)], 1)


def tape_stop(x, i0, i1, power=1.4):
    """Replace x[i0:i1] with a slowing-to-stop playback of itself."""
    L = i1 - i0
    u = np.arange(L) / L
    speed = (1 - u) ** power
    pos = np.cumsum(speed)
    pos = pos - pos[0]
    seg = x[i0:i1].copy()
    y = np.stack([np.interp(pos, np.arange(L), seg[:, c]) for c in range(2)], 1)
    y *= np.linspace(1, 0.0, L)[:, None] ** 0.3
    x[i0:i1] = lowpass(y, 2500)
    return x


# ----------------------------------------------------------------------------- mixer + events
BUSES = ("drums", "music", "fx")
bufs = {sid: {b: np.zeros((N + SR * 4, 2)) for b in BUSES} for sid in SEC}
EVENTS = []


def place(sid, bus, x, t, gain=1.0, pan=0.0):
    i = int(round(t * SR))
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    th = (pan + 1) * np.pi / 4
    g = np.array([np.cos(th), np.sin(th)]) * np.sqrt(2) * gain
    end = min(i + len(x), len(bufs[sid][bus]))
    if i < 0:
        x, i = x[-i:], 0
    bufs[sid][bus][i:end] += x[: end - i] * g


def ev(**kw):
    kw["frame"] = round(kw.get("t", kw.get("t0", 0)) * FPS, 3)
    EVENTS.append(kw)


def col(sid, which=0):
    return list(SEC[sid]["color" if which == 0 else "alt"])


COLS = {1: "L", 2: "L", 3: "R", 4: "R"}


def pad_hand(pad):
    return COLS[(pad - 1) % 4 + 1]


def hit(sid, pad, x, t, gain=1.0, pan=0.0, bus="drums", who=None, finger="index", sound="", color=None, vel=None, hold=0.09):
    """Sound + light a pad. who = 'L' / 'R' (played by a hand) or 'seq' (sequencer playback)."""
    if x is not None:
        place(sid, bus, x, t, gain, pan)
    ev(t=round(t, 5), kind="pad", pad=pad, vel=round(vel if vel is not None else min(1.0, gain), 3), who=who or "seq",
       finger=finger if who not in (None, "seq") else None, sound=sound, section=sid,
       color=color or col(sid), hold=hold)


# ----------------------------------------------------------------------------- kit selection
print("picking kit sounds …")
BB = dict(kick=pick("BoomBap_90", "Kick", S_KICK, 2), snare=pick("BoomBap_90", "Snare", S_SNARE, 2),
          hat=pick("BoomBap_90", "HiHat", S_HAT, 3), ohat=pick("BoomBap_90", "OpenHat", S_OHAT, 1))
LF = dict(kick=pick("LofiDusty_80", "Kick", S_KICK, 1), snare=pick("LofiDusty_80", "Snare", S_SNARE, 2),
          hat=pick("LofiDusty_80", "HiHat", S_HAT, 2), chop=pick("LofiDusty_80", "Chops", S_PERC, 4),
          perc=pick("LofiDusty_80", "Perc", S_PERC, 2))
DH = dict(kick=pick("DiscoFloor_120", "Kick", S_KICK, 1), clap=pick("DiscoFloor_120", "Snare", S_CLAP, 1),
          hat=pick("DiscoFloor_120", "HiHat", S_HAT, 2), ohat=pick("DiscoFloor_120", "OpenHat", S_OHAT, 1),
          shk=pick("DiscoFloor_120", "Perc", lambda c, lo, r, d: c / 8000 + r - d, 1),
          cym=pick("DiscoFloor_120", "Cymbal", S_OHAT, 1))
TK = dict(kick=pick("MatiereModPe_120", "Kick", S_KICK, 1), kick2=pick("LinnElectro_110", "Kick", S_KICK, 1),
          clap=pick("Miami808_128", "Snare", S_CLAP, 1), hat=pick("MatiereModPe_120", "HiHat", S_HAT, 2),
          ohat=pick("MatiereModPe_120", "OpenHat", S_OHAT, 1), perc=pick("MatiereModPe_120", "Perc", S_PERC, 3),
          tom=pick("MatiereModPe_120", "Tom", S_PERC, 1))
GL = dict(snare=pick("UKGarage2Ste_132", "Snare", S_SNARE, 1))
used = {f"{dn}.{k}": [p["name"] for p in v] for dn, d in zip(("hiphop", "lofi", "house", "techno", "glitch"), (BB, LF, DH, TK, GL)) for k, v in d.items()}

# Matiere textures
DRONE = load(ACE / "BatchE_P4drones_2026-10-31_0258/MatiereE03_P4drone_90s_seed4444_fp16.mp3")
DRONE_HOOK = load(ACE / "BatchD_P4drones_2026-10-28_1203/MatiereD01_P4drone_30s_seed11_fp16.mp3")
TEX = load(ACE / "P4Source_NewSeeds_2026-11-17_0622/MatiereF03_P4source_91s_seed173205_fp16.mp3")
BENT = load(ACE / "CircuitBent/CircuitBent_2026-10-31_0349/R3_caption_openxpotspans_inverted_core_mid_seed99991.mp3")


def onsets(x, n=24, min_gap=0.09):
    """Pick n punchy transient slices from a long texture."""
    m = np.abs(x.mean(1))
    hop = int(0.01 * SR)
    e = np.sqrt(np.convolve(m ** 2, np.ones(hop) / hop, "same"))[::hop]
    d = np.diff(e, prepend=0)
    idx = np.argsort(d)[::-1]
    chosen = []
    for i in idx:
        if all(abs(i - c) * 0.01 > min_gap for c in chosen):
            chosen.append(i)
        if len(chosen) >= n:
            break
    return sorted(int(i * hop) for i in chosen)


TEX_ON = onsets(TEX, 32)
BENT_ON = onsets(BENT, 32)


def slice_of(src, start, dur):
    s = src[start:start + int(dur * SR)].copy()
    return fade(s / (np.abs(s).max() + 1e-9), 0.001, 0.008)


# ----------------------------------------------------------------------------- S0 HOOK
s = SEC["S0"]
place("S0", "fx", vinyl(int(2.4 * SR), rate=14, level=0.5), 0.0, 0.10)
dh = DRONE_HOOK[int(3 * SR): int(5.0 * SR)] * np.linspace(0, 1, int(2.0 * SR))[:, None] ** 2
place("S0", "music", lowpass(dh, 900), 0.0, 0.55)
rev_hat = BB["ohat"][0]["x"][: int(0.9 * SR)][::-1] * np.linspace(0, 1, int(0.9 * SR))[:, None] ** 3
place("S0", "fx", highpass(rev_hat, 3000), 1.8 - 0.9, 0.35)
T_HIT = SEC["S1"]["t0"]
ev(t=0.0, kind="hover", who="R", finger="index", pad=1, until=T_HIT, section="S0")
ev(t=0.0, kind="ui", screen="sample", value="A01 · KICK", section="S0")

# ----------------------------------------------------------------------------- S1 HIP-HOP 90
SW = 0.57
K, SN, HT = BB["kick"][0]["x"], BB["snare"][0]["x"], BB["hat"]
place("S1", "fx", impact(), T_HIT, 0.85)
hit("S1", 1, K, T_HIT, 1.0, who="R", finger="index", sound="kick+impact", vel=1.0, hold=0.12)
place("S1", "drums", sub808(hz("F1"), 1.4, decay=0.5), T_HIT, 0.7)
for j, p in enumerate([2, 5, 6, 3, 7, 9, 4, 10, 8, 13, 11, 14, 12, 15, 16]):  # light ripple from PAD 1
    ev(t=round(T_HIT + 0.025 * (j + 1), 5), kind="light", pad=p, intensity=0.8 - j * 0.03, color=col("S1"), section="S1")
ev(t=T_HIT, kind="ui", screen="seq", value="SEQ 01 · 90 BPM", section="S1")
ev(t=T_HIT, kind="hover_end", who="R", section="S1")

KICK = [0, 7, 10]
SNARE = [4, 12]
HATS = [0, 2, 4, 6, 8, 10, 12, 14, 15]
chords = [["F3", "Ab3", "C4", "Eb4", "G4"], ["Db3", "F3", "Ab3", "C4", "F4"]]
for bar in range(2):
    b0 = bar * 16
    place("S1", "music", ep_chord(chords[bar], 2.9), step_t("S1", b0), 0.34)
    ev(t=round(step_t("S1", b0), 5), kind="pad", pad=13 + bar, vel=0.7, who="seq", finger=None, sound="keys", section="S1",
       color=col("S1", 1), hold=0.2)
    for st in KICK:
        if bar == 0 and st == 0:
            continue  # the hook hit is beat 1
        live = not (bar == 1 and 6 <= st <= 11)
        hit("S1", 1, K, step_t("S1", b0 + st, SW), 0.95, who="L" if live else "seq", finger="middle", sound="kick")
        place("S1", "drums", sub808(hz("F1"), 0.5, decay=0.35), step_t("S1", b0 + st, SW), 0.32)
    for st in SNARE:
        live = not (bar == 1 and 6 <= st <= 11)
        hit("S1", 2, SN, step_t("S1", b0 + st, SW), 1.0, pan=0.05, who="L" if live else "seq", finger="index",
            sound="snare", color=col("S1", 1))
    for st in HATS:
        live = not (bar == 1 and 6 <= st <= 11)
        g = 0.62 if st % 4 == 0 else 0.45
        h = HT[(st // 2) % len(HT)]["x"]
        hit("S1", 3, h, step_t("S1", b0 + st, SW), g, pan=0.25, who="R" if live else "seq", finger="index", sound="hat",
            color=[1.0, 0.85, 0.5], vel=0.6)
ghost = step_t("S1", 16 + 15, SW)
hit("S1", 2, SN * 0.4, ghost, 0.35, who="L", finger="index", sound="ghost snare", color=col("S1", 1), vel=0.35)
# STOP + ERASE screenshot (bar 2 beat 2.5 → beat 3)
t_dn = step_t("S1", 16 + 7)
t_up = step_t("S1", 16 + 11)
ev(t=round(t_dn, 5), kind="button", name="Btn_STOP", who="R", finger="index", hold=round(t_up - t_dn, 4), section="S1")
ev(t=round(t_dn + 0.12, 5), kind="button", name="Btn_ERASE", who="L", finger="index", hold=round(t_up - t_dn - 0.12, 4), section="S1")
t_shot = t_dn + 0.2
place("S1", "fx", shutter(), t_shot, 0.55, 0.1)
ev(t=round(t_shot, 5), kind="ui", screen="screenshot", value="SCREENSHOT SAVED", section="S1")
ev(t=round(t_shot, 5), kind="flash", target="Display", section="S1")
# riser over the second half of bar 2, then tape stop into lo-fi
place("S1", "fx", riser(SEC["S1"]["t1"] - step_t("S1", 16 + 4) + 0.02), step_t("S1", 16 + 4), 0.32)

# ----------------------------------------------------------------------------- S2 LO-FI 75
SW2 = 0.6
LK, LS, LH = LF["kick"][0]["x"], LF["snare"][0]["x"], LF["hat"]
for st in [0, 3, 10]:
    hit("S2", 1, LK, step_t("S2", st, SW2), 0.9, who="seq", sound="kick", vel=0.9)
    place("S2", "drums", sub808(hz("Bb1") if st < 8 else hz("C2"), 0.45, decay=0.35), step_t("S2", st, SW2), 0.28)
for st in [4, 12]:
    hit("S2", 2, LS, step_t("S2", st, SW2), 0.8, who="seq", sound="snare", color=col("S2", 1))
for st in range(0, 16, 2):
    hit("S2", 3, LH[(st // 2) % 2]["x"], step_t("S2", st, SW2), 0.4 + 0.1 * (st % 4 == 0), pan=0.2, who="seq",
        sound="hat", color=[0.85, 0.75, 1.0], vel=0.5)
# delay throw on the second snare (Knob FX tape delay, K1 twisted up)
d8 = 60 / 75 * 0.75
for k in range(1, 7):
    e = LS * (0.55 ** k)
    e = lowpass(e, 3200 - k * 350)
    place("S2", "fx", e, step_t("S2", 12, SW2) + k * d8, 0.7, pan=(-0.6 if k % 2 else 0.6))
lofi_ch = [["Bb2", "Db3", "F3", "Ab3", "C4"], ["C3", "E3", "G3", "Bb3", "Db4"]]
for h, chd in enumerate(lofi_ch):
    place("S2", "music", ep_chord(chd, 1.9, strum=0.02), step_t("S2", h * 8), 0.36)
    ev(t=round(step_t("S2", h * 8), 5), kind="pad", pad=15 + h, vel=0.6, who="seq", finger=None, sound="keys", section="S2",
       color=col("S2", 1), hold=0.2)
# hands: SHIFT (L) + B3 (R) = Flatten, then R twists K1, L plays chops
t0 = SEC["S2"]["t0"]
ev(t=round(t0 + 0.02, 5), kind="button", name="Btn_SHIFT", who="L", finger="thumb", hold=0.85, section="S2")
ev(t=round(t0 + 0.53, 5), kind="button", name="Btn_B3", who="R", finger="index", hold=0.16, section="S2")
place("S2", "fx", ui_tick(1900), t0 + 0.53, 0.25)
ev(t=round(t0 + 0.58, 5), kind="ui", screen="flatten", value="FLATTEN PAD · KNOB FX → A01", section="S2")
ev(t0=round(step_t("S2", 5), 5), t1=round(step_t("S2", 13), 5), kind="knob", name="Knob_K1", who="R", deg_from=-20, deg_to=50,
   section="S2")
ev(t=round(step_t("S2", 5), 5), kind="ui", screen="knobfx", value="TAPE DELAY · FEEDBACK", section="S2")
for st, (p, fing) in zip([8, 11, 14], [(9, "middle"), (10, "index"), (9, "middle")]):
    c = LF["chop"][[0, 1, 2][[8, 11, 14].index(st)]]["x"]
    c = c[: int(0.5 * SR)]
    hit("S2", p, fade(c), step_t("S2", st, SW2), 0.55, pan=-0.1, bus="music", who="L", finger=fing, sound="chop",
        color=col("S2"))
place("S2", "fx", vinyl(int(3.6 * SR), rate=30, level=1.0), t0, 0.16)

# ----------------------------------------------------------------------------- S3 AMBIENT · F Persian on 16 LEVELS
t0, t1 = SEC["S3"]["t0"], SEC["S3"]["t1"]
dr = DRONE[int(20 * SR): int(20 * SR) + int((t1 - t0 + 2.2) * SR)].copy()
env = np.ones(len(dr))
env[: int(0.6 * SR)] = np.linspace(0, 1, int(0.6 * SR)) ** 1.5
env[-int(1.2 * SR):] = np.linspace(1, 0, int(1.2 * SR))
place("S3", "music", dr * env[:, None], t0 - 0.2, 0.5)
ev(t=round(t0, 5), kind="button", name="Btn_16LEVELS", who="R", finger="index", hold=round(step_t("S3", 6) - t0, 4), section="S3")
scales = ["CHROMATIC", "MAJOR", "DORIAN", "BLUES", "HIRAJOSHI", "PERSIAN"]
ev(t0=round(t0 + 0.1, 5), t1=round(step_t("S3", 5), 5), kind="encoder", name="Encoder", who="R", finger="thumb", deg_from=0,
   deg_to=15 * (len(scales) - 1), section="S3")
for i, sc in enumerate(scales):
    tt = t0 + 0.1 + i * (step_t("S3", 5) - t0 - 0.1) / (len(scales) - 1)
    ev(t=round(tt, 5), kind="ui", screen="scales", value=sc, index=i, section="S3")
    place("S3", "fx", ui_tick(2400 + 120 * i), tt, 0.22)
# F Persian: F Gb A Bb Cb Db E — PAD 4 = root (16 LEVELS Tune puts the original pitch on PAD 4)
PERSIAN = ["F", "Gb", "A", "Bb", "Cb", "Db", "E"]


def persian_note(pad):
    deg = pad - 4
    o, k = divmod(deg, 7)
    nm = PERSIAN[k]
    octv = 4 + o + (1 if nm in ("Cb", "Db", "E") else 0)
    if nm == "Cb":
        return hz(f"B{octv - 1}")
    return hz(f"{nm}{octv}")


IR_BIG = make_ir(3.6, 0.03, 5200)
mel = [(6, 4), (7, 5), (8, 6), (9, 7), (10, 6), (11, 5), (12, 4), (13, 3), (14, 4)]  # (step, pad)
fingers = {"L": "index", "R": "index"}
for st, pad in mel:
    who = pad_hand(pad)
    x = karplus(persian_note(pad), 2.4)
    hit("S3", pad, x, step_t("S3", st), 0.52 if st != 14 else 0.6, pan=(pad - 7) * 0.08, bus="music", who=who,
        finger="index" if who == "R" else "middle", sound="santur", color=col("S3", 1 if pad % 2 else 0), hold=0.1)
low = karplus(hz("F3"), 3.0)
place("S3", "music", low, step_t("S3", 6), 0.32, -0.2)
ev(t=round(t0, 5), kind="ui", screen="sixteen", value="16 LEVELS · TUNE", section="S3")

# ----------------------------------------------------------------------------- S4 GLITCH BASS 120
t0, t1 = SEC["S4"]["t0"], SEC["S4"]["t1"]
BASS = [(0, "F1", 5, 0.35), (3, "F2", 8, 0.15), (6, "F1", 5, 0.2), (8, "Ab1", 6, 0.25), (10, "F1", 5, 0.15),
        (11, "Eb2", 7, 0.15), (14, "C2", 6, 0.2)]
for bar in range(2):
    for st, nt, pad, dd in BASS:
        tt = step_t("S4", bar * 16 + st)
        hit("S4", pad, bass_note(hz(nt), dd + 0.15), tt, 0.5, bus="music", who=pad_hand(pad),
            finger="index" if pad in (6, 7) else "middle", sound="bass", color=col("S4"), hold=min(0.18, dd))
# glitch: Matiere circuit-bent / P4source slices, crushed, on pads 13–16 (sequenced)
gsteps = [2, 5, 7, 9, 12, 13, 15, 18, 21, 23, 26, 27, 28, 29]
for i, st in enumerate(gsteps):
    src, ons = (BENT, BENT_ON) if i % 2 else (TEX, TEX_ON)
    sl = slice_of(src, ons[i % len(ons)], 0.11)
    sl = crush(highpass(sl, 250), 7, 3)
    hit("S4", 13 + (i % 4), sl, step_t("S4", st), 0.7, pan=rng.uniform(-0.7, 0.7), bus="fx", sound="glitch",
        color=col("S4", 1) if i % 3 == 0 else col("S4"), vel=0.7, hold=0.06)
for i, st in enumerate([4, 20]):
    place("S4", "fx", blip(1800, 300, 0.09), step_t("S4", st), 0.18, 0.4 * (-1) ** i)
# stutter at end of bar 1 (buffer repeat of the bass)
ev(t=round(t0, 5), kind="ui", screen="boot", value="SAMPLEBOOT · SELECT OS", section="S4")
ev(t=round(step_t("S4", 8), 5), kind="ui", screen="boot", value="DOOM · MELODEE · RHYTHMER", section="S4")
ev(t=round(step_t("S4", 16), 5), kind="ui", screen="sdk", value="KNOB FX SDK · DEV MODE · SSH", section="S4")
# build into the drop: UK garage snare roll + rising filtered kick
roll = [24, 26, 28, 29, 30, 30.5, 31, 31.25, 31.5, 31.75]
for i, st in enumerate(roll):
    g = 0.18 + 0.05 * i
    sx = highpass(GL["snare"][0]["x"], 400 + 140 * i)
    tt = SEC["S4"]["t0"] + st * (60 / 120 / 4)
    hit("S4", 2, sx, tt, g, bus="drums", sound="roll", color=col("S5"), vel=min(1, 0.4 + 0.06 * i), hold=0.05)
place("S4", "fx", riser(1.0, 300, 4000), t1 - 1.0, 0.25)

# ----------------------------------------------------------------------------- S5 DEEP HOUSE 120
t0, t1 = SEC["S5"]["t0"], SEC["S5"]["t1"]
DK, DC = DH["kick"][0]["x"], DH["clap"][0]["x"]
kick_times = []
for bar in range(3):
    for beat in range(4):
        tt = step_t("S5", bar * 16 + beat * 4)
        kick_times.append(tt)
        hit("S5", 1, DK, tt, 0.95, who="L", finger="middle", sound="kick", color=col("S5"), vel=0.95)
        place("S5", "drums", sub808(hz("F1"), 0.3, decay=0.3), tt, 0.22)
        if beat in (1, 3):
            hit("S5", 2, DC, tt, 0.72, pan=-0.05, who="L", finger="index", sound="clap", color=col("S5", 1))
        hit("S5", 4, DH["ohat"][0]["x"][: int(0.22 * SR)], step_t("S5", bar * 16 + beat * 4 + 2), 0.3, pan=0.25,
            sound="open hat", color=[1.0, 0.85, 0.5], vel=0.55)
    for st in range(16):
        g = 0.26 + 0.1 * (st % 4 == 2)
        hit("S5", 3, DH["hat"][st % 2]["x"], step_t("S5", bar * 16 + st, 0.54), g, pan=0.35, sound="shaker",
            color=[0.9, 0.9, 1.0], vel=0.35)
# bassline + stabs (R hand plays stabs on pads 11/12/15/16)
HB = [(0, "F1"), (3, "F2"), (6, "F1"), (7, "Ab1"), (10, "C2"), (13, "Eb2"), (14, "F1")]
for bar in range(3):
    for st, nt in HB:
        tt = step_t("S5", bar * 16 + st)
        place("S5", "music", bass_note(hz(nt), 0.24), tt, 0.5)
        ev(t=round(tt, 5), kind="light", pad=5 + (HB.index((st, nt)) % 4), intensity=0.55, color=col("S5", 1), section="S5")
STAB = {0: (["F3", "Ab3", "C4", "Eb4", "G4"], 11), 1: (["Db3", "F3", "Ab3", "C4", "Eb4"], 12),
        2: (["Bb2", "Db3", "F3", "Ab3", "C4"], 15)}
for bar in range(3):
    notes, pad = STAB[bar]
    for st in (3, 6, 10, 13):
        tt = step_t("S5", bar * 16 + st)
        hit("S5", pad if st != 10 else pad + 1 if pad in (11, 15) else pad - 1, house_stab(notes), tt, 0.33,
            pan=0.1 * (-1) ** st, bus="music", who="R", finger="index" if st in (3, 10) else "middle", sound="stab",
            color=col("S5", 1) if st % 2 else [1.0, 0.69, 0.0], vel=0.8)
place("S5", "fx", DH["cym"][0]["x"], t0, 0.35, 0.2)
place("S5", "fx", riser(1.0, 220, 5000), t1 - 1.0, 0.22)
ev(t=round(t0, 5), kind="ui", screen="seq", value="SEQ 04 · 120 BPM", section="S5")

# ----------------------------------------------------------------------------- S6 TECHNO 128.57
t0, t1 = SEC["S6"]["t0"], SEC["S6"]["t1"]
q6 = 60 / SEC["S6"]["bpm"] / 4
TKK = TK["kick"][0]["x"]
IR_RUM = make_ir(1.4, 0.0, 400)
mute_from, mute_to = step_t("S6", 12), step_t("S6", 16)
tech_kicks = []
for bar in range(2):
    for beat in range(4):
        tt = step_t("S6", bar * 16 + beat * 4)
        muted = mute_from - 1e-6 <= tt < mute_to - 1e-6
        if not muted:
            tech_kicks.append(tt)
            hit("S6", 1, TKK, tt, 1.0, who="seq", sound="kick", color=col("S6"), vel=1.0)
            place("S6", "drums", sub808(hz("F1"), 0.28, drive=2.5, decay=0.25), tt, 0.28)
            rum = reverb(np.stack([lowpass(TKK.mean(1), 160)] * 2, 1), IR_RUM, 1.0)
            place("S6", "music", rum, tt + q6 * 1.5, 0.5)
        if beat in (1, 3):
            hit("S6", 2, TK["clap"][0]["x"], tt, 0.6, who="seq", sound="clap", color=col("S6", 1))
        hit("S6", 4, TK["ohat"][0]["x"][: int(0.16 * SR)], step_t("S6", bar * 16 + beat * 4 + 2), 0.32, pan=0.2,
            sound="open hat", color=[1, 1, 1], vel=0.6)
    for st in range(16):
        hit("S6", 3, TK["hat"][st % 2]["x"], step_t("S6", bar * 16 + st), 0.24 + 0.1 * (st % 2 == 0), pan=-0.3,
            sound="hat", color=[0.95, 0.9, 0.9], vel=0.3)
# metallic Matiere pings on pads 9/10 (sequenced)
for i, st in enumerate([3, 6, 11, 14, 19, 22, 27]):
    sl = slice_of(TEX, TEX_ON[(i * 3 + 5) % len(TEX_ON)], 0.18)
    hit("S6", 9 + (i % 2), highpass(sl, 600), step_t("S6", st), 0.3, pan=0.5 * (-1) ** i, bus="fx", sound="ping",
        color=col("S6", 1), vel=0.6)
# MUTE drop: R taps MUTE, L taps PAD 1 (kick muted, pad goes red) then unmutes on the bar
ev(t=round(step_t("S6", 10), 5), kind="button", name="Btn_MUTE", who="R", finger="index", hold=0.12, section="S6")
ev(t=round(step_t("S6", 11.5), 5), kind="pad", pad=1, vel=0.6, who="L", finger="middle", sound="mute", section="S6",
   color=[0.89, 0.0, 0.17], hold=0.08)
ev(t0=round(mute_from, 5), t1=round(mute_to, 5), kind="mute", pad=1, section="S6")
ev(t=round(mute_to - 0.03, 5), kind="pad", pad=1, vel=0.8, who="L", finger="middle", sound="unmute", section="S6",
   color=col("S6"), hold=0.08)
place("S6", "fx", riser(mute_to - mute_from, 120, 1500), mute_from, 0.2)
ev(t=round(step_t("S6", 10), 5), kind="ui", screen="mute", value="MUTE · PAD A01", section="S6")
# Flex Beat: SHIFT + PAD FX (L), then stutters on pads 13/14 with accelerating repeats
ev(t=round(step_t("S6", 16) + 0.03, 5), kind="button", name="Btn_SHIFT", who="L", finger="thumb", hold=0.3, section="S6")
ev(t=round(step_t("S6", 17), 5), kind="button", name="Btn_PADFX", who="L", finger="index", hold=0.12, section="S6")
ev(t=round(step_t("S6", 17), 5), kind="ui", screen="flexbeat", value="FLEX BEAT", section="S6")
ev(t0=round(step_t("S6", 17), 5), t1=round(t1, 5), kind="led", name="Btn_PADFX", color=[1.0, 0.35, 0.12], section="S6")
STUT = [(24, 2, 13, "index"), (26, 2, 14, "middle"), (28, 4, 13, "index"), (29, 4, 14, "middle"), (30, 8, 13, "index"),
        (30.5, 8, 14, "middle")]
stut_ranges = []
for st, rate, pad, fing in STUT:
    tt = step_t("S6", st)
    ev(t=round(tt, 5), kind="pad", pad=pad, vel=0.9, who="L", finger=fing, sound=f"flex 1/{8 * rate}", section="S6",
       color=[1.0, 0.35, 0.12], hold=0.07)
    stut_ranges.append((tt, rate))
# STOP STOP (R): double-tap kills everything at the bar line
t_stop1, t_stop2 = t1 - 0.30, t1 - 0.02
ev(t=round(t_stop1, 5), kind="button", name="Btn_STOP", who="R", finger="index", hold=0.08, section="S6")
ev(t=round(t_stop2, 5), kind="button", name="Btn_STOP", who="R", finger="index", hold=0.1, section="S6")
ev(t=round(t_stop2 + 0.02, 5), kind="ui", screen="stop", value="ALL SOUND OFF", section="S6")
ev(t=round(t_stop2 + 0.02, 5), kind="alloff", section="S6")

# ----------------------------------------------------------------------------- S7 END CARD
t0 = SEC["S7"]["t0"]
T_HEY = 29.1
ev(t=round(T_HEY, 5), kind="pad", pad=16, vel=1.0, who="R", finger="index", sound="hey", section="S7",
   color=[0.89, 0.0, 0.17], hold=0.12)
for j, p in enumerate([15, 12, 11, 14, 8, 10, 7, 13, 4, 6, 3, 9, 5, 2, 1]):
    ev(t=round(T_HEY + 0.03 * (j + 1), 5), kind="light", pad=p, intensity=0.9 - j * 0.03, color=[0.89, 0.0, 0.17], section="S7")
ev(t=round(t0 + 0.4, 5), kind="ui", screen="endcard", value="MPC SAMPLE SECRETS", section="S7")
place("S7", "fx", vinyl(int(2.7 * SR), rate=10, level=0.4), t0 + 0.05, 0.05)

# ----------------------------------------------------------------------------- per-section processing + transitions
def seg(i0, i1, x):
    return x[i0:i1]


def section_bus(sid):
    b = bufs[sid]
    return b["drums"], b["music"], b["fx"]


# S2 lo-fi colouring
d, m, f = section_bus("S2")
d[:] = crush(lowpass(d, 5200), 12, 1) * 1.05
m[:] = wow(crush(lowpass(m, 3400), 10, 2))
# S3 ambient reverb
d, m, f = section_bus("S3")
m[:] = reverb(m, IR_BIG, 0.55)
# S1 + S5 + S6 room
IR_ROOM = make_ir(0.6, 0.01, 7000)
for sid in ("S1", "S5"):
    d, m, f = section_bus(sid)
    m[:] = reverb(m, make_ir(1.2, 0.015, 6000), 0.3)
    d[:] = reverb(d, IR_ROOM, 0.12)
# S4 glitch: crush the bass a touch + stereo widening on fx
d, m, f = section_bus("S4")
m[:] = np.tanh(1.3 * m)
f[:] = reverb(f, IR_ROOM, 0.25)
# S5 / S6 sidechain pump on music + fx


def pump(x, kicks, depth=0.6, tau=0.11):
    g = np.ones(len(x))
    t = t_axis(len(x))
    for k in kicks:
        i = int(k * SR)
        L = int(0.4 * SR)
        g[i:i + L] = np.minimum(g[i:i + L], 1 - depth * np.exp(-t[:L] / tau))
    return x * g[:, None]


d, m, f = section_bus("S5")
m[:] = pump(m, kick_times, 0.55)
d, m, f = section_bus("S6")
m[:] = pump(m, tech_kicks, 0.7, 0.09)
f[:] = pump(f, tech_kicks, 0.4)

# ---- Flex Beat stutter on the S6 mix (buffer repeat, accelerating)
for b in BUSES:
    x = bufs["S6"][b]
    for k, (tt, rate) in enumerate(stut_ranges):
        i0 = int(tt * SR)
        nxt = stut_ranges[k + 1][0] if k + 1 < len(stut_ranges) else SEC["S6"]["t1"]
        i1 = int(nxt * SR)
        L = max(32, int(q6 * 4 / rate * SR / 2))  # repeat length shrinks as rate rises
        grain = x[i0:i0 + L].copy()
        grain = fade(grain, 0.0005, 0.002)
        reps = int(np.ceil((i1 - i0) / L))
        x[i0:i1] = np.tile(grain, (reps, 1))[: i1 - i0]

# ---- section gates (where each section is allowed to sound)


def gate(sid, pre=0.0, tail=0.0, tail_fade=0.0, hard_end=False):
    s = SEC[sid]
    g = np.zeros(N + SR * 4)
    i0 = max(0, int((s["t0"] - pre) * SR))
    i1 = int(s["t1"] * SR)
    g[i0:i1] = 1
    if tail > 0 and not hard_end:
        L = int(tail * SR)
        g[i1:i1 + L] = np.linspace(1, 0, L) ** (1 + tail_fade)
    return g


G = {
    "S0": gate("S0", 0, 2.0, 1.0),       # drone/vinyl ring under the hit
    "S1": gate("S1", 0, 0, hard_end=True),
    "S2": gate("S2", 0, 1.6, 1.5),        # lo-fi tail washes into the ambient
    "S3": gate("S3", 0.25, 1.5, 0.5),     # drone tails under the glitch
    "S4": gate("S4", 0, 0, hard_end=True),
    "S5": gate("S5", 0, 0.05, 0.0),
    "S6": gate("S6", 0, 0, hard_end=True),
    "S7": gate("S7", 0, 4.0, 0.0),
}
# S0: let the hit's ring belong to S1; S0 itself ends at the hit
G["S0"][int(1.8 * SR):] *= 0.35
# tape stop at the end of S1 (last beat)
tsl = int(step_t("S1", 16 + 13) * SR)
tse = int(SEC["S1"]["t1"] * SR)
for b in BUSES:
    bufs["S1"][b] = tape_stop(bufs["S1"][b], tsl, tse)

stems = {b: np.zeros((N, 2)) for b in BUSES}
for sid in SEC:
    for b in BUSES:
        stems[b] += (bufs[sid][b] * G[sid][:, None])[:N]

# hard silence after STOP STOP until the "hey"
kill = int((t_stop2 + 0.02) * SR)
for b in BUSES:
    stems[b][kill:int(T_HEY * SR) - 10] *= 0.0
    stems[b][kill - int(0.004 * SR):kill] *= np.linspace(1, 0, int(0.004 * SR))[:, None]

# ---- "hey" placeholder slot (the VO step drops the TTS shout here); keep a marker
HEY_T = T_HEY

# ----------------------------------------------------------------------------- master
bal = {"drums": 1.0, "music": 0.9, "fx": 0.95}
mix = sum(stems[b] * bal[b] for b in BUSES)
mix = highpass(mix, 28, 4)
mix = mix + 0.22 * highpass(mix, 3500, 2)
# gentle glue: RMS compressor
env = np.sqrt(np.convolve((mix ** 2).mean(1), np.ones(int(0.03 * SR)) / int(0.03 * SR), "same")) + 1e-9
thr = 0.18
gain = np.where(env > thr, (thr / env) ** 0.35, 1.0)
gain = signal.lfilter([0.002], [1, -0.998], gain)
mix *= gain[:, None]
# loudness: aim −15 LUFS for the bed (final mix with VO is mastered later)
try:
    import pyloudnorm as pyln
    meter = pyln.Meter(SR)
    lufs = meter.integrated_loudness(mix)
    mix *= 10 ** ((-15.0 - lufs) / 20)
    for b in BUSES:
        stems[b] *= 10 ** ((-15.0 - lufs) / 20) * bal[b]
except Exception as e:  # pragma: no cover
    print("loudness skipped", e)
mix = np.tanh(mix * 1.1) / 1.1
peak = np.abs(mix).max()
if peak > 0.89:
    mix *= 0.89 / peak
sf.write(OUT / "music_bed.wav", mix.astype(np.float32), SR, subtype="PCM_24")
for b in BUSES:
    sf.write(OUT / f"stem_{b}.wav", np.clip(stems[b], -1, 1).astype(np.float32), SR, subtype="PCM_24")

EVENTS.sort(key=lambda e: e.get("t", e.get("t0", 0)))
meta = dict(fps=FPS, duration=DUR, sr=SR, key="F minor", hey_t=HEY_T,
            sections=[dict(id=s["id"], name=s["name"], t0=s["t0"], t1=s["t1"], bpm=s["bpm"], color=list(s["color"]),
                           alt=list(s["alt"]), f0=round(s["t0"] * FPS), f1=round(s["t1"] * FPS)) for s in SEC.values()],
            samples_used=used, events=EVENTS)
json.dump(meta, open(OUT / "events.json", "w"), indent=1)
n_pad = sum(1 for e in EVENTS if e["kind"] == "pad")
n_live = sum(1 for e in EVENTS if e["kind"] == "pad" and e["who"] in ("L", "R"))
print(f"wrote music_bed.wav ({DUR}s), stems, events.json: {len(EVENTS)} events, {n_pad} pad hits ({n_live} by hand)")
for s in SEC.values():
    print(f"  {s['id']} {s['name']:12s} {s['t0']:7.3f}–{s['t1']:7.3f}s  frames {round(s['t0'] * FPS)}–{round(s['t1'] * FPS)}  {s['bpm']:.2f} BPM")
