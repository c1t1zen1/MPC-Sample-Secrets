"""Final mix: music bed + TTS narrator (aiden) + "Hey!" one-shot, VO ducking, master to −14 LUFS / −1 dBTP.

Outputs (mix/): final_mix.wav, music_only.wav (same master gain, no VO), vo_only.wav, vo_cues.json
Run: .venv/bin/python -I mix/mix_final.py [voice]
"""
import json
import sys
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
SR = 48000
DUR = 30.0
N = int(SR * DUR)
VOICE = sys.argv[1] if len(sys.argv) > 1 else "aiden"
VOJ = json.load(open(ROOT / "vo/vo_lines.json"))
EV = json.load(open(ROOT / "music/out/events.json"))

# VO start times (s), placed against the beat grid in DESIGN.md
CUES = {"L01": 0.22, "L02": 2.02, "L03": 4.40, "L04": 7.22, "L05": 10.40, "L06": 13.62, "L07": 17.70, "L08": 23.62,
        "L09": 27.80}
HEY_T = EV["hey_t"]


def load(p):
    x, sr = sf.read(str(p), always_2d=True, dtype="float64")
    if sr != SR:
        g = np.gcd(SR, sr)
        x = signal.resample_poly(x, SR // g, sr // g, axis=0)
    return x.mean(1)


def sos(kind, f, order=2, **kw):
    return signal.butter(order, f, kind, fs=SR, output="sos", **kw)


def peaking(x, f0, gain_db, q=1.0):
    A = 10 ** (gain_db / 40)
    w0 = 2 * np.pi * f0 / SR
    al = np.sin(w0) / (2 * q)
    b = [1 + al * A, -2 * np.cos(w0), 1 - al * A]
    a = [1 + al / A, -2 * np.cos(w0), 1 - al / A]
    return signal.lfilter(b, a, x)


def comp(x, thr_db=-20, ratio=3.0, att=0.004, rel=0.12):
    env = np.abs(x)
    a_a, a_r = np.exp(-1 / (att * SR)), np.exp(-1 / (rel * SR))
    e = np.zeros_like(env)
    prev = 0.0
    for i, v in enumerate(env):  # fine for ~30 s mono
        c = a_a if v > prev else a_r
        prev = c * prev + (1 - c) * v
        e[i] = prev
    db = 20 * np.log10(e + 1e-9)
    gr = np.minimum(0, (thr_db - db) * (1 - 1 / ratio))
    return x * 10 ** (gr / 20)


def room_ir(rt=0.35):
    n = int(rt * 1.4 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(7)
    ir = rng.standard_normal((n, 2)) * np.exp(-6.91 * t / rt)[:, None]
    ir = signal.sosfilt(sos("low", 5000), ir, axis=0)
    ir[: int(0.008 * SR)] = 0
    return ir / np.sqrt((ir ** 2).sum())


music = sf.read(ROOT / "music/out/music_bed.wav", always_2d=True)[0][:N]
vo = np.zeros(N)
cues_out = {}
for lid, t0 in CUES.items():
    meta = VOJ[VOICE][lid]
    x = load(ROOT / "vo" / meta["file"])
    i = int(t0 * SR)
    vo[i:i + len(x)] += x[: N - i]
    cues_out[lid] = dict(t0=t0, t1=round(t0 + len(x) / SR, 3), text=meta["text"])
# "Hey!" one-shot: the shout take, doubled + a short slap
hey_file = ROOT / "vo/lines" / VOICE / "HEY_1.wav"
hey = load(hey_file)
i = int(HEY_T * SR)
vo[i:i + len(hey)] += hey[: N - i] * 1.1
cues_out["HEY"] = dict(t0=HEY_T, t1=round(HEY_T + len(hey) / SR, 3), text="Hey!")

# VO chain: HP 90, presence +2.5 dB @ 3.2 k, air +1.5 @ 9 k, compression, tiny room
v = signal.sosfilt(sos("high", 90), vo)
v = peaking(v, 3200, 2.5, 0.9)
v = peaking(v, 9000, 1.5, 0.7)
v = peaking(v, 250, -2.0, 1.0)
v = comp(v, -22, 3.0)
v_st = np.stack([v, v], 1)
wet = np.stack([signal.fftconvolve(v, room_ir()[:, c])[:N] for c in range(2)], 1)
v_st = v_st + 0.08 * wet
# hey gets more space
hey_rev = np.zeros((N, 2))
hy = np.zeros(N)
hy[i:i + len(hey)] = hey[: N - i]
big = room_ir(1.6)
hey_rev = np.stack([signal.fftconvolve(hy, big[:, c])[:N] for c in range(2)], 1) * 0.35
v_st += hey_rev

# ducking: music −7 dB under the voice (40 ms attack, 260 ms release)
env = np.abs(v)
env = signal.lfilter([1 - np.exp(-1 / (0.02 * SR))], [1, -np.exp(-1 / (0.02 * SR))], env)
act = np.clip((20 * np.log10(env + 1e-9) + 48) / 12, 0, 1)
g = 10 ** (-7 * act / 20)
gs = np.zeros_like(g)
prev = 1.0
a_a, a_r = np.exp(-1 / (0.04 * SR)), np.exp(-1 / (0.26 * SR))
for k, val in enumerate(g):
    c = a_a if val < prev else a_r
    prev = c * prev + (1 - c) * val
    gs[k] = prev
music_d = music * gs[:, None]

meter = pyln.Meter(SR)
vo_gain = 10 ** ((meter.integrated_loudness(music) + 3.0 - meter.integrated_loudness(v_st + 1e-9)) / 20)
mix = music_d + v_st * vo_gain


def master(x, target=-14.0, ceiling=-1.0):
    lufs = meter.integrated_loudness(x)
    x = x * 10 ** ((target - lufs) / 20)
    # soft-knee limiter via oversampled peak detection
    up = signal.resample_poly(x, 4, 1, axis=0)
    pk = np.abs(up).max(1)
    lim = 10 ** (ceiling / 20)
    gr = np.minimum(1, lim / (pk + 1e-9))
    gr = np.minimum.reduceat(gr, np.arange(0, len(gr), 4))[: len(x)]
    # smooth gain (fast attack via min filter, slow release)
    from scipy.ndimage import minimum_filter1d
    gr = minimum_filter1d(gr, int(0.003 * SR))
    gsm = np.copy(gr)
    rel = np.exp(-1 / (0.08 * SR))
    for k in range(1, len(gsm)):
        gsm[k] = min(gr[k], rel * gsm[k - 1] + (1 - rel) * gr[k])
    return x * gsm[:, None], 10 ** ((target - lufs) / 20)


final, mg = master(mix)
mus_only = music * mg
mus_only = np.clip(mus_only, -0.89, 0.89)
OUT = ROOT / "mix"
sf.write(OUT / "final_mix.wav", final.astype(np.float32), SR, subtype="PCM_24")
sf.write(OUT / "music_only.wav", mus_only.astype(np.float32), SR, subtype="PCM_24")
sf.write(OUT / "vo_only.wav", (v_st * vo_gain * mg).astype(np.float32), SR, subtype="PCM_24")
json.dump(cues_out, open(OUT / "vo_cues.json", "w"), indent=1)
print("final LUFS", round(meter.integrated_loudness(final), 2), "peak dBFS", round(20 * np.log10(np.abs(final).max()), 2))
for k, c in cues_out.items():
    print(f"  {k}: {c['t0']:6.2f}–{c['t1']:6.2f}  {c['text']}")
