#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#   "mlx==0.32.5",
#   "mlx-audio==0.6.8",
#   "misaki[en]==0.9.4",
#   "en-core-web-sm @ https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl",
#   "numpy",
#   "soundfile",
# ]
# ///
"""Local text-to-speech on Apple Silicon (MLX-Audio), with every voice from the promos.

uv builds the environment the first time (cached after that); the models load from the
Hugging Face cache, or download once if missing.

  uv run tts.py --list
  uv run tts.py "Link in bio!" -v aiden -o hey.wav
  uv run tts.py "Link in bio!" -v aiden --instruct "Whispering, excited" --play
  uv run tts.py -f script.txt -v af_heart --speed 1.1 -o vo.wav
  uv run tts.py "Bonjour à tous." -v ff_siwis
  uv run tts.py "Hello there." -v nova                       # a designed voice from voices/
  uv run tts.py "Hello there." --design "Gravelly old blues DJ, slow, warm"
  uv run tts.py "Hello there." --design "..." --save-voice dj # keep it as a reusable voice
  uv run tts.py "Hello there." --clone me.wav --ref-text "exact words said in me.wav"

Voice kinds:
  aiden ryan vivian serena uncle_fu dylan eric ono_anna sohee   Qwen3-TTS built-in speakers (--instruct sets the style)
  af_heart, bm_george, jf_alpha …                               Kokoro voices (fast; --speed works; language from prefix)
  nova, host-f, narrator-m …                                    designed voices saved in voices/ (cloned with Qwen3-TTS Base)
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
VOICES_DIR = HERE / "voices"
CUSTOM = "mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16"
DESIGN = "mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16"
BASE = "mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16"
KOKORO = "mlx-community/Kokoro-82M-bf16"

QWEN = {  # speaker: (native language, description from the Qwen3-TTS model card)
    "aiden": ("English", "Sunny American male voice with a clear midrange"),
    "ryan": ("English", "Dynamic male voice with strong rhythmic drive"),
    "vivian": ("Chinese", "Bright, slightly edgy young female voice"),
    "serena": ("Chinese", "Warm, gentle young female voice"),
    "uncle_fu": ("Chinese", "Seasoned male voice with a low, mellow timbre"),
    "dylan": ("Chinese (Beijing)", "Youthful Beijing male voice with a clear, natural timbre"),
    "eric": ("Chinese (Sichuan)", "Lively Chengdu male voice with a slightly husky brightness"),
    "ono_anna": ("Japanese", "Playful Japanese female voice with a light, nimble timbre"),
    "sohee": ("Korean", "Warm Korean female voice with rich emotion"),
}
QWEN_LANGS = ["English", "Chinese", "Japanese", "Korean", "German", "French", "Russian", "Portuguese", "Spanish", "Italian"]
KOKORO_LANGS = {"a": "American English", "b": "British English", "j": "Japanese", "z": "Mandarin", "e": "Spanish",
                "f": "French", "h": "Hindi", "i": "Italian", "p": "Brazilian Portuguese"}
KOKORO_VOICES = (
    "af_heart af_alloy af_aoede af_bella af_jessica af_kore af_nicole af_nova af_river af_sarah af_sky "
    "am_adam am_echo am_eric am_fenrir am_liam am_michael am_onyx am_puck am_santa "
    "bf_alice bf_emma bf_isabella bf_lily bm_daniel bm_fable bm_george bm_lewis "
    "jf_alpha jf_gongitsune jf_nezumi jf_tebukuro jm_kumo "
    "zf_xiaobei zf_xiaoni zf_xiaoxiao zf_xiaoyi zm_yunjian zm_yunxi zm_yunxia zm_yunyang "
    "ef_dora em_alex em_santa ff_siwis hf_alpha hf_beta hm_omega hm_psi if_sara im_nicola pf_dora pm_alex pm_santa"
).split()
KOKORO_GRADE = {"af_heart": "A", "af_bella": "A-", "af_nicole": "B-", "bf_emma": "B-", "ff_siwis": "B-",
                "af_aoede": "C+", "af_kore": "C+", "af_sarah": "C+", "am_fenrir": "C+", "am_michael": "C+",
                "am_puck": "C+", "jf_alpha": "C+"}


def saved_voices():
    f = VOICES_DIR / "voices.json"
    return json.loads(f.read_text()) if f.exists() else {"ref_text": "", "voices": {}}


def list_voices():
    print("Qwen3-TTS built-in speakers (any of", ", ".join(QWEN_LANGS) + "; best in their native language):")
    for k, (lang, d) in QWEN.items():
        print(f"  {k:<10} {lang:<18} {d}")
    sv = saved_voices()["voices"]
    print(f"\nDesigned voices in {VOICES_DIR.name}/ (cloned with Qwen3-TTS Base):")
    for k, v in sv.items():
        print(f"  {k:<13} {v['gender']:<7} {v['note']}")
    print("\nKokoro-82M voices (grade from hexgrad's VOICES.md where B- or better):")
    for code, lang in KOKORO_LANGS.items():
        vs = [v + (f" ({KOKORO_GRADE[v]})" if v in KOKORO_GRADE else "") for v in KOKORO_VOICES if v[0] == code]
        print(f"  {lang}: " + ", ".join(vs))
    print("\nPlus: --design \"<description>\" for any new voice, --clone <file.wav> for any recording.")


def fix_espeak():
    """Kokoro's espeak-ng wheel ignores its data path on macOS; point it at Homebrew's install if there is one."""
    lib, data = Path("/opt/homebrew/lib/libespeak-ng.dylib"), Path("/opt/homebrew/share/espeak-ng-data")
    if lib.exists() and data.exists():
        import espeakng_loader
        espeakng_loader.get_library_path = lambda: str(lib)
        espeakng_loader.get_data_path = lambda: str(data)


def load(repo):
    from mlx_audio.tts.utils import load_model
    t = time.time()
    m = load_model(repo)
    print(f"loaded {repo.split('/')[-1]} in {time.time() - t:.1f}s", file=sys.stderr)
    return m


def join(results):
    return np.concatenate([np.asarray(r.audio, dtype=np.float32).ravel() for r in results])


def write(audio, sr, out):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.suffix.lower() in (".wav", ".flac", ".ogg"):
        sf.write(out, audio, sr)
    else:  # mp3, m4a, …: go through ffmpeg
        if not shutil.which("ffmpeg"):
            sys.exit("ffmpeg is needed for " + out.suffix)
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "x.wav"
            sf.write(tmp, audio, sr)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(tmp), str(out)], check=True)
    print(f"wrote {out}  ({len(audio) / sr:.2f}s, {sr} Hz)")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("text", nargs="?", help="text to speak (or use -f, or pipe it in)")
    ap.add_argument("-f", "--file", help="read the text from a file")
    ap.add_argument("-v", "--voice", default="aiden", help="voice name (see --list); default aiden")
    ap.add_argument("-o", "--out", help="output file (.wav/.flac/.mp3/.m4a); default tts_<voice>_<time>.wav")
    ap.add_argument("--instruct", help="Qwen built-in speakers: style, e.g. 'Excited and punchy, fast pace'")
    ap.add_argument("--lang", default="English", help="Qwen language: " + ", ".join(QWEN_LANGS))
    ap.add_argument("--speed", type=float, default=1.0, help="Kokoro speed (e.g. 1.15)")
    ap.add_argument("--temperature", type=float, help="Qwen sampling temperature (model default if unset; lower = steadier)")
    ap.add_argument("--seed", type=int, help="fix the random seed so a take can be repeated")
    ap.add_argument("--design", help="make a new voice from a description (Qwen3-TTS VoiceDesign)")
    ap.add_argument("--save-voice", metavar="NAME", help="with --design: save it to voices/ as NAME for reuse")
    ap.add_argument("--clone", metavar="WAV", help="clone the voice in this recording (3 s or more of clean speech)")
    ap.add_argument("--ref-text", help="with --clone: the exact words spoken in the recording")
    ap.add_argument("--play", action="store_true", help="play the result (afplay)")
    ap.add_argument("--list", action="store_true", help="list every voice and exit")
    a = ap.parse_args()

    if a.list:
        return list_voices()
    text = a.text or (Path(a.file).read_text() if a.file else None) or ("" if sys.stdin.isatty() else sys.stdin.read())
    text = text.strip()
    if not text and not a.save_voice:
        ap.error("no text: pass it as an argument, with -f, or on stdin")
    if a.save_voice and not a.design:
        ap.error("--save-voice goes with --design")
    if a.seed is not None:
        import mlx.core as mx
        mx.random.seed(a.seed)
    qkw = {} if a.temperature is None else {"temperature": a.temperature}
    sv = saved_voices()
    v = a.voice.lower()

    if a.design:  # ---------------------------------------------------------- new voice from a description
        m = load(DESIGN)
        if a.save_voice:
            name = re.sub(r"[^a-z0-9_-]+", "-", a.save_voice.lower()).strip("-")
            ref = join(m.generate_voice_design(text=sv["ref_text"], instruct=a.design, language=a.lang, **qkw))
            write(ref, m.sample_rate, VOICES_DIR / f"{name}.wav")
            sv["voices"][name] = {"file": f"{name}.wav", "gender": "?", "design": a.design, "note": "Saved " + time.strftime("%Y-%m-%d")}
            (VOICES_DIR / "voices.json").write_text(json.dumps(sv, indent=2, ensure_ascii=False) + "\n")
            print(f"saved voice '{name}': use  -v {name}")
            if not text:
                return
            del m
            label, kind, ref_wav, ref_text = name, "clone", VOICES_DIR / f"{name}.wav", sv["ref_text"]
        else:
            audio, sr, label, kind = join(m.generate_voice_design(text=text, instruct=a.design, language=a.lang, **qkw)), m.sample_rate, "design", None
    elif a.clone:
        if not a.ref_text:
            ap.error("--clone needs --ref-text with the exact words spoken in the recording")
        label, kind, ref_wav, ref_text = Path(a.clone).stem, "clone", Path(a.clone), a.ref_text
    elif v in sv["voices"]:
        label, kind, ref_wav, ref_text = v, "clone", VOICES_DIR / sv["voices"][v]["file"], sv["ref_text"]
    elif v in QWEN:
        m = load(CUSTOM)
        res = m.generate_custom_voice(text=text, speaker=v, language=a.lang, instruct=a.instruct, **qkw)
        audio, sr, label, kind = join(res), m.sample_rate, v, None
    elif v in KOKORO_VOICES:
        fix_espeak()
        m = load(KOKORO)
        audio, sr, label, kind = join(m.generate(text=text, voice=v, speed=a.speed, lang_code=v[0])), m.sample_rate, v, None
    else:
        sys.exit(f"unknown voice '{a.voice}'. Try --list")

    if kind == "clone":
        m = load(BASE)
        res = m.generate(text=text, ref_audio=str(ref_wav), ref_text=ref_text, lang_code=a.lang.lower(), **qkw)
        audio, sr = join(res), m.sample_rate

    out = a.out or f"tts_{label}_{time.strftime('%H%M%S')}.wav"
    out = write(audio, sr, out)
    if a.play and shutil.which("afplay"):
        subprocess.run(["afplay", str(out)])


if __name__ == "__main__":
    main()
