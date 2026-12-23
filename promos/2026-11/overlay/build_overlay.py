"""On-screen text for the 30 s cut, in the MPC Sample Secrets site style (one RGBA PNG per frame).

Timing comes from music/out/events.json (sections, button presses, UI cues) and mix/vo_words.json
(when each word is spoken), so titles land on the narrator and key chips press with the fingers.
Fonts: Chakra Petch (display), JetBrains Mono (terminal / kbd), Space Grotesk (body). Palette: assets/mpc.css.

Run: .venv/bin/python -I overlay/build_overlay.py [--frames a-b] [--sheet]
"""
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
EV = json.load(open(ROOT / "music/out/events.json"))
WORDS = json.load(open(ROOT / "mix/vo_words.json"))
FPS = EV["fps"]
NF = int(EV["duration"] * FPS)
W, H = 1080, 1920
OUT = ROOT / "overlay/frames"
OUT.mkdir(parents=True, exist_ok=True)
FD = ROOT / "fonts"
SEC = {s["id"]: s for s in EV["sections"]}
EVENTS = EV["events"]

INK = (236, 233, 228)
DIM = (163, 160, 154)
FAINT = (103, 100, 95)
RED = (228, 0, 43)
RED2 = (255, 42, 79)
AMBER = (255, 176, 0)
ORANGE = (255, 90, 31)
BLUE = (31, 143, 229)
GREEN = (57, 224, 138)
VIOLET = (181, 131, 255)
PANEL = (16, 16, 20)
LINE2 = (52, 52, 63)

_fc = {}


def F(name, size):
    k = (name, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(str(FD / name), size)
    return _fc[k]


DISP = lambda s: F("ChakraPetch-Bold.ttf", s)
MONO = lambda s: F("JetBrainsMono-ExtraBold.ttf", s)
MONOB = lambda s: F("JetBrainsMono-Bold.ttf", s)
SANS = lambda s: F("SpaceGrotesk-SemiBold.ttf", s)


def word_t(line, idx, default=None):
    try:
        return WORDS[line][idx]["t0"]
    except (KeyError, IndexError):
        return default


def ev_t(kind, name=None, section=None, n=0):
    hits = [e for e in EVENTS if e["kind"] == kind and (name is None or e.get("name") == name)
            and (section is None or e.get("section") == section)]
    return hits[n] if len(hits) > n else None


def smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def ease_out(u):
    u = max(0.0, min(1.0, u))
    return 1 - (1 - u) ** 3


GLYPHS = "!<>-_\\/[]{}=+*^?#%01ABCDEFX"


def decrypt(text, p, seed):
    """Site-style data-decrypt: characters resolve left→right through random glyphs."""
    if p >= 1:
        return text
    rnd = random.Random(seed)
    out = []
    n = max(1, len(text))
    for i, ch in enumerate(text):
        th = i / n * 0.75 + rnd.random() * 0.25
        if ch == " " or p >= th:
            out.append(ch)
        elif p > th - 0.35:
            out.append(rnd.choice(GLYPHS))
        else:
            out.append(" ")
    return "".join(out)


# ----------------------------------------------------------------------------- drawing primitives
def text_img(runs, font, tracking=0):
    """runs: [(text, colour)] on one line → tight RGBA image."""
    total = 0
    for txt, _ in runs:
        total += font.getlength(txt) + tracking * len(txt)
    asc, desc = font.getmetrics()
    img = Image.new("RGBA", (int(total) + 8, asc + desc + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = 4
    for txt, col in runs:
        if tracking:
            for ch in txt:
                d.text((x, 4), ch, font=font, fill=col + (255,))
                x += font.getlength(ch) + tracking
        else:
            d.text((x, 4), txt, font=font, fill=col + (255,))
            x += font.getlength(txt)
    return img


def rgb_split(img, dx):
    if dx < 0.5:
        return img
    dx = int(dx)
    w, h = img.size
    out = Image.new("RGBA", (w + 2 * dx, h), (0, 0, 0, 0))
    a = img.getchannel("A")
    red = Image.merge("RGBA", (a.point(lambda v: v), a.point(lambda v: 0), a.point(lambda v: int(v * 0.17)), a.point(lambda v: int(v * 0.55))))
    cyan = Image.merge("RGBA", (a.point(lambda v: 0), a.point(lambda v: int(v * 0.9)), a.point(lambda v: v), a.point(lambda v: int(v * 0.45))))
    out.alpha_composite(red, (0, 0))
    out.alpha_composite(cyan, (2 * dx, 0))
    out.alpha_composite(img, (dx, 0))
    return out


def fit(img, x, margin=60):
    maxw = W - x - margin
    if img.width > maxw:
        img = img.resize((int(maxw), max(1, int(img.height * maxw / img.width))), Image.LANCZOS)
    return img


def place(canvas, img, x, y, anchor="la", scale=1.0, alpha=1.0):
    if alpha <= 0.002:
        return
    if scale != 1.0:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
    if alpha < 1.0:
        a = img.getchannel("A").point(lambda v: int(v * alpha))
        img = img.copy()
        img.putalpha(a)
    if anchor[0] == "m":
        x -= img.width / 2
    elif anchor[0] == "r":
        x -= img.width
    if anchor[1] == "m":
        y -= img.height / 2
    canvas.alpha_composite(img, (int(x), int(y)))


def glow(img, col, radius=14, strength=0.85):
    a = img.getchannel("A").filter(ImageFilter.GaussianBlur(radius))
    g = Image.new("RGBA", img.size, col + (0,))
    g.putalpha(a.point(lambda v: int(min(255, v * strength))))
    pad = radius * 2
    out = Image.new("RGBA", (img.width + 2 * pad, img.height + 2 * pad), (0, 0, 0, 0))
    out.alpha_composite(g.resize(img.size), (pad, pad))
    big = out.filter(ImageFilter.GaussianBlur(radius / 2))
    big.alpha_composite(img, (pad, pad))
    return big, pad


def chip(label, pressed=0.0, size=40, accent=RED):
    """Keyboard-chip like the site's <kbd> (dark rubber key, white legend); pressed = lit + sunk."""
    f = MONO(size)
    tw = f.getlength(label)
    w, h = int(tw + size * 1.1), int(size * 1.7)
    img = Image.new("RGBA", (w + 16, h + 22), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    sink = int(6 * pressed)
    d.rounded_rectangle([8, 14, 8 + w, 14 + h], 12, fill=(10, 10, 12, 255))  # key skirt
    base = tuple(int(a * (1 - pressed) + b * pressed) for a, b in zip((44, 46, 55), accent))
    top = tuple(int(a * (1 - pressed) + b * pressed) for a, b in zip((62, 65, 76), (255, 90, 110)))
    d.rounded_rectangle([8, 6 + sink, 8 + w, 6 + sink + h], 12, fill=base + (255,), outline=(90, 92, 104, 255), width=2)
    d.rounded_rectangle([12, 9 + sink, 4 + w, 6 + sink + h // 2], 9, fill=top + (90,))
    d.text((8 + w / 2, 6 + sink + h / 2), label, font=f, fill=(255, 255, 255, 255), anchor="mm")
    if pressed > 0.05:
        img, pad = glow(img, accent, 16, 0.9 * pressed)
    return img


def pill(runs, size=28, border=LINE2, fill=(12, 12, 15), dot=None):
    f = MONOB(size)
    body = text_img(runs, f)
    pad_x = int(size * 0.8) + (int(size * 0.9) if dot else 0)
    w, h = body.width + pad_x + int(size * 0.8), int(size * 1.85)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([1, 1, w - 2, h - 2], h // 2, fill=fill + (235,), outline=border + (255,), width=2)
    x = int(size * 0.8)
    if dot:
        r = size * 0.28
        d.ellipse([x, h / 2 - r, x + 2 * r, h / 2 + r], fill=dot + (255,))
        x += int(size * 0.9)
    img.alpha_composite(body, (x - 4, int((h - body.height) / 2)))
    return img


def brand_mark(s):
    img = Image.new("RGBA", (s + 30, s + 30), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    o = 15
    d.rounded_rectangle([o, o, o + s, o + s], int(s * 0.2), fill=RED + (255,))
    g = s * 0.16
    c = (s - 3 * g) / 2
    for i in range(4):
        r, k = divmod(i, 2)
        x, y = o + g + k * (c + g), o + g + r * (c + g)
        d.rounded_rectangle([x, y, x + c, y + c], max(2, int(s * 0.05)), fill=(AMBER if i == 0 else (90, 0, 18)) + (255,))
    img2, _ = glow(img, RED, int(s * 0.25), 0.7)
    return img2


def wordmark(size, sub=None):
    """MPC//SAMPLE wordmark like the site's top bar (// in red)."""
    img = text_img([("MPC", INK), ("//", RED2), ("SAMPLE", INK)], DISP(size), tracking=int(size * 0.06))
    if sub:
        s2 = text_img([(sub, FAINT)], MONOB(int(size * 0.36)), tracking=int(size * 0.07))
        out = Image.new("RGBA", (max(img.width, s2.width), img.height + s2.height - 6), (0, 0, 0, 0))
        out.alpha_composite(img, (0, 0))
        out.alpha_composite(s2, (4, img.height - 10))
        return out
    return img


# ----------------------------------------------------------------------------- elements (each: t -> draws on canvas)
X0 = 84
TITLE = 112
LH = 122


def title_lines(canvas, t, lines, t_in, y, size=TITLE, mode="decrypt", t_out=None, out_mode="glitch", seed=0, x=X0, dur=0.42):
    """lines: [(t_line_in, [(text, colour)])]. mode: decrypt | slam | type."""
    if t < t_in:
        return
    alpha = 1.0
    gl = 0.0
    if t_out is not None and t >= t_out:
        u = (t - t_out) / 0.12
        if u >= 1:
            return
        alpha = 1 - u
        gl = 1 - u
    for k, (tl, runs) in enumerate(lines):
        if t < tl:
            continue
        p = (t - tl) / dur
        if mode == "decrypt":
            full = "".join(r[0] for r in runs)
            dec = decrypt(full, p, seed + k * 31 + int(t * FPS) * (p < 1))
            # recolour by position
            out, i = [], 0
            for txt, col in runs:
                out.append((dec[i:i + len(txt)], col))
                i += len(txt)
            img = fit(text_img(out, DISP(size)), x)
            place(canvas, rgb_split(img, 6 * max(0, 1 - p) + 10 * gl), x, y + k * LH, alpha=alpha)
        elif mode == "slam":
            img = fit(text_img(runs, DISP(size)), x)
            u = min(1, (t - tl) / 0.16)
            sc = 1 + 0.32 * (1 - ease_out(u))
            img = rgb_split(img, 14 * (1 - u) + 10 * gl)
            place(canvas, img, x + img.width / 2 * (1 - 1 / sc) * 0, y + k * LH - (sc - 1) * 40, scale=sc, alpha=alpha * min(1, u * 3))
        elif mode == "type":
            full = "".join(r[0] for r in runs)
            nch = int((t - tl) * 26)
            out, i = [], 0
            for txt, col in runs:
                seg = txt[: max(0, nch - i)]
                out.append((seg, col))
                i += len(txt)
            cursor = nch < len(full) or int(t * 3) % 2 == 0
            img = fit(text_img(out + ([("_", GREEN)] if cursor else []), MONO(size)), x)
            place(canvas, rgb_split(img, 10 * gl), x, y + k * LH, alpha=alpha)


def kicker(canvas, t, text, t_in, t_out, y=300, col=RED2, x=X0, size=30):
    if t < t_in or t >= t_out + 0.1:
        return
    p = (t - t_in) / 0.35
    a = 1.0 if t < t_out else 1 - (t - t_out) / 0.1
    img = text_img([(decrypt(text, p, 7 + int(t * FPS) * (p < 1)), col)], MONOB(size), tracking=int(size * 0.18))
    place(canvas, img, x, y, alpha=a)


def chips_row(canvas, t, items, y, x=X0, t_out=None, size=44):
    """items: [(t_show, label | op-string, press_event or None)]; ops are '+', '=', '→' text joints."""
    if t_out is not None and t >= t_out + 0.12:
        return
    a = 1.0 if t_out is None or t < t_out else 1 - (t - t_out) / 0.12
    cx = x
    for ts, label, pe, kind in items:
        if t < ts:
            break
        u = min(1, (t - ts) / 0.12)
        if kind == "op":
            img = text_img([(label, DIM)], DISP(size + 8))
            place(canvas, img, cx, y + 8, alpha=a * u)
            cx += img.width + 10
            continue
        if kind == "word":
            img = text_img([(label, AMBER)], DISP(int(size * 1.35)))
            img, pad = glow(img, AMBER, 12, 0.55)
            place(canvas, rgb_split(img, 8 * (1 - u)), cx - pad, y - 12 - pad, alpha=a * u)
            cx += img.width - 2 * pad + 16
            continue
        pressed = 0.0
        if pe:
            for e in pe:
                hold = e.get("hold", 0.1)
                if e["t"] - 0.04 <= t <= e["t"] + hold + 0.08:
                    pressed = max(pressed, 1.0 if t <= e["t"] + hold else 1 - (t - e["t"] - hold) / 0.08)
        img = chip(label, pressed, size, accent=RED if kind == "chip" else (31, 143, 229))
        place(canvas, img, cx, y - 6 * (1 - u), alpha=a * u)
        cx += img.width + 4


def genre_tag(canvas, t):
    if not (SEC["S1"]["t0"] <= t < SEC["S7"]["t0"]):
        return
    s = [x for x in EV["sections"] if x["t0"] <= t < x["t1"]][0]
    col = tuple(int(255 * c) for c in s["color"])
    bpm = f"{s['bpm']:.0f}" if abs(s["bpm"] - round(s["bpm"])) < 0.01 else f"{s['bpm']:.1f}"
    label = s["name"] if s["id"] != "S3" else "AMBIENT"
    p = (t - s["t0"]) / 0.3
    txt = decrypt(f"{label} · {bpm} BPM", p, 99 + int(t * FPS) * (p < 1))
    img = pill([(txt, INK)], 26, border=col, dot=col)
    place(canvas, rgb_split(img, 8 * max(0, 1 - p * 2)), W - X0, 158, anchor="ra")


def brand_bug(canvas, t):
    if not (SEC["S1"]["t0"] <= t < SEC["S7"]["t0"]):
        return
    a = smooth((t - SEC["S1"]["t0"]) / 0.25)
    m = brand_mark(46)
    place(canvas, m, X0 - 15, 150, alpha=a)
    wm = wordmark(34, "SECRETS · FW 1.4")
    place(canvas, wm, X0 + 58, 156, alpha=a)


def screenshot_window(canvas, t, t_shot):
    if not (t_shot <= t < t_shot + 1.35):
        return
    lcd = Image.open(ROOT / f"screens/display/lcd_{int(round((t_shot - 0.04) * FPS)) + 1:04d}.png").convert("RGBA")
    lw = 760
    lcd = lcd.resize((lw, int(lw * lcd.height / lcd.width)), Image.LANCZOS)
    head = 58
    win = Image.new("RGBA", (lw + 24, lcd.height + head + 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(win)
    d.rounded_rectangle([0, 0, win.width - 1, win.height - 1], 18, fill=PANEL + (250,), outline=GREEN + (255,), width=3)
    for i, c in enumerate((RED2, AMBER, GREEN)):
        d.ellipse([22 + i * 30, 20, 40 + i * 30, 38], fill=c + (255,))
    d.text((122, 29), "Screenshots/MPC_0001.png", font=MONOB(26), fill=INK + (255,), anchor="lm")
    win.alpha_composite(lcd, (12, head + 10))
    u = (t - t_shot) / 0.14
    sc = 0.82 + 0.18 * ease_out(u)
    out_u = smooth((t - (t_shot + 1.12)) / 0.22)
    gimg, pad = glow(win, GREEN, 18, 0.5)
    place(canvas, gimg, W / 2, 1080 + 220 * out_u, anchor="mm", scale=sc, alpha=min(1, u * 2) * (1 - out_u))


def counter(canvas, t, t0, y):
    if t < t0:
        return
    u = ease_out((t - t0) / 0.55)
    n = int(round(128 * u))
    img = text_img([(f"{n:03d}" if u < 1 else "128", AMBER), (" COMBOS.", INK)], DISP(TITLE + 10))
    gl, pad = glow(img, AMBER, 14, 0.4)
    place(canvas, rgb_split(gl, 8 * (1 - u)), X0 - pad, y - pad)


def updated_note(canvas, t, t0, y):
    if t < t0:
        return
    u = smooth((t - t0) / 0.25)
    f = MONOB(27)
    lines = [[("UPDATED ", DIM), ("2026-11-29", GREEN)], [("firmware 1.4, the mod wave", INK)], [("& featured videos", INK)]]
    imgs = [text_img(r, f) for r in lines]
    w = max(i.width for i in imgs) + 70
    h = sum(i.height for i in imgs) + 44
    box = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(box)
    # dashed border like the site's update note
    for x in range(10, w - 10, 18):
        d.line([(x, 2), (x + 9, 2)], fill=LINE2 + (255,), width=3)
        d.line([(x, h - 3), (x + 9, h - 3)], fill=LINE2 + (255,), width=3)
    for yy in range(10, h - 10, 18):
        d.line([(2, yy), (2, yy + 9)], fill=LINE2 + (255,), width=3)
        d.line([(w - 3, yy), (w - 3, yy + 9)], fill=LINE2 + (255,), width=3)
    d.rectangle([20, 26, 26, 26 + imgs[0].height - 14], fill=GREEN + (255,))
    yy = 20
    for im in imgs:
        box.alpha_composite(im, (40, yy))
        yy += im.height
    bg = Image.new("RGBA", box.size, (9, 9, 11, 220))
    bg.alpha_composite(box)
    place(canvas, bg, X0, y + 20 * (1 - u), alpha=u)


def url_line(canvas, t, t0, y, size=34, x=None, anchor="la"):
    if t < t0:
        return
    p = (t - t0) / 0.5
    txt = decrypt("c1t1zen1.github.io/MPC-Sample-Secrets", p, 5 + int(t * FPS) * (p < 1))
    img = text_img([(txt, AMBER)], MONOB(size))
    place(canvas, img, X0 if x is None else x, y, anchor=anchor)


def link_in_bio(canvas, t, t0, y):
    if t < t0:
        return
    u = ease_out((t - t0) / 0.2)
    blink = 0.75 + 0.25 * (math.sin(t * 9) > 0)
    f = DISP(64)
    lab = text_img([("LINK IN BIO", (10, 10, 12))], f)
    w, h = lab.width + 150, lab.height + 46
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=AMBER + (255,))
    img.alpha_composite(lab, (44, 20))
    ax = w - 76
    d.polygon([(ax, h / 2 - 18), (ax + 30, h / 2), (ax, h / 2 + 18)], fill=(10, 10, 12, 255))
    g, pad = glow(img, AMBER, 22, 0.7 * blink)
    place(canvas, g, W / 2, y, anchor="mm", scale=0.9 + 0.1 * u, alpha=u)


def end_card(canvas, t):
    s7 = SEC["S7"]["t0"]
    t0 = s7 + 0.3
    if t < t0:
        return
    u = ease_out((t - t0) / 0.35)
    place(canvas, brand_mark(150), W / 2, 400, anchor="mm", scale=0.7 + 0.3 * u, alpha=u)
    p = (t - t0 - 0.1) / 0.45
    a = text_img([(decrypt("MPC//SAMPLE", p, 3 + int(t * FPS) * (p < 1)), INK)], DISP(124))
    # recolour // in red once resolved
    if p >= 1:
        a = text_img([("MPC", INK), ("//", RED2), ("SAMPLE", INK)], DISP(124))
    place(canvas, rgb_split(a, 10 * max(0, 1 - p)), W / 2, 590, anchor="mm")
    p2 = (t - t0 - 0.25) / 0.45
    b = text_img([(decrypt("SECRETS", p2, 4 + int(t * FPS) * (p2 < 1)), RED2)], DISP(150))
    bg, pad = glow(b, RED, 20, 0.6)
    place(canvas, rgb_split(bg, 12 * max(0, 1 - p2)), W / 2, 730, anchor="mm")
    p3 = (t - t0 - 0.5) / 0.5
    c = text_img([(decrypt("THE LIVING MANUAL · UPDATED MONTHLY", p3, 9 + int(t * FPS) * (p3 < 1)), DIM)], MONOB(30), tracking=3)
    place(canvas, c, W / 2, 850, anchor="mm")
    link_in_bio(canvas, t, word_t("L09", 0, 27.8), 1330)
    url_line(canvas, t, word_t("L09", 0, 27.8) + 0.2, 1430, 32, x=W / 2, anchor="ma")
    # "hey" pulse
    hey = EV["hey_t"]
    if hey <= t < hey + 0.35:
        k = 1 - (t - hey) / 0.35
        fr_ = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dd = ImageDraw.Draw(fr_)
        dd.rectangle([10, 10, W - 11, H - 11], outline=RED2 + (int(255 * k),), width=int(18 * k) + 2)
        canvas.alpha_composite(fr_)


# ----------------------------------------------------------------------------- the cue sheet
S = SEC
T_HIT = S["S1"]["t0"]
STOP1 = ev_t("button", "Btn_STOP", "S1")
ERASE = ev_t("button", "Btn_ERASE", "S1")
SHIFT2 = ev_t("button", "Btn_SHIFT", "S2")
B3 = ev_t("button", "Btn_B3", "S2")
LEV16 = ev_t("button", "Btn_16LEVELS", "S3")
ENC = ev_t("encoder")
MUTE = ev_t("button", "Btn_MUTE", "S6")
SHIFT6 = ev_t("button", "Btn_SHIFT", "S6")
PADFX = ev_t("button", "Btn_PADFX", "S6")
STOPS6 = [e for e in EVENTS if e["kind"] == "button" and e["name"] == "Btn_STOP" and e["section"] == "S6"]
T_SHOT = ev_t("ui", None, "S1", 1)["t"] if ev_t("ui", None, "S1", 1) else 5.83
SCALES = [e for e in EVENTS if e["kind"] == "ui" and e.get("screen") == "scales"]
T_OFF = [e["t"] for e in EVENTS if e["kind"] == "alloff"][0]
K1 = ev_t("knob", "Knob_K1")


def draw(t):
    c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # S0 — hook
    kicker(c, t, "// CLASSIFIED · LIVING RECORD", 0.08, T_HIT - 0.02, y=330)
    title_lines(c, t, [(word_t("L01", 0, 0.22), [("THIS $399 BOX", INK)]),
                       (word_t("L01", 2, 0.58), [("HAS ", INK), ("SECRETS.", RED2)])], 0.2, 386, t_out=T_HIT - 0.02, seed=1)
    # S1a — Akai opened the door (slam on the words)
    kicker(c, t, "// FIRMWARE 1.4 IS OUT", T_HIT, word_t("L03", 0, 4.4) - 0.1, y=330, col=AMBER)
    title_lines(c, t, [(word_t("L02", 1, 2.18), [("AKAI JUST", INK)]),
                       (word_t("L02", 3, 3.04), [("OPENED ", INK), ("THE DOOR.", AMBER)])], word_t("L02", 1, 2.18), 386,
                mode="slam", t_out=word_t("L03", 0, 4.4) - 0.1)
    # S1b — STOP + ERASE = SCREENSHOT
    kicker(c, t, "NEW IN FIRMWARE 1.4", word_t("L03", 0, 4.4), S["S1"]["t1"] - 0.05, y=330, col=RED2)
    chips_row(c, t, [(word_t("L03", 4, 5.28), "STOP", [STOP1], "chip"), (word_t("L03", 5, 5.56), "+", None, "op"),
                     (word_t("L03", 6, 5.78) - 0.05, "ERASE", [ERASE], "chip"), (word_t("L03", 7, 6.4), "=", None, "op"),
                     (word_t("L03", 7, 6.4) + 0.05, "SCREENSHOT", None, "word")], 392, t_out=S["S1"]["t1"] - 0.05, size=46)
    screenshot_window(c, t, T_SHOT)
    # S2 — SHIFT + B3 flatten
    kicker(c, t, "// NEW IN 1.4 · FLATTEN PAD", S["S2"]["t0"], S["S2"]["t1"] - 0.05, y=330, col=VIOLET)
    chips_row(c, t, [(S["S2"]["t0"] + 0.04, "SHIFT", [SHIFT2], "chip"), (word_t("L04", 1, 7.44), "+", None, "op"),
                     (word_t("L04", 2, 7.68) - 0.08, "B3", [B3], "chip")], 392, t_out=S["S2"]["t1"] - 0.05)
    title_lines(c, t, [(word_t("L04", 3, 8.04), [("FLATTEN AN FX,", INK)]),
                       (word_t("L04", 9, 9.46), [("STACK ", INK), ("ANOTHER.", VIOLET)])], word_t("L04", 3, 8.04), 520,
                t_out=S["S2"]["t1"] - 0.05, seed=3, size=104)
    if K1 and K1["t0"] - 0.1 <= t < S["S2"]["t1"] - 0.05:
        u = smooth((t - K1["t0"]) / (K1["t1"] - K1["t0"]))
        img = pill([("K1 · TAPE DELAY FEEDBACK ", INK), (f"{int(40 + 50 * u):02d}%", AMBER)], 28, border=VIOLET, dot=VIOLET)
        place(c, img, X0, 1400)
    # S3 — 16 LEVELS, 19 scales
    kicker(c, t, "// 16 LEVELS · TUNE", S["S3"]["t0"], S["S3"]["t1"] - 0.05, y=330, col=BLUE)
    chips_row(c, t, [(word_t("L05", 0, 10.4), "HOLD 16 LEVELS", [LEV16], "chip2"), (word_t("L05", 3, 11.24), "+", None, "op"),
                     (word_t("L05", 4, 11.44), "TURN", [dict(t=ENC["t0"], hold=ENC["t1"] - ENC["t0"])] if ENC else None, "chip2")],
              392, t_out=S["S3"]["t1"] - 0.05, size=40)
    title_lines(c, t, [(word_t("L05", 5, 11.82), [("19 SCALES.", INK)])], word_t("L05", 5, 11.82), 520, mode="slam",
                t_out=S["S3"]["t1"] - 0.05, size=124)
    title_lines(c, t, [(word_t("L05", 7, 12.78), [("NOW YOU'RE ", INK), ("IN KEY.", BLUE)])], word_t("L05", 7, 12.78), 660,
                t_out=S["S3"]["t1"] - 0.05, seed=5, size=92)
    if SCALES and SCALES[0]["t"] - 0.05 <= t < S["S3"]["t1"] - 0.05:
        cur = [e for e in SCALES if e["t"] <= t]
        nm = cur[-1]["value"] if cur else SCALES[0]["value"]
        col = RED2 if nm == "PERSIAN" else AMBER
        img = pill([("SCALE  ", DIM), (nm, col), ("  ROOT F · PAD 4", DIM)], 30, border=BLUE, dot=col)
        place(c, img, X0, 1400)
    # S4 — the underground (terminal)
    kicker(c, t, "// THE UNDERGROUND · PAGE 04", S["S4"]["t0"], S["S4"]["t1"] - 0.05, y=330, col=GREEN)
    title_lines(c, t, [(word_t("L06", 0, 13.62), [("> CUSTOM OSes", INK)])], word_t("L06", 0, 13.62), 392, mode="type",
                size=76, t_out=S["S4"]["t1"] - 0.05)
    title_lines(c, t, [(word_t("L06", 3, 14.78), [("> DOOM.", RED2)])], word_t("L06", 3, 14.78), 392 + 110, mode="slam",
                size=104, t_out=S["S4"]["t1"] - 0.05, x=X0)
    title_lines(c, t, [(word_t("L06", 5, 15.36), [("> AKAI'S OWN ", INK), ("SDK.", GREEN)])], word_t("L06", 5, 15.36), 392 + 250,
                mode="type", size=76, t_out=S["S4"]["t1"] - 0.05)
    # S5 — the living manual
    t5 = word_t("L07", 3, 18.14)
    if t5 - 0.05 <= t < S["S5"]["t1"] - 0.05:
        a = smooth((t - t5) / 0.2)
        place(c, brand_mark(64), X0 - 15, 312, alpha=a)
        lk = fit(text_img([("MPC", INK), ("//", RED2), ("SAMPLE ", INK), ("SECRETS", RED2)], DISP(66)), X0 + 80)
        place(c, rgb_split(lk, 10 * (1 - a)), X0 + 80, 318, alpha=a)
    title_lines(c, t, [(word_t("L07", 6, 19.6), [("THE LIVING", INK)]), (word_t("L07", 8, 20.0), [("MANUAL.", RED2)])],
                word_t("L07", 6, 19.6), 470, t_out=S["S5"]["t1"] - 0.05, seed=9)
    title_lines(c, t, [(word_t("L07", 9, 20.66), [("UPDATED MONTHLY.", AMBER)])], word_t("L07", 9, 20.66), 470 + 2 * LH,
                mode="slam", size=88, t_out=S["S5"]["t1"] - 0.05)
    if t < S["S5"]["t1"] - 0.05:
        updated_note(c, t, word_t("L07", 11, 21.3), 1180)
        url_line(c, t, word_t("L07", 11, 21.3) + 0.35, 1440)
    # S6 — 128 combos + live chips
    if S["S6"]["t0"] <= t < T_OFF:
        counter(c, t, word_t("L08", 0, 23.62), 386)
        title_lines(c, t, [(word_t("L08", 2, 25.26), [("EVERY ONE ", INK), ("SOURCED.", RED2)])], word_t("L08", 2, 25.26), 520,
                    seed=11, size=96)
        items = [(MUTE["t"] - 0.05, "MUTE", [MUTE], "chip2"), (SHIFT6["t"] - 0.05, "SHIFT", [SHIFT6], "chip"),
                 (PADFX["t"] - 0.03, "+", None, "op"), (PADFX["t"] - 0.03, "PAD FX", [PADFX], "chip"),
                 (STOPS6[0]["t"] - 0.05, "STOP", [STOPS6[0]], "chip"), (STOPS6[1]["t"] - 0.05, "STOP", [STOPS6[1]], "chip")]
        chips_row(c, t, items, 1380, size=36)
        if t >= PADFX["t"]:
            img = text_img([("FLEX BEAT", ORANGE)], MONOB(26), tracking=4)
            place(c, img, X0 + 300, 1460)
    if T_OFF <= t < T_OFF + 0.4:
        k = 1 - (t - T_OFF) / 0.4
        img = text_img([("ALL SOUND OFF", RED2)], MONOB(40), tracking=8)
        place(c, rgb_split(img, 12 * k), W / 2, 960, anchor="mm", alpha=k)
    # S7 — end card
    end_card(c, t)
    # HUD
    brand_bug(c, t)
    genre_tag(c, t)
    return c


def post(c, t):
    """Legibility shadow under everything + glitch slices on section changes / glitch hits."""
    a = c.getchannel("A").filter(ImageFilter.GaussianBlur(9))
    sh = Image.new("RGBA", c.size, (0, 0, 0, 0))
    sh.putalpha(a.point(lambda v: int(v * 0.62)))
    out = Image.new("RGBA", c.size, (0, 0, 0, 0))
    out.alpha_composite(sh, (0, 6))
    out.alpha_composite(c)
    boundaries = [s["t0"] for s in EV["sections"]] + [T_OFF]
    glitchy = any(0 <= t - b < 0.08 for b in boundaries) or any(
        e["kind"] == "pad" and e.get("sound") == "glitch" and 0 <= t - e["t"] < 0.04 for e in EVENTS)
    if glitchy:
        arr = np.array(out)
        rng = np.random.default_rng(int(t * 1000))
        for _ in range(7):
            y0 = int(rng.integers(0, H - 60))
            h = int(rng.integers(8, 60))
            arr[y0:y0 + h] = np.roll(arr[y0:y0 + h], int(rng.integers(-50, 50)), axis=1)
        out = Image.fromarray(arr)
    return out


def main():
    rng_ = range(NF)
    if "--frames" in sys.argv:
        a, b = sys.argv[sys.argv.index("--frames") + 1].split("-")
        rng_ = range(int(a) - 1, int(b))
    for fi in rng_:
        t = fi / FPS
        post(draw(t), t).save(OUT / f"ov_{fi + 1:04d}.png", compress_level=1)
    print("wrote", len(rng_), "overlay frames")
    if "--sheet" in sys.argv:
        picks = [20, 50, 75, 110, 180, 200, 240, 290, 345, 380, 430, 470, 600, 680, 760, 815, 850, 890]
        ims = []
        for f in picks:
            p = OUT / f"ov_{f:04d}.png"
            if p.exists():
                bg = Image.new("RGBA", (W, H), (60, 70, 80, 255))
                bg.alpha_composite(Image.open(p))
                ims.append(bg.convert("RGB").resize((216, 384)))
        sheet = Image.new("RGB", (226 * 9, 394 * 2), (20, 20, 20))
        for i, im in enumerate(ims):
            sheet.paste(im, ((i % 9) * 226, (i // 9) * 394))
        sheet.save(ROOT / "overlay/_sheet.jpg", quality=88)


if __name__ == "__main__":
    main()
