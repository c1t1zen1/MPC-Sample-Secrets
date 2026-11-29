"""Encode b-roll frame folders into MP4 loops with the same CRT finish and the matching music segment.

Run: .venv/bin/python -I edit/encode_broll.py
"""
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FR = ROOT / "out/broll/frames"
OUT = ROOT / "out/broll"
NAMES = {"B1": "turntable_spin", "B2": "fingerdrum_closeup", "B3": "knob_encoder_macro", "B4": "display_closeup",
         "B5": "topdown_performance", "B6": "pad_lightshow"}
AUDIO_T0 = {"B1": 17.5333}  # turntable uses the deep-house bars; the others use their own timeline segment


def finish_layers(w, h):
    vp, sp = ROOT / f"overlay/vignette_{w}x{h}.png", ROOT / f"overlay/scanlines_{w}x{h}.png"
    if vp.exists() and sp.exists():
        return vp, sp
    y = np.arange(h)[:, None]
    x = np.arange(w)[None, :]
    cx, cy = (x - w / 2) / (w / 2), (y - h / 2) / (h / 2)
    r = np.sqrt(cx ** 2 * 0.9 + cy ** 2 * 0.55) if h > w else np.sqrt(cx ** 2 * 0.55 + cy ** 2 * 0.9)
    vig = np.clip((r - 0.55) / 0.75, 0, 1) ** 1.6 * 150
    dark = np.zeros((h, w, 4), np.uint8)
    dark[..., 3] = vig.astype(np.uint8)
    scan = np.zeros((h, w, 4), np.uint8)
    scan[..., :3] = 255
    scan[..., 3] = (((y % 3) == 0) * 7).astype(np.uint8) * np.ones((1, w), np.uint8)
    Image.fromarray(dark).save(vp)
    Image.fromarray(scan).save(sp)
    return vp, sp


for d in sorted(FR.glob("B*_*")):
    clip, aspect = d.name.split("_")
    frames = sorted(d.glob("f_*.png"))
    if not frames:
        continue
    first = int(frames[0].stem.split("_")[1])
    n = len(frames)
    w, h = Image.open(frames[0]).size
    vp, sp = finish_layers(w, h)
    t0 = AUDIO_T0.get(clip, (first - 1) / 30)
    dur = n / 30
    out = OUT / f"broll_{clip}_{NAMES[clip]}_{'9x16' if aspect == '916' else '16x9'}.mp4"
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-framerate", "30", "-start_number", str(first), "-i", str(d / "f_%04d.png"),
           "-loop", "1", "-framerate", "30", "-i", str(vp), "-loop", "1", "-framerate", "30", "-i", str(sp),
           "-ss", f"{t0:.4f}", "-t", f"{dur:.4f}", "-i", str(ROOT / "mix/music_only.wav"),
           "-filter_complex", f"[0][1]overlay=0:0:shortest=1[a];[a][2]overlay=0:0:shortest=1,format=yuv420p[v];"
                              f"[3]afade=t=in:d=0.05,afade=t=out:st={max(0, dur - 0.12):.3f}:d=0.12[au]",
           "-map", "[v]", "-map", "[au]", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", "-c:a", "aac", "-b:a", "256k", "-shortest", str(out)]
    subprocess.run(cmd, check=True)
    print("encoded", out.name, f"{dur:.2f}s")
