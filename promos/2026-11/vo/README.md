# VO — MPC Sample Secrets, Nov 2026 promo

Narration lines L01–L09 (script in `../DESIGN.md`) plus three "Hey!" one-shots, rendered locally
on Apple Silicon with [mlx-audio](https://github.com/Blaizzy/mlx-audio) (MIT) 0.6.8.

## Deliverables
- `lines/<voice>/L01.wav … L09.wav`, `HEY_1.wav` (shout) `HEY_2.wav` (hype) `HEY_3.wav` (playful).
  48 kHz mono PCM 24-bit, silence trimmed (20 ms head, 60 ms tail), −16 LUFS integrated, true peak ≤ −1.2 dBTP.
- `lines/<voice>/_preview_all_lines.wav`: every line back-to-back for a quick listen.
- `vo_lines.json`: per voice/line: file, duration, text, TTS input, Whisper transcript, WER, LUFS, true peak,
  slot limit, speed-up applied. `candidates` = `aiden` (male), `bella` (female); `recommended_voice` = **aiden**.
- Extras kept for choice: `nova` (female, more expressive than bella, but L03 runs 2.93 s vs a 2.8 s slot)
  and `ryan` (male; 5 lines overrun or misread, not recommended).
  Only `aiden` and `bella` are in the repo; `make_vo.py nova ryan` renders the other two again.

## Models and licences
| Use | Model (Hugging Face) | Licence |
|---|---|---|
| Male voices aiden / ryan | `mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-bf16` (MLX conversion of `Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice`) | Apache-2.0 |
| Female reference design | `mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16` | Apache-2.0 |
| Female voice nova (clone of that reference) | `mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16` | Apache-2.0 |
| Female voice bella | `mlx-community/Kokoro-82M-bf16` (from `hexgrad/Kokoro-82M`), voice `af_bella` | Apache-2.0 |
| Verification ASR | `mlx-community/whisper-large-v3-turbo` (from `openai/whisper-large-v3-turbo`) | MIT |
| Kokoro G2P fallback | espeak-ng 1.52 via Homebrew (runtime tool only) | GPL-3.0 |

## How each line was chosen
1. 6 takes per line (Qwen, temperature 0.75–1.0) or 3 speeds (Kokoro 1.05/1.15/1.25×), using respellings:
   "Akai" → "Ah-kye", "MPC" → "M P C", "SDK" → "S D K", "B3" → "B three", "DOOM" → "Doom"
   (Kokoro L06 uses phoneme markup `[Akai's](/ɑkˈIz/)`).
2. Each take: resample to 48 kHz → trim → shorten internal pauses > 140 ms to 100 ms → speed up with
   ffmpeg `atempo` only if still over the slot (cap 1.15×; 1.20× on re-takes).
3. Whisper transcribes the processed take; score = 10·WER + 4·overrun + 1.5·speed-up − ASR log-prob; best take wins.
4. Lines that missed (aiden L03/L06, nova L03/L05, bella L06) were re-taken with 10 takes.
5. `finalize.py` re-masters everything with one EBU-style meter and re-verifies.

Final check: every aiden and bella line has WER 0 and fits its slot. (Bella's L08 "every one" is transcribed
"everyone", which sounds identical.) Kokoro's HEY_1/HEY_2 come out as a flat "Hey."; use aiden's HEYs for the shout.

## Commands
```bash
cd promos/2026-11/vo
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
brew install espeak-ng            # the espeakng-loader wheel ignores its data path on macOS; scripts/espeak_fix.py points at Homebrew's
.venv/bin/python scripts/smoke2.py     # VoiceDesign references (raw/vd_*.wav); nova clones raw/vd_f_b_0.wav
.venv/bin/python scripts/make_vo.py aiden ryan nova bella          # all lines, all voices
.venv/bin/python scripts/make_vo.py aiden:L03,L06 nova:L03,L05 bella:L06 nova:L03   # re-takes
.venv/bin/python scripts/finalize.py   # master, verify, write vo_lines.json
```
Raw takes (`raw/<voice>/`, 79 MB) are not in the repo; `make_vo.py` writes them again. Only `raw/vd_f_b_0.wav`, the designed voice that nova clones, is kept.
