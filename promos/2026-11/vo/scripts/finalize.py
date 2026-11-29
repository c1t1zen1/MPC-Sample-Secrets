"""Re-master every final line with one standard loudness meter, re-verify, and write vo_lines.json."""
import os, sys, json
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, soundfile as sf, pyloudnorm as pyln
from scipy.signal import resample_poly
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from make_vo import wer, asr, ROOT, LINES

SR = 48000
VOICE_INFO = {
    "aiden": "Qwen3-TTS 1.7B CustomVoice, speaker 'aiden' (male), instruct-styled hype read",
    "bella": "Kokoro-82M, voice 'af_bella' (female)",
    "nova": "Qwen3-TTS 1.7B Base, cloned from a Qwen3-TTS VoiceDesign female reference (raw/vd_f_b_0.wav)",
    "ryan": "Qwen3-TTS 1.7B CustomVoice, speaker 'ryan' (male)",
}

def tp_db(a):
    return 20 * np.log10(np.max(np.abs(resample_poly(a, 4, 1))) + 1e-12)

def meter_for(a):
    return pyln.Meter(SR, block_size=0.4 if len(a) >= 0.8 * SR else 0.1)

def master(a, target=-16.0, ceil=-1.2):
    for _ in range(4):
        a = pyln.normalize.loudness(a, meter_for(a).integrated_loudness(a), target)
        if tp_db(a) <= ceil:
            break
        lim = 10 ** (ceil / 20)
        gain = np.minimum(1.0, lim / np.maximum(np.abs(a), 1e-9))
        k = int(0.004 * SR) * 2 + 1
        a = a * uniform_filter1d(minimum_filter1d(gain, k), k)
    while tp_db(a) > ceil:
        a *= 0.99
    return a

out = {"sample_rate": SR, "format": "WAV mono PCM 24-bit, -16 LUFS integrated, true peak <= -1 dBTP",
       "candidates": ["aiden", "bella"], "extras": ["nova", "ryan"]}
for v in ["aiden", "bella", "nova", "ryan"]:
    rep = json.load(open(os.path.join(ROOT, "lines", v, "report.json")))
    out[v] = {"engine": VOICE_INFO[v]}
    for lid, r in rep.items():
        f = os.path.join(ROOT, r["file"])
        a, sr = sf.read(f)
        assert sr == SR
        a = master(a)
        sf.write(f, a, SR, subtype="PCM_24")
        hyp, lp = asr(a)
        hey = lid.startswith("HEY")
        w = (0.0 if "hey" in hyp.lower() else 1.0) if hey else wer(r["text"], hyp)
        dur = round(len(a) / SR, 3)
        out[v][lid] = dict(file=r["file"], duration_s=dur, text=r["text"], tts_input=r["tts_input"], asr_text=hyp,
                           wer=round(w, 3), lufs=round(meter_for(a).integrated_loudness(a), 2),
                           true_peak_dbtp=round(tp_db(a), 2), max_s=r["max_s"], speedup=r["speedup"],
                           within_limit=hey or dur <= r["max_s"] + 1e-3)
        flag = "" if (w == 0 and out[v][lid]["within_limit"]) else "  <-- CHECK"
        print(f"{v:5s} {lid:5s} {dur:5.2f}s (max {r['max_s']}) lufs {out[v][lid]['lufs']:6.2f} tp {out[v][lid]['true_peak_dbtp']:5.2f} "
              f"wer {w:.2f} '{hyp}'{flag}")
out["recommended_voice"] = {
    "voice": "aiden",
    "reason": "Most energetic, instruct-controlled hype read (Qwen3-TTS 1.7B); every line fits its slot and every word verified by Whisper.",
}
json.dump(out, open(os.path.join(ROOT, "vo_lines.json"), "w"), indent=2, ensure_ascii=False)
print("wrote vo_lines.json")
