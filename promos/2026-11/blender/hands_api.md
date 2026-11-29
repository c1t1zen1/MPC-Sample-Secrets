# Hands API: how to pose the promo hands

Build: `Blender -b --factory-startup --python build_hands.py` (≈6 s) → `hands.blend` + `hand_rest.json`.
Previews and accuracy test: `Blender -b hands.blend --python render_hand_previews.py` → `previews/hands_*.png`.

## What is in `hands.blend` (collection `Hands`)
| Object | What |
|---|---|
| `Rig_L`, `Rig_R` | Armatures at the world origin (identity). Bones: `hand` (wrist), `thumb|index|middle|ring|pinky.01-.03` |
| `Hand_L`, `Hand_R` | One SDF-meshed skin each (~180k verts), Armature modifier → `Outline` Solidify (inverted hull) |
| `Nails_L`, `Nails_R` | Separate nail plates, rigid to each `.03` bone, with their own thin hull |
| `Sleeve_L`, `Sleeve_R` | Black hoodie sleeve, red trim stripe, rigid to the `hand` bone (≈260 mm long, bends 10° down) |
| `Ctrl_L`, `Ctrl_R` | **World-space empties. The `hand` bone copies their full world transform (Copy Transforms).** |
| `IK_<L|R>_<finger>` | **Unparented world-space empties.** Each `.03` bone's tail (the fingertip) is IK-solved onto its target (chain 3) |

Append into the scene file:
```python
with bpy.data.libraries.load(".../blender/hands.blend", link=False) as (src, dst):
    dst.collections = ["Hands"]
scene.collection.children.link(bpy.data.collections["Hands"])
```

## Axes (Ctrl local space = hand space, see `hand_rest.json`)
- Origin = wrist joint centre. **+Y** = wrist → fingertips. **+Z** = out of the back of the hand.
  **+X** = Y × Z (right hand: toward the pinky; left hand: toward the thumb).
- Ctrl at identity = palm flat, fingers pointing +Y (away from a player at −Y), back of the hand up.
  That's the playing orientation for the device contract in DESIGN.md (player at −Y).
- Real size: wrist crease → middle fingertip = 186.5 mm.

## Posing (use `hands_pose.py`; it encodes all of the below)
```python
import sys; sys.path.append(BLENDER_DIR); import hands_pose as hp
R, L = hp.HandPoser("R"), hp.HandPoser("L")
M = R.ctrl_over(pad_top, "index", yaw=20, pitch=4, roll=6, hover=0.012)  # wrist that hovers index 12 mm above the pad
a = hp.strike_amount(t, t_hit)          # 0 rest · 1 on the pad · negative = little wind-up lift
M_used = R.pose(M, strikes={"index": (pad_top + Vector((0, 0, 0.001)), a)})
R.key(frame)                            # keys Ctrl location/rotation + all five IK targets
```
- **Every frame**, set the Ctrl, then set all five IK targets. Fingers that are not striking must be put
  back at their relaxed spot: `rest_target(M, finger) = M @ hover_tip` (from `hand_rest.json`).
  Targets are world-space and unparented, so they do **not** follow the Ctrl by themselves.
- **Strike contact point** = the pad's top surface + ~1 mm (+1.5 mm more for a shallow ~45° strike).
  The `.03` tail sits on the skin at the very tip of the finger axis.
- **Wrist dip (`follow=True`, default):** if a strike target is beyond 97 % of the finger's length,
  `pose()` slides the wrist toward the pad just enough to reach it, and returns the matrix it used.
  Measured over 120 random strikes (all 16 pads, all fingers, yaw 5–30°, pitch −4–8°, roll 0–8°,
  hover 8–16 mm): **max fingertip error 0.000 mm**. Without the dip it was p95 2.9 mm, max 4.1 mm,
  all from targets out of reach.
- Rotations: `ctrl_over(..., yaw, pitch, roll)` = yaw about world Z (+ turns the fingers toward −X),
  then pitch about the hand X (+ lifts the fingertips), then roll about the hand Y. Use yaw ≈ ±15–30°
  so the fingers converge toward the pad grid (left hand negative yaw, right hand positive).
- Key every frame (≈20 ms per frame to evaluate both hands). Strikes then land on exact frames, and
  `pose()` keeps successive wrist Eulers compatible, so keys never flip by 360°.
- Pole targets: none. Joints are hinge-locked (Y and Z locked on `.02`/`.03`; MCP flexes and spreads
  ±24°; Y locked) with flexion-only limits, so fingers can only bend the natural way.
- **Buttons:** the thumb chain (3 bones) reaches buttons on its own side: −X of the right hand,
  +X of the left. Use `ctrl_over(button_top, "thumb", ...)` and strike as usual. For knobs or the
  encoder, put thumb + index targets on opposite sides of the cap and rotate the Ctrl yaw about the
  knob axis.

## Look knobs (Value nodes inside each material)
Materials: `M_Skin_Toon`, `M_Nail_Toon`, `M_Sleeve_Toon`, `M_Trim_Toon`, all emission-based toon.
- `ToonThreshold` (0.42): the light luminance where lit flips to shadow. Tuned for a ~3.2 W/m² key sun.
  For other key strengths use roughly `0.13 × key strength`. Too few shadows → raise it; muddy → lower it.
- `TintAmount` (0.22 skin): how much coloured lights (red/amber rims) tint the flat colours.
- `RimStrength` (0.22 skin): thin warm rim on the lit silhouette.
- Painted layers: `blush` attribute (fingertips + PIP knuckles), nail `nail_hl` glint.
- **Colour management:** tuned for `view_transform = "Standard"` (output = exact hex colours). Under AgX
  the skin desaturates and lifts. If the device must render under AgX, render the hands in their own
  view layer with Standard, or accept the shift. Emission strength is 1.0, so a compositor glare
  threshold above 1.0 keeps the hands from blooming.
- **Outline width is in world units:** hands 0.70 mm (thinner toward the fingertips via the `outline_w`
  vertex group), nails 0.28 mm, sleeves 0.9 mm (`modifiers["Outline"].thickness`). Scale it per shot
  for a constant on-screen line, e.g. `0.0007 × camera_distance / 0.35 m`. Macro shots want ~0.45 mm,
  wide shots ~1.0 mm.

## Limits and gotchas
- No collision handling. Keep the hover at 8 mm or more, and keep wrists and sleeves clear of the
  chassis edges, knobs and the fader cap. The sleeve is rigid to the wrist (no elbow), so keep wrist
  pitch within about ±20° or the far end of the sleeve dips toward the desk.
- Two hands over a 4×4 grid crowd quickly. Give each hand about two columns, angle the wrists apart
  (yaw ±20–30°) and shift the Ctrl between strikes rather than reaching sideways with one finger.
- Mesh density: 180k skin verts per hand, ~360k with the hull. Renders in the test scene took 0.4–0.7 s
  per 1080×1350 frame at 64 EEVEE samples with both hands in view.
- The thumb hovers relaxed beside the index (slightly lower than the palm). For a thumb press, lower its
  target; its full length from the CMC joint (near the wrist) is 107 mm.
- `hand_rest.json` → per hand, per finger: `hover_tip` (Ctrl space), `root_joint`, `segment_lengths`,
  `reach_max`, `reach_comfort` [62 %, 95 % of length], `tip_radius`, plus `hover_lowest_fingertip_z`
  (≈ −0.066: the wrist sits ~66 mm above the fingertips in the hover pose).
