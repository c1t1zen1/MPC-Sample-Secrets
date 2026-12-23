# Promo tools: local text-to-speech

`tts.py` speaks any text with the voices used for the promos, running locally on Apple Silicon through
[MLX-Audio](https://github.com/Blaizzy/mlx-audio) (MIT). Nothing is sent to a cloud service.

Needs: macOS on Apple Silicon, [uv](https://docs.astral.sh/uv/) (`brew install uv`), ffmpeg for MP3/M4A output,
and `brew install espeak-ng` for the Kokoro voices. The first run builds a Python environment (cached by uv);
models load from `~/.cache/huggingface/hub`, or download once (about 4.2 GB per Qwen model, 340 MB for Kokoro).

```bash
cd promos/tools
uv run tts.py --list                                    # every voice
uv run tts.py "Link in bio!" -v aiden -o hey.wav        # built-in speaker
uv run tts.py "Link in bio!" -v aiden --instruct "Whispering, then excited" --play
uv run tts.py -f script.txt -v af_heart --speed 1.1 -o vo.mp3
uv run tts.py "Hello there." -v nova                    # a designed voice from voices/
```

## The voices

**Qwen3-TTS built-in speakers** (`Qwen3-TTS-12Hz-1.7B-CustomVoice`, Apache-2.0). Each speaks all 10 languages
(English, Chinese, Japanese, Korean, German, French, Russian, Portuguese, Spanish, Italian; pick with `--lang`),
best in its native one. `--instruct` sets the delivery: emotion, pace, energy.

| Voice | Native | Sound |
|---|---|---|
| `aiden` | English | Sunny American male, clear midrange. **The Nov 2026 narrator** |
| `ryan` | English | Dynamic male, strong rhythmic drive |
| `vivian` | Chinese | Bright, slightly edgy young female |
| `serena` | Chinese | Warm, gentle young female |
| `uncle_fu` | Chinese | Seasoned male, low and mellow |
| `dylan` | Chinese (Beijing) | Youthful male, clear and natural |
| `eric` | Chinese (Sichuan) | Lively male, slightly husky |
| `ono_anna` | Japanese | Playful female, light and nimble |
| `sohee` | Korean | Warm female, rich emotion |

**Designed voices** in `voices/` (made with Qwen3-TTS VoiceDesign, spoken with Qwen3-TTS Base by cloning the saved clip).
`voices/voices.json` keeps the description that made each one.

| Voice | Design |
|---|---|
| `nova`, `nova-2` | Energetic American female narrator for a hip-hop beatmaking video, bright and punchy, medium-low pitch. `nova` read all 9 promo lines correctly |
| `host-f`, `host-f-2` | Young American woman, warm, confident music-tech host, medium pitch |
| `narrator-m`, `narrator-m-2` | Energetic American male narrator in his thirties, warm and cool, medium-low pitch |

**Kokoro-82M** (Apache-2.0): 54 small, fast voices. The prefix sets the language and gender
(`af_` American female, `am_` American male, `bf_`/`bm_` British, `jf_` Japanese, `zf_`/`zm_` Mandarin,
`ef_`/`em_` Spanish, `ff_` French, `hf_`/`hm_` Hindi, `if_`/`im_` Italian, `pf_`/`pm_` Brazilian Portuguese).
`--speed` works here. Best rated: `af_heart` (A), `af_bella` (A-, the promo's female alternative), `af_nicole`,
`bf_emma` and `ff_siwis` (B-). `uv run tts.py --list` shows all 54.

## New voices
```bash
# Describe one (a fresh voice every run):
uv run tts.py "Tonight on the lab..." --design "Deep, gravelly late-night radio DJ, slow and warm"
# Keep it: saves voices/dj.wav + its description, then reuse it with -v dj
uv run tts.py "Tonight on the lab..." --design "Deep, gravelly late-night radio DJ, slow and warm" --save-voice dj
# Clone a recording (3 s or more of clean speech, plus its exact words). Only clone voices you have permission to use.
uv run tts.py "New line in my voice." --clone me.wav --ref-text "The exact words I said in that clip."
```

## Tips from the promo
- Respell what TTS gets wrong: "Ah-kye" for Akai, "M P C", "S D K", "B three". Kokoro also takes phonemes: `[Akai's](/ɑkˈIz/)`.
- One sentence or short line per run reads best on the Qwen voices. Make 3–6 takes (`--seed 1`, `--seed 2`, …) and keep the best.
- Lower `--temperature` (0.6–0.75) is steadier, higher is livelier.
- Output is 24 kHz mono. For video, master it: `ffmpeg -i in.wav -af loudnorm=I=-16:TP=-1.5 -ar 48000 out.wav`
  (or see `../2026-11/vo/scripts/finalize.py`, which also checks every line with Whisper).

## Other ways to use MLX-Audio
**Local API server**, for any app or script that speaks the OpenAI text-to-speech API:
```bash
./tts-server.sh                       # http://127.0.0.1:8000  (PORT=9000 ./tts-server.sh for another port)
curl -X POST http://127.0.0.1:8000/v1/audio/speech -H "Content-Type: application/json" \
  -d '{"model":"mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16","input":"Hello","voice":"aiden","instruct":"Upbeat","response_format":"wav"}' -o hello.wav
```
Use `"model":"mlx-community/Kokoro-82M-bf16"` with a Kokoro voice, or `"ref_audio"` + `"ref_text"` with the Base model to clone.

**Python**, inside a script of your own (`uv run --with mlx-audio==0.6.8 python my_script.py`):
```python
import numpy as np, soundfile as sf
from mlx_audio.tts.utils import load_model
m = load_model("mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16")
parts = m.generate_custom_voice(text="Hello there.", speaker="aiden", language="English", instruct="Warm and calm")
sf.write("hello.wav", np.concatenate([np.array(p.audio) for p in parts]), m.sample_rate)
```

MLX-Audio also runs other speech models (Chatterbox, Dia, Spark, OuteTTS and more). Pass any of their
`mlx-community` repo names as the model; each downloads on first use.
