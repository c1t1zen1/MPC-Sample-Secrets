"""Finish the hero stills (scanlines + vignette, a titled cover) and write the SRT captions.

Run: .venv/bin/python -I edit/finish_stills.py
"""
import json
import re
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "overlay"))
import build_overlay as ov  # noqa: E402

RAW = ROOT / "out/hero/raw"
OUT = ROOT / "out/hero"


def crt(img):
    """Same finishing layers as the video: soft vignette + faint scanlines (scaled to the still)."""
    img = img.convert("RGBA")
    vig = Image.open(ROOT / "overlay/vignette.png").resize(img.size, Image.LANCZOS)
    scan = Image.open(ROOT / "overlay/scanlines.png")
    scan = scan.crop((0, 0, min(scan.width, img.width), min(scan.height, img.height)))
    if scan.size != img.size:
        tile = Image.new("RGBA", img.size, (0, 0, 0, 0))
        for y in range(0, img.height, scan.height):
            for x in range(0, img.width, scan.width):
                tile.alpha_composite(scan, (x, y))
        scan = tile
    img.alpha_composite(vig)
    img.alpha_composite(scan)
    return img


def cover_title(img):
    W, H = img.size
    c = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ov.place(c, ov.brand_mark(120), W / 2, 300, anchor="mm")
    a = ov.text_img([("MPC", ov.INK), ("//", ov.RED2), ("SAMPLE", ov.INK)], ov.DISP(130))
    ov.place(c, a, W / 2, 480, anchor="mm")
    b, pad = ov.glow(ov.text_img([("SECRETS", ov.RED2)], ov.DISP(160)), ov.RED, 22, 0.6)
    ov.place(c, b, W / 2, 625, anchor="mm")
    k = ov.text_img([("NOV 2026 UPDATE · FW 1.4", ov.AMBER)], ov.MONOB(40), tracking=6)
    ov.place(c, k, W / 2, 760, anchor="mm")
    tags = ov.text_img([("STOP+ERASE · FLATTEN · 19 SCALES · SDK · DOOM", ov.DIM)], ov.MONOB(30), tracking=2)
    ov.place(c, ov.fit(tags, (W - tags.width) / 2, 40), W / 2, 830, anchor="mm")
    p = ov.pill([("THE LIVING MANUAL · LINK IN BIO", ov.INK)], 34, border=ov.RED, dot=ov.RED)
    ov.place(c, p, W / 2, 1520, anchor="mm")
    sh = c.getchannel("A").filter(ov.ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.6))
    shadow = Image.new("RGBA", c.size, (0, 0, 0, 0))
    shadow.putalpha(sh)
    img.alpha_composite(shadow, (0, 6))
    img.alpha_composite(c)
    return img


def srt():
    """SRT from the VO cues: split long lines at the script's own punctuation, time splits by word timing."""
    cues = json.load(open(ROOT / "mix/vo_cues.json"))
    words = json.load(open(ROOT / "mix/vo_words.json"))

    def ts(t):
        m, sec = divmod(max(0.0, t), 60)
        return f"00:{int(m):02d}:{int(sec):02d},{int(round((sec - int(sec)) * 1000)) % 1000:03d}"

    items = []
    for lid, c in cues.items():
        if lid == "HEY":
            continue
        text, t0, t1 = c["text"], c["t0"], c["t1"]
        parts = [text]
        if len(text) > 40:
            cands = [m.end() for m in re.finditer(r"[.:,]\s", text)]
            if cands:
                cut = min(cands, key=lambda i: abs(i - len(text) / 2))
                parts = [text[:cut].strip(), text[cut:].strip()]
        if len(parts) == 1:
            items.append((text, t0, t1))
            continue
        # time of the split: the spoken word that starts part 2 (match on its first letters), else by characters
        first = re.sub(r"[^a-z0-9]", "", parts[1].split()[0].lower())
        ws = words.get(lid) or []
        hit = [w["t0"] for w in ws if re.sub(r"[^a-z0-9]", "", w["w"].lower()).startswith(first[:3])]
        tsplit = hit[0] if hit else t0 + (t1 - t0) * len(parts[0]) / len(text)
        items.append((parts[0], t0, tsplit))
        items.append((parts[1], tsplit, t1))
    lines = []
    for k, (txt, a0, a1) in enumerate(items):
        nxt = items[k + 1][1] if k + 1 < len(items) else 30.0
        end = min(a1 + 0.25, nxt - 0.03)
        lines.append(f"{k + 1}\n{ts(a0)} --> {ts(end)}\n{txt}\n")
    (ROOT / "out/MPC_Sample_Secrets_Nov2026_captions.srt").write_text("\n".join(lines))
    print("wrote captions", len(items))


def main():
    for f in sorted(RAW.glob("*.png")):
        img = crt(Image.open(f))
        img.convert("RGB").save(OUT / f"{f.stem}.png", optimize=True)
        img.convert("RGB").save(OUT / f"{f.stem}.jpg", quality=93)
        if f.stem == "hero_cover_9x16":
            t = cover_title(img.copy())
            t.convert("RGB").save(OUT / "hero_cover_9x16_title.png", optimize=True)
            t.convert("RGB").save(OUT / "hero_cover_9x16_title.jpg", quality=93)
        print("finished", f.stem)
    srt()


if __name__ == "__main__":
    main()
