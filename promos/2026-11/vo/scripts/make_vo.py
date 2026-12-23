"""Render the promo VO lines with several local TTS voices, verify with Whisper, keep the best take.

Usage: .venv/bin/python scripts/make_vo.py [voice ...]
Voices: aiden ryan nova bella   (see VOICES below)
"""
import sys, os, re, json, time, subprocess, tempfile
sys.path.insert(0, os.path.dirname(__file__))
import espeak_fix  # noqa: F401  (must precede Kokoro import)
import numpy as np, soundfile as sf, pyloudnorm as pyln
from scipy.signal import resample_poly
import mlx_whisper
from mlx_audio.tts.utils import load_model

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw")
OUT = os.path.join(ROOT, "lines")
WHISPER = "mlx-community/whisper-large-v3-turbo"
SR_OUT = 48000

BASE_INSTRUCT = ("Energetic, warm, confident hype narrator for a beatmaking video. Crisp diction, "
                 "rapid-fire fast pace, very short pauses.")
MAX_SPEEDUP = 1.15
LINES = {
    "L01": ("This box has secrets.", "This box has secrets.", 1.6,
            "Intriguing and confident, a little hushed, then punchy. Fast pace."),
    "L02": ("And Akai just opened the door.", "And Ah-kye just opened the door.", 2.3, None),
    "L03": ("New in one point four: Stop plus Erase. Instant screenshot.",
            "New in one point four: Stop plus Erase. Instant screenshot!", 2.8, None),
    "L04": ("Shift plus B3 flattens your effect, so you can stack another.",
            "Shift plus B three flattens your effect, so you can stack another.", 3.0, None),
    "L05": ("Hold Sixteen Levels and turn. Nineteen scales. Now you're in key.",
            "Hold Sixteen Levels and turn. Nineteen scales. Now you're in key.", 3.1, None),
    "L06": ("Custom operating systems. DOOM. And Akai's own SDK.",
            "Custom operating systems. Doom! And Ah-kye's own S D K.", 3.6,
            "Excited and punchy, staccato delivery, fast pace."),
    "L07": ("It's all in MPC Sample Secrets, the living manual, updated every month.",
            "It's all in M P C Sample Secrets, the living manual, updated every month.", 5.0, None),
    "L08": ("A hundred and twenty-eight combos. Every one sourced.",
            "A hundred and twenty-eight combos. Every one sourced.", 3.2, None),
    "L09": ("Link in bio.", "Link in bio!", 1.2, "Confident, punchy and quick, with a smile."),
}
HEYS = {
    "HEY_1": "Shouting excitedly, loud and energetic, hyping up a crowd.",
    "HEY_2": "Hype-man ad-lib, punchy, confident and cool.",
    "HEY_3": "Playful and sing-song, smiling, a little teasing.",
}
VO_REF_TEXT = ("Welcome back to the lab. Today we're digging into the tiny box with big secrets, "
               "and trust me, you're going to love this.")
VOICES = {
    "aiden": dict(kind="qwen_cv", model="mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16", speaker="aiden", takes=6),
    "ryan": dict(kind="qwen_cv", model="mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16", speaker="ryan", takes=6),
    "nova": dict(kind="qwen_clone", model="mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16",
                 ref=os.path.join(RAW, "vd_f_b_0.wav"), takes=6),
    "bella": dict(kind="kokoro", model="mlx-community/Kokoro-82M-bf16", voice="af_bella", speeds=(1.05, 1.15, 1.25)),
}

# ---------- text normalisation for WER ----------
SUBS = [(r"\bone point four\b", "1.4"), (r"\b1\.4\b", "1.4"), (r"\bb[\s-]?three\b", "b3"), (r"\bb[\s-]?3\b", "b3"),
        (r"\bs\.?\s?d\.?\s?k\.?\b", "sdk"), (r"\bm\.?\s?p\.?\s?c\.?\b", "mpc"), (r"\bah[\s-]?kye\b", "akai"),
        (r"\bsixteen\b", "16"), (r"\bnineteen\b", "19"),
        (r"\b(a|one) hundred (and )?twenty[\s-]?eight\b", "128"), (r"\b128\b", "128"),
        (r"\bgonna\b", "going to"), (r"\beveryone\b", "every one"), (r"\bplus\b", "+"), (r"\+", " plus ")]

def norm(s):
    s = s.lower().replace("’", "'")
    for a, b in SUBS:
        s = re.sub(a, b, s)
    s = re.sub(r"[^a-z0-9.' ]+", " ", s).replace(". ", " ").rstrip(".")
    return s.split()

def wer(ref, hyp):
    r, h = norm(ref), norm(hyp)
    d = np.zeros((len(r) + 1, len(h) + 1), int)
    d[:, 0] = range(len(r) + 1); d[0, :] = range(len(h) + 1)
    for i in range(1, len(r) + 1):
        for j in range(1, len(h) + 1):
            d[i, j] = min(d[i - 1, j] + 1, d[i, j - 1] + 1, d[i - 1, j - 1] + (r[i - 1] != h[j - 1]))
    return d[-1, -1] / max(1, len(r))

# ---------- audio helpers ----------
def to48k(a, sr):
    a = np.asarray(a, np.float64).ravel()
    if sr == SR_OUT:
        return a
    g = np.gcd(sr, SR_OUT)
    return resample_poly(a, SR_OUT // g, sr // g)

def trim(a, sr=SR_OUT, head=0.020, tail=0.060, thr_db=-42.0):
    fr = int(0.010 * sr)
    n = len(a) // fr
    rms = np.sqrt(np.mean(a[: n * fr].reshape(n, fr) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms / (np.max(np.abs(a)) + 1e-9))
    on = np.where(db > thr_db)[0]
    if len(on) == 0:
        return a, 0.0
    s = max(0, on[0] * fr - int(head * sr)); e = min(len(a), (on[-1] + 1) * fr + int(tail * sr))
    out = a[s:e].copy()
    fi, fo = int(0.005 * sr), int(0.030 * sr)
    out[:fi] *= np.linspace(0, 1, fi); out[-fo:] *= np.linspace(1, 0, fo)
    # longest internal gap (unnatural pauses / hiccups)
    seg = db[on[0]: on[-1] + 1] < thr_db
    gap, cur = 0, 0
    for x in seg:
        cur = cur + 1 if x else 0; gap = max(gap, cur)
    return out, gap * 0.010

def squeeze_gaps(a, sr=SR_OUT, thr_db=-38.0, keep=0.10, min_gap=0.14):
    """Shorten internal pauses longer than min_gap to `keep` seconds (equal-power crossfade)."""
    fr = int(0.010 * sr)
    n = len(a) // fr
    rms = np.sqrt(np.mean(a[: n * fr].reshape(n, fr) ** 2, axis=1) + 1e-12)
    quiet = 20 * np.log10(rms / (np.max(np.abs(a)) + 1e-9)) < thr_db
    runs, i = [], 0
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]:
                j += 1
            if i > 0 and j < n and (j - i) * 0.010 > min_gap:
                runs.append((i * fr, j * fr))
            i = j
        else:
            i += 1
    if not runs:
        return a
    out, last, xf = [], 0, int(0.012 * sr)
    for s, e in runs:
        half = int(keep * sr / 2)
        out.append(a[last: s + half])
        last = e - half
    out.append(a[last:])
    res = out[0]
    for seg in out[1:]:
        if len(res) > xf and len(seg) > xf:
            t = np.linspace(0, np.pi / 2, xf)
            mix = res[-xf:] * np.cos(t) + seg[:xf] * np.sin(t)
            res = np.concatenate([res[:-xf], mix, seg[xf:]])
        else:
            res = np.concatenate([res, seg])
    return res

def atempo(a, factor):
    with tempfile.TemporaryDirectory() as td:
        i, o = os.path.join(td, "i.wav"), os.path.join(td, "o.wav")
        sf.write(i, a, SR_OUT, subtype="FLOAT")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", i, "-af", f"atempo={factor:.4f}", o], check=True)
        b, _ = sf.read(o)
    return b

def true_peak(a):
    return np.max(np.abs(resample_poly(a, 4, 1))) + 1e-12

def master(a):
    meter = pyln.Meter(SR_OUT, block_size=0.200 if len(a) > 0.4 * SR_OUT else 0.100)
    a = pyln.normalize.loudness(a, meter.integrated_loudness(a), -16.0)
    lim = 10 ** (-1.2 / 20)
    if true_peak(a) > lim:  # simple smooth gain limiter
        env = np.maximum(np.abs(a), 1e-9)
        gain = np.minimum(1.0, lim / env)
        k = int(0.004 * SR_OUT)
        from scipy.ndimage import minimum_filter1d, uniform_filter1d
        gain = uniform_filter1d(minimum_filter1d(gain, k * 2 + 1), k * 2 + 1)
        a = a * gain
        while true_peak(a) > lim:
            a *= 0.98
    return a

def asr(a):
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "x.wav"); sf.write(f, a, SR_OUT)
        r = mlx_whisper.transcribe(f, path_or_hf_repo=WHISPER, language="en", temperature=0.0)
    segs = r.get("segments") or [{"avg_logprob": -5}]
    return r["text"].strip(), float(np.mean([s["avg_logprob"] for s in segs]))

# ---------- generation ----------
def gen(model, cfg, text, instruct, take):
    if cfg["kind"] == "qwen_cv":
        res = model.generate_custom_voice(text=text, speaker=cfg["speaker"], language="English",
                                          instruct=instruct, temperature=0.75 + 0.05 * take)
    elif cfg["kind"] == "qwen_clone":
        res = model.generate(text=text, ref_audio=cfg["ref"], ref_text=VO_REF_TEXT, lang_code="english",
                             temperature=0.75 + 0.05 * take)
    else:
        res = model.generate(text=text, voice=cfg["voice"], speed=cfg["speeds"][take], lang_code="a")
    res = list(res)
    return np.concatenate([np.array(r.audio).ravel() for r in res]), model.sample_rate

# Re-take overrides: different TTS input for a voice/line (e.g. Kokoro phoneme markup for "Akai's").
OVERRIDES = {
    ("nova", "L03"): "New in one point four, Stop plus Erase, instant screenshot!",
    ("bella", "L06"): "Custom operating systems. Doom! And [Akai's](/ɑkˈIz/) own S D K.",
}

def run_voice(name, only=None, takes=None):
    """only: list of line ids to redo (merged into the existing report); takes: take count override."""
    global MAX_SPEEDUP
    cfg = VOICES[name]
    model = load_model(cfg["model"])
    os.makedirs(os.path.join(OUT, name), exist_ok=True)
    os.makedirs(os.path.join(RAW, name), exist_ok=True)
    rp = os.path.join(OUT, name, "report.json")
    report = json.load(open(rp)) if (only and os.path.exists(rp)) else {}
    if only:
        MAX_SPEEDUP = 1.20
    jobs = [(k, v[1], v[0], v[2], v[3] or BASE_INSTRUCT) for k, v in LINES.items()]
    jobs += [(k, "Hey!", "Hey!", 1.0, ins) for k, ins in HEYS.items()]
    jobs = [j for j in jobs if not only or j[0] in only]
    for lid, tts_in, text, maxd, instruct in jobs:
        tts_in = OVERRIDES.get((name, lid), tts_in)
        if cfg["kind"] == "kokoro":
            ntakes = len(cfg["speeds"])
            if only:  # sweep finer speeds on re-takes
                cfg = dict(cfg, speeds=tuple(np.round(np.linspace(1.0, 1.3, 7), 3)))
                ntakes = 7
        else:
            ntakes = takes or cfg["takes"]
        if lid.startswith("HEY") and cfg["kind"] == "kokoro":
            tts_in = {"HEY_1": "Hey!!", "HEY_2": "Hey.", "HEY_3": "Heyyy!"}[lid]
        cands = []
        for t in range(ntakes):
            t0 = time.time()
            try:
                a, sr = gen(model, cfg, tts_in, instruct, t)
            except Exception as e:  # keep going on a bad take
                print(f"  {name} {lid} take {t} failed: {e}"); continue
            a = to48k(a, sr)
            sf.write(os.path.join(RAW, name, f"{lid}_t{t}.wav"), a, SR_OUT)
            a, _ = trim(a)
            raw_dur = len(a) / SR_OUT
            hey = lid.startswith("HEY")
            if not hey:
                a = squeeze_gaps(a)
            dur0 = len(a) / SR_OUT
            sped = 1.0
            if not hey and dur0 > maxd - 0.02:
                sped = min(MAX_SPEEDUP, dur0 / (maxd - 0.02))
                a = atempo(a, sped)
            dur = len(a) / SR_OUT
            hyp, lp = asr(a)
            w = (0.0 if "hey" in hyp.lower() else 1.0) if hey else wer(text, hyp)
            over = 0.0 if hey else max(0.0, dur - maxd)
            score = 10 * w + 4 * over + 1.5 * (sped - 1.0) - lp
            cands.append(dict(take=t, audio=a, dur=dur, hyp=hyp, lp=lp, wer=w, sped=sped, score=score))
            print(f"  {name} {lid} t{t}: raw {raw_dur:.2f}s -> {dur:.2f}s x{sped:.2f} wer={w:.2f} lp={lp:.2f} "
                  f"'{hyp}' ({time.time()-t0:.1f}s)")
        best = min(cands, key=lambda c: c["score"])
        a = master(best["audio"])
        f = os.path.join(OUT, name, f"{lid}.wav")
        sf.write(f, a, SR_OUT, subtype="PCM_24")
        hyp, lp = asr(a)
        hey = lid.startswith("HEY")
        report[lid] = dict(file=os.path.relpath(f, ROOT), duration_s=round(len(a) / SR_OUT, 3), text=text,
                           tts_input=tts_in, asr_text=hyp, asr_logprob=round(lp, 3), take=best["take"],
                           wer=round(best["wer"] if hey else wer(text, hyp), 3),
                           max_s=None if hey else maxd, speedup=round(best["sped"], 3),
                           within_limit=hey or len(a) / SR_OUT <= maxd + 1e-3)
        print(f"==> {name} {lid}: take {best['take']} {report[lid]['duration_s']}s x{best['sped']:.2f} '{hyp}'")
    with open(os.path.join(OUT, name, "report.json"), "w") as fh:
        json.dump(report, fh, indent=2)
    del model

if __name__ == "__main__":
    # args: voice  or  voice:L03,L06  (re-take only those lines, 10 takes, speed-up cap 1.2x)
    for arg in (sys.argv[1:] or list(VOICES)):
        if ":" in arg:
            v, ls = arg.split(":")
            run_voice(v, only=ls.split(","), takes=10)
        else:
            run_voice(arg)
