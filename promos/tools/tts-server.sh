#!/bin/zsh
# Local OpenAI-compatible speech API (MLX-Audio) on http://127.0.0.1:${PORT:-8000}
#   POST /v1/audio/speech   {"model": "...", "input": "...", "voice": "...", "instruct": "...", "response_format": "wav"}
#   GET  /v1/audio/voices?model=mlx-community/Kokoro-82M-bf16
# Stop it with Ctrl-C.
export ESPEAK_DATA_PATH=/opt/homebrew/share/espeak-ng-data   # Kokoro's word fallback (brew install espeak-ng)
exec uv run --python 3.12 \
  --with "mlx-audio[server]==0.6.8" --with "mlx==0.32.5" --with "misaki[en]==0.9.4" \
  --with "en-core-web-sm @ https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl" \
  mlx_audio.server --host 127.0.0.1 --port "${PORT:-8000}" --log-dir "${TMPDIR:-/tmp}/mlx-audio-logs" "$@"
