"""Word-level timestamps for the chosen voice, offset to the timeline cues (mix/vo_cues.json)."""
import json, sys
from pathlib import Path
import mlx_whisper
ROOT = Path(__file__).resolve().parents[1]
voice = sys.argv[1] if len(sys.argv) > 1 else "aiden"
cues = json.load(open(ROOT / "mix/vo_cues.json"))
out = {}
for lid, c in cues.items():
    if lid == "HEY":
        continue
    r = mlx_whisper.transcribe(str(ROOT / f"vo/lines/{voice}/{lid}.wav"), path_or_hf_repo="mlx-community/whisper-large-v3-turbo",
                               word_timestamps=True, language="en")
    words = [dict(w=w["word"].strip(), t0=round(c["t0"] + w["start"], 3), t1=round(c["t0"] + w["end"], 3))
             for s in r["segments"] for w in s.get("words", [])]
    out[lid] = words
    print(lid, " ".join(f"{w['w']}@{w['t0']:.2f}" for w in words))
json.dump(out, open(ROOT / "mix/vo_words.json", "w"), indent=1)
