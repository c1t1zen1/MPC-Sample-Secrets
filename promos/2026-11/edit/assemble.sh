#!/bin/zsh
# Assemble the 30 s cut: render frames + vignette + brand text + CRT scanlines + mastered audio.
# Usage: edit/assemble.sh   (run from mpc-promo/)
set -e
O=out; mkdir -p $O
COMMON=(-framerate 30 -i renders/main/f_%04d.png -loop 1 -framerate 30 -i overlay/vignette.png)
ENC=(-c:v libx264 -preset slow -crf 15 -pix_fmt yuv420p -profile:v high -movflags +faststart -r 30 -c:a aac -b:a 320k -ar 48000 -shortest)
# 1) main: text + VO
ffmpeg -loglevel error -y "${COMMON[@]}" -framerate 30 -i overlay/frames/ov_%04d.png -loop 1 -framerate 30 -i overlay/scanlines.png -i mix/final_mix.wav \
  -filter_complex "[0][1]overlay=0:0:shortest=1[a];[a][2]overlay=0:0[b];[b][3]overlay=0:0:shortest=1,format=yuv420p[v]" \
  -map "[v]" -map 4:a "${ENC[@]}" $O/MPC_Sample_Secrets_Nov2026_9x16.mp4
# 2) no text (for re-editing / captions in-app)
ffmpeg -loglevel error -y "${COMMON[@]}" -loop 1 -framerate 30 -i overlay/scanlines.png -i mix/final_mix.wav \
  -filter_complex "[0][1]overlay=0:0:shortest=1[a];[a][2]overlay=0:0:shortest=1,format=yuv420p[v]" \
  -map "[v]" -map 3:a "${ENC[@]}" $O/MPC_Sample_Secrets_Nov2026_9x16_notext.mp4
# 3) text, music only (no narrator)
ffmpeg -loglevel error -y "${COMMON[@]}" -framerate 30 -i overlay/frames/ov_%04d.png -loop 1 -framerate 30 -i overlay/scanlines.png -i mix/music_only.wav \
  -filter_complex "[0][1]overlay=0:0:shortest=1[a];[a][2]overlay=0:0[b];[b][3]overlay=0:0:shortest=1,format=yuv420p[v]" \
  -map "[v]" -map 4:a "${ENC[@]}" $O/MPC_Sample_Secrets_Nov2026_9x16_noVO.mp4
ls -la $O/*.mp4
