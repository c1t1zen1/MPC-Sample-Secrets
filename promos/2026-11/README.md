# MPC Sample Secrets — November 2026 promo

A 30-second, all-CG vertical spot for the [living manual](https://c1t1zen1.github.io/MPC-Sample-Secrets/), built from
[`brief/social-post-script-2026-11.md`](brief/social-post-script-2026-11.md).
It shows a Blender replica of the Akai MPC Sample, played by cel-shaded anime hands, through five genres in 30 seconds.
The music and the animation are driven by one event list, so every pad light and finger strike lands on its hit.

**Watch:** [MPC_Sample_Secrets_Nov2026_9x16.mp4](out/MPC_Sample_Secrets_Nov2026_9x16.mp4)

## Deliverables (`out/`)
| File | Use |
|---|---|
| [`MPC_Sample_Secrets_Nov2026_9x16.mp4`](out/MPC_Sample_Secrets_Nov2026_9x16.mp4) | The post: Reel / Short / TikTok / X video. 1080×1920, 30 fps, −14 LUFS |
| [`…_9x16_notext.mp4`](out/MPC_Sample_Secrets_Nov2026_9x16_notext.mp4) | Same cut without on-screen text, for in-app captions or a re-edit |
| [`…_9x16_noVO.mp4`](out/MPC_Sample_Secrets_Nov2026_9x16_noVO.mp4) | Text and music only, without the narrator |
| [`MPC_Sample_Secrets_Nov2026_captions.srt`](out/MPC_Sample_Secrets_Nov2026_captions.srt) | Closed captions for the narration |
| [`hero/`](out/hero/) | Stills (JPG and PNG): `hero_beauty_34` (4:5), `hero_beauty_34_16x9`, `hero_topdown` (4:5 and 9:16), `hero_macro_strike` (4:5), `hero_square` (1:1), `hero_profile_16x9`, `hero_cover_9x16` (+ `_title` version with the cover text) |
| [`broll/`](out/broll/) | Clean loops without text: turntable spin, finger-drum close-up, knob → encoder macro, display close-up, top-down performance, pad light show (9:16; the spin, top-down and light show also come in 16:9) |

## The cut
| Time | Genre | Picture | Text |
|---|---|---|---|
| 0:00 | Hook (silence + vinyl) | Fingers hover over PAD 1; the hit is a hard cut | THIS $399 BOX HAS SECRETS. |
| 0:01.8 | Hip-hop 90 (BoomBap kit + 808) | Low three-quarter view → top-down; STOP+ERASE takes a screenshot | AKAI JUST OPENED THE DOOR. / [STOP]+[ERASE] = SCREENSHOT |
| 0:07.1 | Lo-fi 75 (LofiDusty kit + chops), tape-stop in | Side close-up: SHIFT+B3 Flatten, then K1 twist (tape-delay throw) | FLATTEN AN FX, STACK ANOTHER. |
| 0:10.3 | Ambient (Matiere drone + F Persian santur) | Top-down spin: hold 16 LEVELS and roll the encoder through the scales, then play the melody | 19 SCALES. NOW YOU'RE IN KEY. |
| 0:13.5 | Glitch bass 120 (Matiere circuit-bent slices) | 360° orbit with holo cards from the Underground page; the LCD shows a SampleBoot-style menu | > CUSTOM OSes > DOOM. > AKAI'S OWN SDK. |
| 0:17.5 | Deep house 120 (DiscoFloor kit + stabs) | Crane shot; a phone shows the live site scrolling to the featured videos and the UPDATED note | THE LIVING MANUAL. UPDATED MONTHLY. |
| 0:23.5 | Techno 128.6 (Matiere kit + rumble) | Top-down snap zooms; MUTE drop (pad 1 turns red); Flex Beat stutter; STOP STOP | 128 COMBOS. EVERY ONE SOURCED. |
| 0:27.3 | Silence → "Hey!" | End card over a slow beauty orbit | MPC//SAMPLE SECRETS · LINK IN BIO |

## What's in this folder
| Folder | What |
|---|---|
| `brief/` | The script this was built from |
| `DESIGN.md` | Decisions, timeline, VO script, naming contract |
| `blender/` | Device and hands builders, the scene assembler, hero/b-roll renderer. `mpc_device.blend` (the MPC Sample model) and `hands.blend` (the rigged hands) are included, so you can open them straight in Blender |
| `music/` | The five-genre sequencer and its `out/events.json` (every hit, with the hand and finger that plays it) |
| `screens/` | The MPC's own LCD pages, and the live-site capture for the phone and holo cards |
| `overlay/` | Brand text renderer, vignette and scanline layers |
| `vo/` | Narrator: generation scripts, the final `aiden` and `bella` lines, and the designed voice that `nova` clones |
| `mix/` | Final mix with VO ducking, plus the cue and word timings |
| `edit/` | ffmpeg assembly, still finishing, captions, b-roll encode |
| `fonts/` | Chakra Petch, JetBrains Mono, Space Grotesk (SIL OFL, licences included) |
| `ref/` | Copies of the site's `panel.js`, `data.js` and `mpc.css` that the device builder reads |

Left out because the scripts make them again (about 8 GB): the 900-frame renders, LCD and overlay frame sequences,
b-roll frames, raw hero renders, site captures, `promo.blend`, audio stems and WAV mixes, and the raw TTS takes.
The product reference photos were also left out (they belong to Akai and Sound On Sound).

## Rebuild (from `promos/2026-11/`)
Needs macOS on Apple Silicon, [Blender 5.2](https://www.blender.org/download/), ffmpeg, [uv](https://docs.astral.sh/uv/),
and Google Drive for desktop with the `Matiere_Drum_Lab` and `Matiere_ACE_Step` folders
(found automatically, or set `MPC_DRIVE="/path/to/My Drive"`).

One-time setup:
```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/playwright install chromium
uv venv --python 3.12 vo/.venv && uv pip install --python vo/.venv/bin/python -r vo/requirements.txt
```

Build:
```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
.venv/bin/python -I music/build_music.py          # beat + events.json (Drum Lab + Matiere sources)
.venv/bin/python -I screens/capture_site.py       # live-site captures for the phone and holo cards
.venv/bin/python -I screens/build_display.py      # the MPC's LCD, per frame
.venv/bin/python -I mix/mix_final.py aiden        # narrator mix (or: bella)
vo/.venv/bin/python vo/word_times.py aiden        # word timings for the titles
.venv/bin/python -I overlay/build_overlay.py      # brand text, per frame
$B -b --factory-startup --python blender/build_scene.py   # scene + animation → blender/promo.blend
$B -b blender/promo.blend -a                      # 900 frames → renders/main (≈1.2 s/frame on an M5 Max)
edit/assemble.sh                                  # three MP4s
edit/render_extras_all.sh                         # hero stills + b-roll
```
To switch the narrator to the female voice, run `mix_final.py bella`, then `word_times.py bella`, then `build_overlay.py`, then `assemble.sh`.
To rebuild the model files themselves: `$B -b --factory-startup --python blender/build_device.py` and `… blender/build_hands.py`.
New narrator lines: see [`vo/README.md`](vo/README.md), or the general helper in [`../tools/`](../tools/).

## Sources and credits
- **Music:** sequenced from the `Matiere_Drum_Lab` one-shots: BoomBap_90, LofiDusty_80 (kit + chops), DiscoFloor_120, MatiereModPe_120, Miami808_128, UKGarage2Step_132 and LinnElectro_110. Textures come from `Matiere_ACE_Step`: drones E03/D01, P4Source F03 and CircuitBent R3. Subs, keys, stabs, the santur and the risers are small synths in `music/build_music.py`. The exact files used are listed in `music/out/events.json` → `samples_used`.
- **Narrator:** Qwen3-TTS 1.7B CustomVoice, speaker "aiden" (Apache-2.0), run locally through mlx-audio. Details are in [`vo/README.md`](vo/README.md).
- **Fonts:** Chakra Petch, JetBrains Mono and Space Grotesk (SIL OFL). Licences are in `fonts/`.
- **Device:** modelled from the site's `panel.js` layout (traced from the User Guide v1.3.0) at Akai's official 194 × 236 × 50 mm.
- **Hands:** built procedurally in Blender (`blender/build_hands.py`).

## Notes
- The "MPC Sample file transfers" folder named in the brief wasn't in Drive, so the beats were built from Drum Lab and Matiere instead.
- Audio was checked by measurement (loudness, spectrum, onset-vs-event sync), not by ear. Adjust levels in `music/build_music.py` (`hit(...)`/`place(...)` gains) if anything sticks out.
- The phone shot shows the site's featured-video grid, including third-party thumbnails. That matches the script's posting note ("just show the site playing them"); no clips from those videos are used.
- The 3D device carries the AKAI and MPC SAMPLE print, as the real unit does. Akai, MPC and MPC Sample are trademarks of inMusic Brands; this is an unofficial fan project.
