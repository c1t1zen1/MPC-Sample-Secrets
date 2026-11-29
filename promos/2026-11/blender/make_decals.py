"""Paint the MPC Sample panel skins with Pillow.

Run: .venv/bin/python -I blender/make_decals.py   (from promos/2026-11/)
Outputs (blender/tex/): top_decal.png, front_decal.png, rear_decal.png, display_placeholder.png
The top decal is a full-colour top-down skin (panel print + button caps with legends); the
Blender shaders project it from above in MPC_Root space.
"""
import math
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mpc_layout as L  # noqa: E402

FONTS = os.path.join(HERE, "..", "fonts")
TEX = os.path.join(HERE, "tex")
os.makedirs(TEX, exist_ok=True)
PXMM = 20  # pixels per millimetre
TW, TH = int(round(L.W * 1000 * PXMM)), int(round(L.D * 1000 * PXMM))
UPX = (L.SX * 1000 * PXMM + L.SY * 1000 * PXMM) / 2  # px per panel unit (avg)

GREY = (217, 214, 208)
BLACKP = (11, 11, 13)
WELL = (14, 18, 30)
DARKTXT = (38, 38, 42)
LIGHTTXT = (238, 238, 238)
RED = (215, 25, 32)
CAP = {"dark": (58, 60, 65), "orange": (238, 92, 38), "blue": (58, 146, 218), "fn": (58, 61, 68)}


def F(name, size_units):
    files = {"sg": "SpaceGrotesk-Bold.ttf", "sgs": "SpaceGrotesk-SemiBold.ttf", "cp": "ChakraPetch-Bold.ttf",
             "jb": "JetBrainsMono-Bold.ttf"}
    if name in ("georgia", "georgiai"):
        path = "/System/Library/Fonts/Supplemental/" + ("Georgia Bold.ttf" if name == "georgia" else "Georgia Italic.ttf")
    else:
        path = os.path.join(FONTS, files[name])
    return ImageFont.truetype(path, max(6, int(round(size_units * UPX))))


def P(u, v):
    return ((u - L.U0) * L.SX * 1000 * PXMM, (v - L.V0) * L.SY * 1000 * PXMM)


def R(u0, v0, u1, v1):
    a, b = P(u0, v0)
    c, d = P(u1, v1)
    return [a, b, c, d]


def text(d, u, v, s, font, fill, anchor="ms", stroke=0, stroke_fill=None):
    d.text(P(u, v), s, font=font, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=stroke_fill)


def lines_text(d, cx, cy, label, font, fill, lh=10.5):
    parts = label.split("|")
    for i, ln in enumerate(parts):
        y = cy + (i - (len(parts) - 1) / 2) * lh
        text(d, cx, y, ln, font, fill, anchor="mm")


def outline_word(size_px, s, font_path, stroke_px, colour, stretch=1.18, bg=None):
    """Hollow (outline-only) word, horizontally stretched; returns RGBA image."""
    f = ImageFont.truetype(font_path, size_px)
    bbox = f.getbbox(s, stroke_width=stroke_px)
    w, h = bbox[2] - bbox[0] + 4 * stroke_px, bbox[3] - bbox[1] + 4 * stroke_px
    stroke_img = Image.new("L", (w, h), 0)
    ImageDraw.Draw(stroke_img).text((-bbox[0] + 2 * stroke_px, -bbox[1] + 2 * stroke_px), s, font=f, fill=255,
                                    stroke_width=stroke_px, stroke_fill=255)
    fill_img = Image.new("L", (w, h), 0)
    ImageDraw.Draw(fill_img).text((-bbox[0] + 2 * stroke_px, -bbox[1] + 2 * stroke_px), s, font=f, fill=255)
    # outline = stroke minus a slightly eroded fill
    inner = fill_img.filter(ImageFilter.MinFilter(max(3, (stroke_px // 2) * 2 + 1)))
    m = ImageChops.subtract(stroke_img, inner)
    m = m.resize((int(w * stretch), h), Image.LANCZOS)
    out = Image.new("RGBA", m.size, colour + (0,))
    out.putalpha(m)
    return out


def paste_word(img, word_img, x_px, baseline_px, anchor="ls"):
    w, h = word_img.size
    x = x_px if anchor[0] == "l" else (x_px - w if anchor[0] == "r" else x_px - w / 2)
    y = baseline_px - h * 0.86
    img.alpha_composite(word_img, (int(x), int(y)))


def arc(d, cu, cv, r_units, colour, width_units, dots=True):
    cx, cy = P(cu, cv)
    rp = r_units * UPX
    box = [cx - rp, cy - rp, cx + rp, cy + rp]
    d.arc(box, 135, 405, fill=colour, width=max(2, int(width_units * UPX)))
    if dots:
        for a in (135, 405):
            x = cx + rp * math.cos(math.radians(a))
            y = cy + rp * math.sin(math.radians(a))
            rr = 3.5 * UPX
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=colour)


def top_decal():
    img = Image.new("RGBA", (TW, TH), GREY + (255,))
    d = ImageDraw.Draw(img)
    # black glass panel (rear hood)
    u0, v0, u1, v1, r = L.BLACK_PANEL
    d.rounded_rectangle(R(u0, v0, u1, v1 + 40), radius=r * UPX, fill=BLACKP)
    d.rectangle(R(u0, v1 - 10, u1, v1), fill=BLACKP)
    d.rectangle(R(u0, v1, u1, v1 + 40), fill=GREY)  # re-square the bottom edge
    # AKAI wordmark + professional
    text(d, 118, 118, "AKAI", F("georgia", 46), RED, anchor="ls")
    text(d, 146, 136, "professional", F("georgiai", 16), RED, anchor="ls")
    # MPC SAMPLE hollow logo
    word = outline_word(int(25 * UPX), "MPC SAMPLE", os.path.join(FONTS, "ChakraPetch-Bold.ttf"),
                        max(3, int(1.3 * UPX)), RED)
    paste_word(img, word, P(782, 108)[0], P(782, 108)[1], anchor="rs")
    # main volume
    arc(d, 176, 190, 24 + 13, (120, 122, 128), 2.2)
    for i, s in enumerate(("MAIN", "VOLUME")):
        text(d, 176, 244 + i * 11, s, F("sg", 9.0), (210, 210, 210), anchor="mm")
    # bank letter backplate (letters are emissive objects)
    for i in range(8):
        u, v = L.bank_uv(i)
        text(d, u, v + 5, L.BANK_LETTERS[i], F("sg", 14), (34, 34, 38), anchor="ms")
    # battery outline + charge bolt
    d.rounded_rectangle(R(286, 254, 306, 265), radius=2 * UPX, outline=(122, 122, 128), width=int(1.4 * UPX))
    d.rectangle(R(306, 257, 308.5, 262), fill=(122, 122, 128))
    bolt = [(297, 255), (293, 260), (296, 260), (294, 264), (299, 258), (296, 258), (298, 255)]
    d.polygon([P(u, v) for u, v in bolt], fill=(190, 190, 190))
    d.rounded_rectangle(R(252.5, 253.5, 277.5, 265.5), radius=2.5 * UPX, fill=(20, 26, 24))
    # display bezel + meter backs
    du, dv, dw, dh = L.DISPLAY
    hw, hh = dw / 2 / L.SX, dh / 2 / L.SY
    d.rounded_rectangle(R(du - hw - 4, dv - hh - 4, du + hw + 4, dv + hh + 4), radius=3 * UPX, fill=(26, 26, 30))
    d.rectangle(R(du - hw, dv - hh, du + hw, dv + hh), fill=(4, 4, 5))
    for x in L.METER_X:
        for j in range(6):
            y = L.METER_Y0 + j * L.METER_DY
            d.rounded_rectangle(R(x - 1.5, y - 1.5, x + L.METER_W + 1.5, y + L.METER_HH + 1.5), radius=1.5 * UPX,
                                fill=(22, 22, 25))
    # speaker grill
    s0, s1, s2, s3, sr = L.SPEAKER
    d.rounded_rectangle(R(s0, s1, s2, s3), radius=sr * UPX, fill=(30, 30, 34), outline=(52, 52, 58), width=int(1.5 * UPX))
    d.rounded_rectangle(R(s0 + 8, s1 + 8, s2 - 8, s3 - 8), radius=8 * UPX, fill=(40, 40, 45))
    pitch = 7
    rr = 1.7 * UPX
    v = s1 + 8 + 3.5
    row = 0
    while v < s3 - 8 - 2:
        u = s0 + 8 + 3.5 + (3.5 if row % 2 else 0)
        while u < s2 - 8 - 2:
            x, y = P(u, v)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(5, 5, 6))
            u += pitch
        v += pitch * 0.87
        row += 1
    # B1-B3 caps (fn) are physical; print their sockets
    for nm in ("B1", "B2", "B3"):
        u, v, w, h, kind, *_ = L.BUTTONS[nm]
        d.rounded_rectangle(R(u - w / 2 - 2, v - h / 2 - 2, u + w / 2 + 2, v + h / 2 + 2), radius=5 * UPX, fill=(24, 24, 28))
        d.rounded_rectangle(R(u - w / 2, v - h / 2, u + w / 2, v + h / 2), radius=4 * UPX, fill=CAP["fn"])
        text(d, u, v, nm, F("sg", 8), (150, 153, 160), anchor="mm")

    # ---- grey deck --------------------------------------------------------
    line = (60, 62, 68)
    d.line([P(112, 314), P(150, 314)], fill=line, width=int(1.4 * UPX))
    d.line([P(202, 314), P(240, 314)], fill=line, width=int(1.4 * UPX))
    text(d, 176, 318, "MODE", F("sg", 10), DARKTXT, anchor="ms")
    d.line([P(654, 314), P(686, 314)], fill=line, width=int(1.4 * UPX))
    d.line([P(756, 314), P(788, 314)], fill=line, width=int(1.4 * UPX))
    text(d, 721, 318, "PAD PLAY", F("sg", 10), DARKTXT, anchor="ms")
    d.line([P(112, 424), P(240, 424)], fill=(120, 120, 124), width=int(1.0 * UPX))
    d.line([P(654, 424), P(788, 424)], fill=(120, 120, 124), width=int(1.0 * UPX))
    # knob arcs + labels
    for nm in ("K1", "K2", "K3"):
        u, v, r, _ = L.KNOBS[nm]
        arc(d, u, v, 22 + 13, (24, 26, 34), 2.6)
        text(d, u, v + 22 + 30, nm, F("sg", 11), DARKTXT, anchor="ms")
    # encoder base ring
    eu, ev, er, _ = L.ENCODER
    cx, cy = P(eu, ev)
    for rad, fill, outl in ((48, (232, 229, 224), (150, 146, 140)), (45, (222, 218, 212), None)):
        rp = rad * UPX
        d.ellipse([cx - rp, cy - rp, cx + rp, cy + rp], fill=fill, outline=outl, width=int(1.2 * UPX) if outl else 0)
    # mic
    mu, mv, mw, mh = L.MIC
    d.rounded_rectangle(R(mu - 7, mv - 10, mu + 7, mv + 10), radius=7 * UPX, fill=(47, 58, 87))
    for du_, dv_ in ((-3, -4), (3, -4), (-3, 3), (3, 3)):
        x, y = P(mu + du_, mv + dv_)
        rr = 1.6 * UPX
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(220, 220, 220))
    text(d, mu, mv + 22, "MIC", F("sg", 7), DARKTXT, anchor="ms")
    # fader housing
    a0, b0, a1, b1, fr = L.FADER_HOUSING
    d.rounded_rectangle(R(a0, b0, a1, b1), radius=fr * UPX, fill=(229, 226, 221), outline=(160, 156, 150), width=int(1.4 * UPX))
    d.rounded_rectangle(R(a0 + 4, b0 + 4, a1 - 4, b1 - 4), radius=(fr - 3) * UPX, fill=(206, 202, 196))
    s0_, s1_, s2_, s3_ = L.FADER_SLOT
    d.rounded_rectangle(R(s0_, s1_, s2_, s3_), radius=3 * UPX, fill=(16, 16, 18))
    lu, lv, lw, lh = L.FADER_LED
    d.rounded_rectangle(R(lu - lw / 2 - 1.5, lv - lh / 2 - 1.5, lu + lw / 2 + 1.5, lv + lh / 2 + 1.5), radius=2 * UPX, fill=(40, 40, 44))
    text(d, 176, 722, "FADER", F("sg", 8.5), DARKTXT, anchor="ms")
    # shift surround
    d.rounded_rectangle(R(107, 428, 171, 484), radius=7 * UPX, fill=(40, 46, 62))
    text(d, 139, 478, "SHIFT", F("sg", 9.5), LIGHTTXT, anchor="ms")
    # buttons: caps with legends + SHIFT legends under them
    for nm, (u, v, w, h, kind, legend, shiftleg, extra) in L.BUTTONS.items():
        if nm in ("B1", "B2", "B3"):
            continue
        d.rounded_rectangle(R(u - w / 2, v - h / 2, u + w / 2, v + h / 2), radius=5 * UPX, fill=CAP[kind])
        if legend:
            size = 20 if len(legend) == 1 else (8.6 if len(legend) > 10 else 9.4)
            lines_text(d, u, v - (2 if extra == "redbar" else 0), legend, F("sg", size), LIGHTTXT)
        if extra == "redbar":
            d.rounded_rectangle(R(u - w / 2 + 6, v + h / 2 - 7, u + w / 2 - 6, v + h / 2 - 3.5), radius=1 * UPX, fill=(228, 0, 43))
        if extra == "stop":
            d.rectangle(R(u - 7, v - 10, u + 7, v + 4), fill=(242, 242, 242))
            d.rounded_rectangle(R(u - w / 2 + 6, v + h / 2 - 7, u + w / 2 - 6, v + h / 2 - 3.5), radius=1 * UPX, fill=(240, 240, 240))
        if extra == "play":
            d.polygon([P(u - 6, v - 11), P(u + 9, v - 3.5), P(u - 6, v + 4)], fill=(242, 242, 242))
            d.rounded_rectangle(R(u - w / 2 + 6, v + h / 2 - 7, u + w / 2 - 6, v + h / 2 - 3.5), radius=1 * UPX, fill=(57, 224, 138))
        if shiftleg:
            text(d, u, v + h / 2 + 12, shiftleg, F("sg", 8.2), DARKTXT, anchor="ms")
    # pad well + pad legends
    a0, b0, a1, b1, wr = L.PAD_WELL
    d.rounded_rectangle(R(a0, b0, a1, b1), radius=wr * UPX, fill=WELL)
    for n in range(1, 17):
        u, v = L.pad_uv(n)
        d.rounded_rectangle(R(u - 40, v - 40, u + 40, v + 40), radius=6 * UPX, fill=(9, 11, 18))
        text(d, u - 40, v + 50.5, str(n), F("sg", 8.2), (200, 205, 215), anchor="ls")
        text(d, u + 40, v + 50.5, L.SHIFT_PADS[n - 1], F("sg", 7.4), (232, 234, 238), anchor="rs")
    # palm rest footprint (object covers it)
    a0, b0, a1, b1, pr = L.PALM
    d.rounded_rectangle(R(a0, b0, a1, b1), radius=pr * UPX, fill=(80, 82, 87))
    img.convert("RGB").save(os.path.join(TEX, "top_decal.png"), optimize=True)
    print("top_decal", img.size)


def side_decals():
    H = int(round(L.Z_REAR * 1000 * PXMM)) + 20
    zpx = lambda z: H - z * 1000 * PXMM  # noqa: E731  (row from world z)
    xpx = lambda f: f * TW  # noqa: E731
    # front: hollow MPC SAMPLE, grey on grey, right-aligned
    front = Image.new("RGBA", (TW, H), GREY + (255,))
    word = outline_word(int(9.5 * PXMM), "MPC SAMPLE", os.path.join(FONTS, "ChakraPetch-Bold.ttf"), int(0.55 * PXMM),
                        (92, 90, 88), stretch=1.22)
    zc = (L.Z_BASE + L.Z_FRONT) / 2
    paste_word(front, word, xpx(0.935), zpx(zc) + word.size[1] * 0.36, anchor="rs")
    front.convert("RGB").save(os.path.join(TEX, "front_decal.png"), optimize=True)

    # rear: viewer orientation (image left = world +X). Positions measured from ref/sos_02_rear.jpg
    rear = Image.new("RGBA", (TW, H), GREY + (255,))
    d = ImageDraw.Draw(rear)
    f_of = lambda xp: (xp - 17) / 586.0  # noqa: E731
    zrow = lambda row: L.Z_REAR - (row - 16) / (133 - 16) * (L.Z_REAR - L.Z_BASE)  # noqa: E731
    fs = lambda mm: ImageFont.truetype(os.path.join(FONTS, "SpaceGrotesk-Bold.ttf"), int(mm * PXMM))  # noqa: E731
    d.text((xpx(f_of(47)), zpx(zrow(36))), "AKAI", font=ImageFont.truetype("/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
                                                                       int(7.4 * PXMM)), fill=RED, anchor="ls")
    d.text((xpx(f_of(113)), zpx(zrow(36))), "professional",
           font=ImageFont.truetype("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", int(3.6 * PXMM)), fill=RED, anchor="ls")
    word = outline_word(int(6.2 * PXMM), "MPC SAMPLE", os.path.join(FONTS, "ChakraPetch-Bold.ttf"), int(0.42 * PXMM), RED, stretch=1.2)
    paste_word(rear, word, xpx(f_of(571)), zpx(zrow(36)), anchor="rs")
    labels = [(65.5, "PHONES"), (102.5, "SYNC|OUT"), (139.5, "OUT"), (176, "IN"), (219.5, "2/R"), (271.5, "1/L"),
              (335, "2/R"), (388, "1/L"), (443, "REC GAIN"), (498.5, "USB"), (543.5, "POWER")]
    for xp, s in labels:
        parts = s.split("|")
        for i, p in enumerate(parts):
            row = 57 - (len(parts) - 1 - i) * 7
            d.text((xpx(f_of(xp)), zpx(zrow(row))), p, font=fs(2.3), fill=RED, anchor="ms")
    for x0, x1, s in ((130, 186, "MIDI"), (205, 286, "AUDIO OUT"), (320, 402, "AUDIO IN")):
        xm = (x0 + x1) / 2
        d.text((xpx(f_of(xm)), zpx(zrow(47))), s, font=fs(2.3), fill=RED, anchor="ms")
        tw = d.textlength(s, font=fs(2.3))
        y = zpx(zrow(47)) - 0.8 * PXMM
        d.line([(xpx(f_of(x0)), y), (xpx(f_of(xm)) - tw / 2 - 8, y)], fill=RED, width=5)
        d.line([(xpx(f_of(xm)) + tw / 2 + 8, y), (xpx(f_of(x1)), y)], fill=RED, width=5)
    rear.convert("RGB").save(os.path.join(TEX, "rear_decal.png"), optimize=True)
    print("side decals", TW, H)


def display_placeholder():
    S = 2
    W_, H_ = 320 * S, 240 * S
    im = Image.new("RGB", (W_, H_), (0, 0, 0))
    d = ImageDraw.Draw(im)
    jb = lambda s: ImageFont.truetype(os.path.join(FONTS, "JetBrainsMono-Bold.ttf"), s * S)  # noqa: E731
    # tabs
    tabs = [("Trim", True), ("Tune", False), ("Filter", False)]
    for i, (t, on) in enumerate(tabs):
        x0 = 6 * S + i * 104 * S
        if on:
            d.rectangle([x0, 4 * S, x0 + 96 * S, 22 * S], fill=(242, 242, 242))
        d.text((x0 + 48 * S, 13 * S), t, font=jb(12), fill=(0, 0, 0) if on else (200, 200, 200), anchor="mm")
    d.text((8 * S, 40 * S), "A01  KICK BoomBap 90", font=jb(11), fill=(255, 176, 0), anchor="lm")
    d.text((312 * S, 40 * S), "1.4", font=jb(10), fill=(120, 120, 120), anchor="rm")
    # waveform
    cy = 112 * S
    pts_top, pts_bot = [], []
    for i in range(0, 300):
        x = 10 * S + i * S
        beat = max(0.0, math.cos(((i % 60) / 60) * math.pi)) ** 3
        amp = (6 + 46 * beat * (0.65 + 0.35 * math.sin(i * 1.7)) * (0.8 + 0.2 * math.sin(i * 0.31))) * S
        pts_top.append((x, cy - amp))
        pts_bot.append((x, cy + amp))
    d.polygon(pts_top + pts_bot[::-1], fill=(255, 176, 0))
    for xx in (60, 214):
        d.line([(xx * S, 52 * S), (xx * S, 172 * S)], fill=(255, 255, 255), width=S)
    # params
    for i, (t, c) in enumerate((("Start", (220, 220, 220)), ("End", (220, 220, 220)), ("Loop", (79, 179, 255)))):
        x = 12 * S + i * 104 * S
        d.text((x, 205 * S), t, font=jb(11), fill=c, anchor="lm")
        d.rectangle([x, 222 * S, x + 88 * S, 225 * S], fill=(70, 70, 70))
    d.rectangle([116 * S, 222 * S, 176 * S, 225 * S], fill=(236, 236, 236))
    im.save(os.path.join(TEX, "display_placeholder.png"))
    print("display", im.size)


if __name__ == "__main__":
    top_decal()
    side_decals()
    display_placeholder()
