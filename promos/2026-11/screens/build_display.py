"""Render the MPC Sample's own LCD, one PNG per video frame, driven by music/out/events.json.

The screen is 320×240 on the device; we draw at 800×600 so close-ups stay crisp.
Run: .venv/bin/python -I screens/build_display.py [--frames a-b]
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
EV = json.load(open(ROOT / "music/out/events.json"))
FPS = EV["fps"]
NF = int(EV["duration"] * FPS)
OUT = ROOT / "screens/display"
OUT.mkdir(parents=True, exist_ok=True)
W, H = 800, 600
F = ROOT / "fonts"


def font(name, size):
    for cand in (F / name, *F.rglob(name)):
        if Path(cand).exists():
            return ImageFont.truetype(str(cand), size)
    raise FileNotFoundError(name)


MONO = lambda s: font("JetBrainsMono-Bold.ttf", s)
MONOR = lambda s: font("JetBrainsMono-Medium.ttf", s)
DISP = lambda s: font("ChakraPetch-Bold.ttf", s)

AMBER = (255, 176, 0)
RED = (228, 0, 43)
RED2 = (255, 42, 79)
INK = (236, 233, 228)
DIM = (120, 118, 112)
GREEN = (57, 224, 138)
BLUE = (79, 179, 255)
BG = (6, 6, 8)

SEC = EV["sections"]
events = EV["events"]
pads = [e for e in events if e["kind"] == "pad"] + [dict(e, kind="pad", vel=e.get("intensity", 0.6)) for e in events if e["kind"] == "light"]
ui = [e for e in events if e["kind"] == "ui"]
knobs = [e for e in events if e["kind"] in ("knob", "encoder")]
mutes = [e for e in events if e["kind"] == "mute"]


def section_at(t):
    for s in SEC:
        if s["t0"] <= t < s["t1"]:
            return s
    return SEC[-1]


def last_ui(t):
    cur = None
    for e in ui:
        if e["t"] <= t:
            cur = e
    return cur


def pad_levels(t):
    lv = np.zeros(16)
    colr = [(60, 60, 70)] * 16
    for e in pads:
        dt = t - e["t"]
        if 0 <= dt < 0.6:
            v = e.get("vel", 0.7) * math.exp(-dt / 0.16)
            i = e["pad"] - 1
            if v > lv[i]:
                lv[i] = v
                colr[i] = tuple(int(255 * c) for c in e.get("color", (1, 0.7, 0)))
    return lv, colr


# waveform of the actual kick for the Sample page
_kick = None
try:
    import glob
    k = sorted(glob.glob(str(Path.home() / "Library/CloudStorage/GoogleDrive-*/My Drive/Matiere_Drum_Lab/Run_2026-10-28_0902/MPC_Kit/Kick/BoomBap_90_Kick_03.wav")))
    if k:
        x, sr = sf.read(k[0], always_2d=True)
        _kick = x.mean(1)
except Exception:
    pass


def draw_status(d, t, title, right=None):
    s = section_at(t)
    d.rectangle([0, 0, W, 44], fill=(18, 18, 22))
    d.text((16, 8), title, font=MONO(24), fill=INK)
    bpm = right or f"{s['bpm']:.1f} BPM"
    d.text((W - 16, 8), bpm, font=MONO(24), fill=AMBER, anchor="ra")
    # battery
    d.rectangle([W - 210, 14, W - 176, 30], outline=(150, 150, 150), width=2)
    d.rectangle([W - 207, 17, W - 186, 27], fill=GREEN)


def tabs(d, labels, active=0, y=52):
    w = W // len(labels)
    for i, lab in enumerate(labels):
        x0 = i * w + 10
        if i == active:
            d.rectangle([x0, y, x0 + w - 20, y + 36], fill=(236, 233, 228))
            d.text((x0 + (w - 20) / 2, y + 18), lab, font=MONO(22), fill=(0, 0, 0), anchor="mm")
        else:
            d.text((x0 + (w - 20) / 2, y + 18), lab, font=MONO(22), fill=(190, 190, 190), anchor="mm")


def pad_grid(d, t, x0, y0, cell, gap, labels=None, mute_pad=None):
    lv, colr = pad_levels(t)
    for p in range(16):
        r, c = divmod(p, 4)
        x = x0 + c * (cell + gap)
        y = y0 + (3 - r) * (cell + gap)
        base = (34, 36, 44)
        v = lv[p]
        col = tuple(int(base[i] * (1 - v) + colr[p][i] * v) for i in range(3))
        if mute_pad == p + 1:
            col = RED
        d.rounded_rectangle([x, y, x + cell, y + cell], 8, fill=col, outline=(70, 72, 84), width=2)
        lab = labels[p] if labels else str(p + 1)
        d.text((x + cell / 2, y + cell / 2), lab, font=MONO(int(cell * 0.32)), fill=(0, 0, 0) if v > 0.5 else (170, 170, 170), anchor="mm")


def screen_sample(img, d, t, e):
    draw_status(d, t, "SAMPLE", "A01")
    tabs(d, ["Trim", "Tune", "Filter"], 0)
    d.text((18, 104), "A01  KICK · BoomBap 90", font=MONO(24), fill=AMBER)
    y0, hh = 300, 120
    if _kick is not None:
        n = len(_kick)
        xs = np.linspace(0, n - 1, W - 40).astype(int)
        env = np.abs(_kick)
        env = np.maximum.reduceat(env, np.linspace(0, n - 1, W - 40, dtype=int))
        env = env / (env.max() + 1e-9)
        for i, a in enumerate(env):
            h = max(2, a * hh)
            d.line([(20 + i, y0 - h), (20 + i, y0 + h)], fill=AMBER)
    d.line([(60, 160), (60, 440)], fill=(255, 255, 255), width=2)
    d.line([(W - 80, 160), (W - 80, 440)], fill=(255, 255, 255), width=2)
    hit_t = SEC[1]["t0"]
    if t >= hit_t:
        u = min(1, (t - hit_t) / 0.5)
        x = 60 + u * (W - 140)
        d.line([(x, 150), (x, 450)], fill=RED2, width=4)
    for i, (lab, c) in enumerate([("Start", INK), ("End", INK), ("Loop", BLUE)]):
        d.text((30 + i * 260, 520), lab, font=MONO(22), fill=c)
        d.rectangle([30 + i * 260, 556, 230 + i * 260, 562], fill=(80, 80, 80))
    d.rectangle([290, 556, 420, 562], fill=INK)


def screen_seq(img, d, t, e):
    s = section_at(t)
    draw_status(d, t, e["value"].split("·")[0].strip())
    beat = 60 / s["bpm"]
    el = max(0, t - s["t0"])
    bar = int(el / (4 * beat)) + 1
    bt = int(el / beat) % 4 + 1
    tick = int((el / beat % 1) * 96)
    d.text((W / 2, 92), f"{bar:03d}.{bt:02d}.{tick:02d}", font=MONO(54), fill=INK, anchor="mt")
    # 16-step lane
    step = int(el / (beat / 4)) % 16
    for i in range(16):
        x = 24 + i * 47
        on = i == step
        d.rectangle([x, 170, x + 38, 196], fill=AMBER if on else (40, 40, 48))
    pad_grid(d, t, 210, 220, 80, 12)


def screen_screenshot(img, d, t, e):
    # draw the seq page underneath, then flash + toast
    prev = [u for u in ui if u["screen"] == "seq" and u["t"] <= t]
    if prev:
        screen_seq(img, d, t, prev[-1])
    dt = t - e["t"]
    if dt < 0.18:
        a = int(255 * (1 - dt / 0.18))
        img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, a)))
    d2 = ImageDraw.Draw(img)
    y = 600 - min(1, dt / 0.12) * 150
    d2.rounded_rectangle([40, y, W - 40, y + 120], 12, fill=(20, 20, 24), outline=GREEN, width=3)
    d2.text((70, y + 22), "SCREENSHOT SAVED", font=MONO(30), fill=GREEN)
    d2.text((70, y + 70), "Screenshots/MPC_0001.png", font=MONOR(24), fill=INK)


def screen_flatten(img, d, t, e):
    draw_status(d, t, "SAMPLE", "A01")
    tabs(d, ["Trim", "Tune", "Filter"], 0)
    dt = t - e["t"]
    d.rounded_rectangle([60, 130, W - 60, 470], 14, fill=(22, 22, 28), outline=AMBER, width=3)
    d.text((W / 2, 170), "FLATTEN PAD", font=DISP(48), fill=INK, anchor="mt")
    d.text((W / 2, 240), "KNOB FX → SAMPLE A01", font=MONO(26), fill=AMBER, anchor="mt")
    u = min(1, dt / 0.45)
    d.rectangle([110, 320, W - 110, 350], outline=(120, 120, 120), width=2)
    d.rectangle([114, 324, 114 + (W - 228) * u, 346], fill=AMBER)
    if u >= 1:
        d.text((W / 2, 390), "DONE · STACK ANOTHER FX", font=MONO(26), fill=GREEN, anchor="mt")


def knob_value(name, t, default=0.0):
    v = default
    for e in knobs:
        if e["name"] != name:
            continue
        if t >= e["t0"]:
            u = min(1, (t - e["t0"]) / max(1e-3, e["t1"] - e["t0"]))
            u = 0.5 - 0.5 * math.cos(math.pi * u)
            v = e["deg_from"] + (e["deg_to"] - e["deg_from"]) * u
    return v


def screen_knobfx(img, d, t, e):
    draw_status(d, t, "KNOB FX", "FX 2/2")
    d.text((24, 64), "TAPE DELAY", font=DISP(54), fill=AMBER)
    d.text((24, 130), "stacked on A01 · flattened: FILTER", font=MONOR(22), fill=DIM)
    k1 = (knob_value("Knob_K1", t, -40) + 135) / 270
    vals = [("K1 FDBK", k1), ("K2 TIME", 0.5), ("K3 MIX", 0.42)]
    for i, (lab, v) in enumerate(vals):
        y = 210 + i * 110
        d.text((24, y), lab, font=MONO(28), fill=INK)
        d.rectangle([250, y + 4, W - 40, y + 36], outline=(90, 90, 90), width=2)
        d.rectangle([254, y + 8, 254 + (W - 298) * v, y + 32], fill=RED2 if i == 0 else (180, 180, 180))
        d.text((W - 40, y + 44), f"{int(v * 100):3d}%", font=MONO(22), fill=DIM, anchor="ra")


PERSIAN_LBL = ["B", "Db", "E", "F", "Gb", "A", "Bb", "B", "Db", "E", "F", "Gb", "A", "Bb", "B", "Db"]


def screen_scales(img, d, t, e):
    draw_status(d, t, "16 LEVELS", "TUNE")
    sc = [u for u in ui if u["screen"] == "scales"]
    cur = max([u for u in sc if u["t"] <= t] or [sc[0]], key=lambda u: u["t"])
    idx = cur.get("index", 0)
    dt = t - cur["t"]
    off = max(0, 1 - dt / 0.12) * 60
    names = [u["value"] for u in sc]
    d.text((W / 2, 70), "SCALE", font=MONO(24), fill=DIM, anchor="mt")
    for k in (-1, 1):
        j = idx + k
        if 0 <= j < len(names):
            d.text((W / 2, 250 + k * 110 + off), names[j], font=DISP(44), fill=(80, 80, 88), anchor="mm")
    d.text((W / 2, 250 + off), names[idx], font=DISP(86), fill=AMBER if names[idx] != "PERSIAN" else RED2, anchor="mm")
    d.text((W / 2, 470), f"{idx + 1 + (14 if names[idx] == 'PERSIAN' else 0)}/19 · ROOT F · PAD 4", font=MONO(24), fill=INK, anchor="mm")


def screen_sixteen(img, d, t, e):
    # after the scale is picked: show the 4x4 note map lighting up with the melody
    if t < [u for u in ui if u["screen"] == "scales"][-1]["t"] + 0.5:
        return screen_scales(img, d, t, e)
    draw_status(d, t, "16 LEVELS", "PERSIAN")
    pad_grid(d, t, 200, 60, 92, 10, labels=PERSIAN_LBL)


BOOT = ["MPC OS 1.4.0.8", "SampQOL OS", "Melodee", "RHYTHMER OS", "MPC 600 S", "MPCTRACKER", "DOOM"]


def screen_boot(img, d, t, e):
    d.rectangle([0, 0, W, H], fill=(2, 8, 4))
    s = SEC[4]
    el = t - s["t0"]
    d.text((24, 18), "SAMPLEBOOT · SELECT OS", font=MONO(30), fill=GREEN)
    d.line([(24, 62), (W - 24, 62)], fill=GREEN, width=2)
    sel = min(len(BOOT) - 1, int(el / 0.2075))
    for i, nm in enumerate(BOOT):
        y = 84 + i * 66
        if i == sel:
            d.rectangle([20, y - 6, W - 20, y + 48], fill=GREEN)
            d.text((40, y), "> " + nm, font=MONO(36), fill=(0, 0, 0))
        else:
            d.text((40, y), "  " + nm, font=MONO(36), fill=(120, 220, 160))
    # glitch: horizontal slice jitter on glitch hits
    gl = [p for p in pads if p.get("sound") == "glitch" and 0 <= t - p["t"] < 0.07]
    if gl:
        arr = np.array(img)
        rng = np.random.default_rng(int(t * 1000))
        for _ in range(6):
            y0 = rng.integers(0, H - 40)
            h = rng.integers(6, 40)
            arr[y0:y0 + h] = np.roll(arr[y0:y0 + h], rng.integers(-60, 60), axis=1)
        img.paste(Image.fromarray(arr))


SDK = ["$ ssh root@mpc-sample.local", "Developer Mode (Beta): ON", "$ ls /media/sd/VST2\\ Plugins", "  tape_wobble.so  grain_cloud.so",
       "Custom Knob FX: 2 loaded [OK]", "$ _"]


def screen_sdk(img, d, t, e):
    d.rectangle([0, 0, W, H], fill=(2, 8, 4))
    el = t - e["t"]
    chars = int(el * 70)
    y = 24
    shown = 0
    for line in SDK:
        if shown >= chars:
            break
        part = line[: max(0, chars - shown)]
        d.text((22, y), part, font=MONO(30), fill=GREEN if line.startswith("$") else (170, 240, 200))
        shown += len(line)
        y += 56
    if int(t * 4) % 2 == 0:
        d.rectangle([22 + 18 * 0, y, 40, y + 34], fill=GREEN)


def screen_mute(img, d, t, e):
    draw_status(d, t, "MUTE")
    m = [x for x in mutes if x["t0"] - 0.15 <= t < x["t1"]]
    pad_grid(d, t, 210, 60, 92, 10, mute_pad=1 if m else None)
    if m:
        d.text((W / 2, 520), "PAD A01 MUTED", font=MONO(30), fill=RED2, anchor="mm")


def screen_flex(img, d, t, e):
    draw_status(d, t, "FLEX BEAT")
    st = [p for p in pads if str(p.get("sound", "")).startswith("flex") and p["t"] <= t]
    rate = st[-1]["sound"].split()[-1] if st else "—"
    d.text((W / 2, 120), "FLEX BEAT", font=DISP(70), fill=(255, 90, 31), anchor="mt")
    d.text((W / 2, 300), rate, font=DISP(150), fill=INK, anchor="mm")
    if st and t - st[-1]["t"] < 0.06:
        d.rectangle([0, 0, W, H], outline=(255, 90, 31), width=14)


def screen_stop(img, d, t, e):
    dt = t - e["t"]
    d.rectangle([0, 0, W, H], fill=BG)
    if dt < 0.6:
        d.text((W / 2, H / 2), "ALL SOUND OFF", font=DISP(70), fill=RED2, anchor="mm")


def screen_end(img, d, t, e):
    d.rectangle([0, 0, W, H], fill=BG)
    # brand mark (red rounded square, 2x2 grid, one amber)
    x0, y0, s = 330, 70, 140
    d.rounded_rectangle([x0, y0, x0 + s, y0 + s], 24, fill=RED)
    g = 16
    c = (s - 3 * g) / 2
    for i in range(4):
        r, k = divmod(i, 2)
        xx, yy = x0 + g + k * (c + g), y0 + g + r * (c + g)
        d.rounded_rectangle([xx, yy, xx + c, yy + c], 6, fill=AMBER if i == 0 else (60, 0, 12))
    d.text((W / 2, 300), "MPC//SAMPLE", font=DISP(76), fill=INK, anchor="mt")
    d.text((W / 2, 400), "SECRETS", font=DISP(76), fill=RED2, anchor="mt")
    if int(t * 2.5) % 2 == 0:
        d.text((W / 2, 530), "LINK IN BIO >", font=MONO(30), fill=AMBER, anchor="mm")


SCREENS = {"sample": screen_sample, "seq": screen_seq, "screenshot": screen_screenshot, "flatten": screen_flatten,
           "knobfx": screen_knobfx, "scales": screen_scales, "sixteen": screen_sixteen, "boot": screen_boot, "sdk": screen_sdk,
           "mute": screen_mute, "flexbeat": screen_flex, "stop": screen_stop, "endcard": screen_end}


def which(t):
    e = last_ui(t)
    # timed screens fall back to their parent page
    if e and e["screen"] == "screenshot" and t - e["t"] > 1.3:
        e = [u for u in ui if u["screen"] == "seq" and u["t"] <= t][-1]
    if e and e["screen"] == "flatten" and t - e["t"] > 1.0:
        e = None
    if e and e["screen"] == "scales":
        e = dict(e, screen="sixteen") if t >= [u for u in ui if u["screen"] == "scales"][-1]["t"] + 0.5 else e
    return e


def render(fi):
    t = fi / FPS
    img = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(img)
    e = which(t)
    if e is None:
        e = last_ui(t)
    SCREENS.get(e["screen"], screen_sample)(img, d, t, e)
    # subtle LCD texture: pixel grid
    img = img.convert("RGB")
    return img


def main():
    rng_ = range(NF)
    if "--frames" in sys.argv:
        a, b = sys.argv[sys.argv.index("--frames") + 1].split("-")
        rng_ = range(int(a), int(b) + 1)
    for fi in rng_:
        render(fi).save(OUT / f"lcd_{fi + 1:04d}.png", optimize=False, compress_level=1)
    print("wrote", len(rng_), "display frames to", OUT)


if __name__ == "__main__":
    main()
