# MPC Sample Secrets — Nov 2026 promo: design

## Intent
A ~30 s vertical (1080×1920, 30 fps) promo for the MPC Sample Secrets living manual
(https://c1t1zen1.github.io/MPC-Sample-Secrets/), built from the Nov 2026 social post
script. Everything is CG: an accurate Blender replica of the Akai MPC Sample played by
cel-shaded anime hands. Pads light on every hit, the camera spins and dives around the
device, and the beat changes genre five times. A TTS narrator reads the script, and the
on-screen text matches the site's brand. Deliverables: the 30 s cut, hero stills and b-roll loops.

Goals: exciting, fun, fresh, informative; every pad light lands on the exact audio hit;
on brand. Non-goals: lip-synced character, real footage. Anti-goals: anything that looks
like a cheap template; text in the bottom 20 % (platform UI); third-party video clips.

## Decisions (and why)
- **Music is sequenced from the user's own material** (Matiere_Drum_Lab one-shots plus
  Matiere_ACE_Step drones/compositions) by our own Python sequencer. Every hit becomes an
  event in `music/events.json`, and the same events drive the pads, fingers and display, so
  sync is exact by construction. (The "MPC Sample file transfers" folder named in the request
  does not exist; the user chose this route.)
- **Device**: Blender model scaled to the official size, 194 W × 236 D × 50 H mm (Akai spec),
  laid out from the site's `ref/panel.js` (traced from the User Guide v1.3.0). Photos in `ref/`.
- **Hands**: built procedurally in Blender (not MANO: research-only licence), anime-styled,
  toon-shaded with inverted-hull outlines, rigged with per-finger IK.
- **Look**: device = faithful PBR materials under stylized brand lighting (red/amber rims on
  near-black) with a thin outline so it sits with the toon hands. EEVEE + compositor glare.
- **Text**: rendered in post with Pillow using the site fonts: Chakra Petch (display),
  JetBrains Mono (terminal / key chips), Space Grotesk (body). Palette from `ref/mpc.css`:
  void #050506, bg #09090b, ink #ece9e4, red #e4002b / #ff2a4f, amber #ffb000, orange #ff5a1f,
  blue #1f8fe5, green #39e08a, violet #b583ff, chassis #e3dfda, navy #1b2645. CRT scanlines.
- **Narration**: a locally run open TTS model, downloaded per the request; final pick by quality.

## Timeline (seconds; frames at 30 fps)
| # | t | genre / BPM | picture | on-screen text | VO line |
|---|---|---|---|---|---|
| S0 | 0.000–1.800 | silence, vinyl crackle, faint drone | macro: finger hovers over PAD 1; hit on 1.800 = hard cut | THIS $399 BOX HAS SECRETS | L01 |
| S1 | 1.800–7.133 | HIP-HOP 90 (BoomBap_90), 2 bars | bar 1 low-angle orbit, pads glowing; bar 2 STOP+ERASE → screenshot pop-up, riser | AKAI JUST OPENED THE DOOR → NEW IN FW 1.4: [STOP]+[ERASE] = SCREENSHOT | L02, L03 |
| S2 | 7.133–10.333 | LO-FI 75 (LofiDusty kit), tape-stop in | close on knobs: SHIFT+B3 flatten, twist K1; delay throw on snare | FLATTEN AN FX, STACK ANOTHER | L04 |
| S3 | 10.333–13.533 | AMBIENT: Matiere drone + Persian-scale santur-like melody | top-down slow spin; hold 16 LEVELS + turn encoder, scale names on display; melody on pads | 19 SCALES. NOW YOU'RE IN KEY. | L05 |
| S4 | 13.533–17.533 | GLITCH BASS 120 (bass only, stutters) | fast 360° orbit; holo cards orbit the device: custom OS, DOOM, Melodee, SampleBoot, SDK | CUSTOM OSES. DOOM. AKAI'S OWN SDK. | L06 |
| S5 | 17.533–23.533 | DEEP HOUSE 120, 3 bars | crane up, phone floats in showing the site scrolling, UPDATED note | THE LIVING MANUAL. UPDATED MONTHLY. | L07 |
| S6 | 23.533–27.267 | TECHNO 128.57 (14 frames/beat), 2 bars | snap zooms on kicks; MUTE drop; Flex Beat stutter; STOP STOP → hard silence | 128 COMBOS. EVERY ONE SOURCED. | L08 |
| S7 | 27.267–30.000 | silence → "hey" one-shot | end card over slow beauty orbit | MPC SAMPLE SECRETS · LINK IN BIO | L09 |

VO script (energetic, warm, clear; US English):
L01 "This box has secrets." · L02 "And Akai just opened the door." ·
L03 "New in one point four: Stop plus Erase. Instant screenshot." ·
L04 "Shift plus B3 flattens your effect, so you can stack another." ·
L05 "Hold Sixteen Levels and turn. Nineteen scales. Now you're in key." ·
L06 "Custom operating systems. DOOM. And Akai's own SDK." ·
L07 "It's all in MPC Sample Secrets, the living manual, updated every month." ·
L08 "A hundred and twenty-eight combos. Every one sourced." · L09 "Link in bio." · SFX "Hey!"

## Coordinate & naming contract (Blender, metres)
- Origin = centre of the device footprint on the desk; +X right (player's view), +Y toward the
  rear/screen, +Z up. Panel art (u, v) from `panel.js`: chassis u∈[80,820], v∈[60,932], v grows
  toward the player. Map: x = (u−450)·0.194/740, y = (496−v)·0.236/872, z = top surface.
- Everything under empty `MPC_Root`. Pads `Pad_01`…`Pad_16` (pad 1 bottom-left, rows go up:
  cols u = 310,402,494,586; rows v = 738,646,553,460 for pads 1–4, 5–8, 9–12, 13–16), origin at
  pad top centre. Pad light = the pad object's `color` (RGBA, animatable), read in the shader
  via Object Info → Color (rgb = colour × intensity). Same for buttons with LEDs, bank LEDs and meters.
- Buttons `Btn_<NAME>`: SAMPLE SEQ PADFX KNOBFX SHIFT PADBANK CHOP MUTE LOOP 16LEVELS SAMPLESELECT
  TAPTEMPO MINUS PLUS SAMPLERECORD SEQRECORD STOP PLAY ERASE NOTEREPEAT B1 B2 B3 (origin at top centre).
- Knobs `Knob_VOL`, `Knob_K1..K3`, `Encoder` rotate about local Z. `Fader_Cap` slides on local Y.
- `Display`: plane, UV 0–1 over the 4:3 screen, material `M_Display` with Image Texture node
  named `DisplayTex` (emission). LEDs: `Meter_L_1..6`, `Meter_R_1..6`, `BankLED_A..H`.
- Device file: `blender/mpc_device.blend`; control positions exported to `blender/device_map.json`.
- Hands file: `blender/hands.blend`; armatures `Rig_L`/`Rig_R`, meshes `Hand_L`/`Hand_R`, wrist
  controllers `Ctrl_L`/`Ctrl_R` (empties, world space), IK targets `IK_L_thumb|index|middle|ring|pinky`
  (empties, world space, unparented). Rest fingertip offsets (in Ctrl local space) exported to
  `blender/hand_rest.json`.

## Deliverables (`out/`)
- `MPC_Sample_Secrets_Nov2026_9x16.mp4` (1080×1920, 30 fps, H.264 + AAC, −14 LUFS), plus a
  no-text version and a no-VO version for re-editing.
- `hero/`: 5 stills (4:5, 9:16, 16:9, 1:1 crops) incl. one cover with the title.
- `broll/`: 6 clean loops (5–8 s): turntable spin, finger-drum close-up, knob macro, display
  close-up, top-down performance, pad light show; 9:16 and 16:9.
