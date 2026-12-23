"""Hero stills + b-roll loops from the animated promo scene (blender/promo.blend).

    Blender -b blender/promo.blend --python blender/render_extras.py -- hero            # all hero stills
    Blender -b blender/promo.blend --python blender/render_extras.py -- broll B1 916     # one clip, 9:16 (or 169)
    add  --pct 40  for a quick low-res check.
"""
import math
import os
import sys

import bpy
from mathutils import Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PCT = int(ARGS[ARGS.index("--pct") + 1]) if "--pct" in ARGS else 100
scene = bpy.context.scene
OB = bpy.data.objects
FPS = 30
r = scene.render

PADS = {i: OB["Pad_%02d" % i].matrix_world.translation.copy() for i in range(1, 17)}
CENTER = Vector((0, -0.005, 0.032))
PADC = (PADS[6] + PADS[11]) / 2
DISP = OB["Display"].matrix_world.translation.copy()
HAND_OBJS = [o for o in bpy.data.collections["Hands"].all_objects if o.type in ("MESH",)]


def fr(t):
    return t * FPS + 1.0


def smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


K1P = OB["Knob_K1"].matrix_world.translation.copy()
ENCP = OB["Encoder"].matrix_world.translation.copy()


def sph(target, az, el, R):
    az, el = math.radians(az), math.radians(el)
    return target + Vector((R * math.cos(el) * math.sin(az), -R * math.cos(el) * math.cos(az), R * math.sin(el)))


def new_cam(name, lens=40, fstop=4.0):
    cd = bpy.data.cameras.new(name)
    cd.sensor_fit = "AUTO"
    cd.lens = lens
    cd.clip_start = 0.005
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = fstop
    cam = OB.new(name, cd)
    scene.collection.objects.link(cam)
    cam.rotation_mode = "QUATERNION"
    return cam


def aim(cam, p, tgt, roll=0.0, focus=None):
    cam.location = p
    q = (tgt - p).normalized().to_track_quat("-Z", "Y")
    if roll:
        q = q @ Quaternion((0, 0, 1), math.radians(roll))
    cam.rotation_quaternion = q
    cam.data.dof.focus_distance = ((focus if focus is not None else tgt) - p).length


def use_cam(cam):
    scene.timeline_markers.clear()  # stop marker-bound camera switching
    scene.camera = cam


def set_res(w, h, samples=64, blur=True):
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, PCT
    scene.eevee.taa_render_samples = samples
    r.use_motion_blur = blur


def fcurves_of(idb):
    ad = idb.animation_data
    if not ad or not ad.action:
        return None
    act = ad.action
    if hasattr(act, "fcurves"):
        return act.fcurves
    for layer in act.layers:
        for strip in layer.strips:
            return strip.channelbag(ad.action_slot).fcurves
    return None


def drop_fcurve(idb, path):
    fcs = fcurves_of(idb)
    if fcs is None:
        return
    for fc in list(fcs):
        if fc.data_path == path:
            fcs.remove(fc)


def outline(k):
    for o in HAND_OBJS:
        if "Outline" in o.modifiers:
            drop_fcurve(o, 'modifiers["Outline"].thickness')
            o.modifiers["Outline"].thickness = 0.0007 * k
    OB["MPC_Root"]["outline"] = 0.6 + 0.6 * k
    if OB["MPC_Root"].animation_data:
        OB["MPC_Root"].animation_data_clear()


def hide_hands(flag=True):
    col = bpy.data.collections["Hands"]
    col.hide_render = flag
    for lc in scene.view_layers[0].layer_collection.children:
        if lc.collection == col:
            lc.exclude = flag
    for o in col.all_objects:
        o.hide_render = flag


# ----------------------------------------------------------------------------- hero stills
HEROES = [
    # name, t (s), size, az, el, R, target, lens, fstop, outline, hands
    ("hero_beauty_34", 19.05, (1080, 1350), 30, 30, 0.37, CENTER + Vector((0.0, 0.0, 0.006)), 45, 5.6, 1.0, False),
    ("hero_beauty_34_16x9", 19.05, (1920, 1080), 30, 25, 0.5, CENTER + Vector((0.0, 0.0, 0.012)), 42, 5.6, 1.0, False),
    ("hero_topdown", 12.1, (1080, 1350), 30, 86, 0.42, CENTER, 34, 4.0, 0.9, True),
    ("hero_topdown_9x16", 12.1, (1080, 1920), 30, 86, 0.46, CENTER, 34, 4.0, 0.9, True),
    ("hero_macro_strike", 2.98, (1080, 1350), 150, 14, 0.15, None, 55, 2.6, 0.6, True),
    ("hero_square", 22.4, (1080, 1080), -20, 62, 0.42, CENTER + Vector((0, 0, 0.01)), 36, 5.0, 1.0, True),
    ("hero_profile_16x9", 24.6, (1920, 1080), 96, 10, 0.4, CENTER + Vector((0, 0.0, 0.012)), 50, 6.0, 0.9, False),
    ("hero_cover_9x16", 19.05, (1080, 1920), 26, 36, 0.5, CENTER + Vector((0, 0.01, 0.07)), 40, 5.0, 1.0, False),
]


def render_heroes():
    os.makedirs(os.path.join(ROOT, "out/hero/raw"), exist_ok=True)
    cam = new_cam("CAM_HERO")
    use_cam(cam)
    for name, t, (w, h), az, el, R, tgt, lens, fst, ol, hands in HEROES:
        hide_hands(not hands)
        for pn in ("Phone", "PhoneScreen"):
            if pn in OB:
                OB[pn].animation_data_clear()
                OB[pn].hide_render = True
        f = int(round(fr(t)))
        scene.frame_set(f)
        if tgt is None:  # macro on the kick pad + finger
            tgt = PADS[1] + Vector((0.004, 0.0, 0.01))
        set_res(w, h, 96, blur=True)
        cam.data.lens = lens
        cam.data.dof.aperture_fstop = fst
        aim(cam, sph(tgt, az, el, R), tgt, focus=(PADS[1] + Vector((0, 0, 0.012))) if "macro" in name else PADC)
        outline(ol)
        r.filepath = os.path.join(ROOT, f"out/hero/raw/{name}.png")
        bpy.ops.render.render(write_still=True)
        print("hero", name)


# ----------------------------------------------------------------------------- b-roll
PALETTE = [(1.0, 0.69, 0.0), (0.89, 0.0, 0.17), (0.12, 0.56, 0.9), (0.71, 0.51, 1.0), (0.22, 0.88, 0.54), (1.0, 0.35, 0.12)]


def pad_chase(f0, n):
    """Seamless diagonal colour wave for the hands-free turntable (period = n frames)."""
    for i in range(1, 17):
        ob = OB["Pad_%02d" % i]
        ob.animation_data_clear()
        row, col = divmod(i - 1, 4)
        for k in range(n + 1):
            ph = (k / n + (row + col) / 8.0) % 1.0
            ci = int(ph * len(PALETTE)) % len(PALETTE)
            c = PALETTE[ci]
            pulse = 0.25 + 1.6 * max(0.0, math.cos(2 * math.pi * (k / n * 4 - (row + col) / 6))) ** 6
            ob.color = (c[0] * pulse, c[1] * pulse, c[2] * pulse, 1)
            ob.keyframe_insert("color", frame=f0 + k)


def broll(clip, aspect):
    w, h = (1080, 1920) if aspect == "916" else (1920, 1080)
    set_res(w, h, 48, blur=True)
    cam = new_cam("CAM_" + clip)
    use_cam(cam)
    out = os.path.join(ROOT, f"out/broll/frames/{clip}_{aspect}")
    os.makedirs(out, exist_ok=True)
    wide = aspect == "169"
    if clip == "B1":  # turntable, hands hidden, pad chase, static LCD
        hide_hands(True)
        f0, n = 1, 180
        pad_chase(f0, n)
        dn = bpy.data.materials["M_Display"].node_tree.nodes["DisplayTex"]
        dn.image = bpy.data.images.load(os.path.join(ROOT, "screens/display/lcd_0560.png"))  # deep-house SEQ page, still
        for k in range(n + 1):
            az = 360.0 * k / n
            aim(cam, sph(CENTER + Vector((0, 0, 0.01)), az, 27, 0.33 if not wide else 0.42), CENTER + Vector((0, 0, 0.01)))
            cam.data.lens = 34
            cam.keyframe_insert("location", frame=f0 + k)
            cam.keyframe_insert("rotation_quaternion", frame=f0 + k)
            cam.data.dof.keyframe_insert("focus_distance", frame=f0 + k)
        scene.frame_start, scene.frame_end = f0, f0 + n - 1
        outline(1.0)
    else:
        spec = {
            # clip: (t0, t1, camera fn(u) -> (pos, target, lens, focus), time-stretch)
            "B2": (17.6, 23.5, lambda u: (sph(PADC, -70 + 25 * u, 20, 0.24), PADC + Vector((0, 0, 0.006)), 45, PADC), 1),
            "B3": (7.15, 13.5, lambda u: (sph(K1P.lerp(ENCP, smooth(u)), 75 - 15 * u, 32, 0.17),
                                          K1P.lerp(ENCP, smooth(u)) + Vector((0, 0.01, 0)), 52, K1P.lerp(ENCP, smooth(u))), 1),
            "B4": (10.35, 17.5, lambda u: (sph(DISP, -12 + 24 * u, 36, 0.13 - 0.02 * u), DISP, 55, DISP), 1),
            "B5": (17.55, 25.5, lambda u: (sph(CENTER, 20 * u, 86, 0.44 if not wide else 0.34), CENTER, 34, PADC), 1),
            "B6": (17.55, 27.2, lambda u: (sph(PADC, -8 + 16 * u, 80, 0.2 if not wide else 0.16), PADC, 45, PADC), 1),
        }[clip]
        t0, t1, fn, stretch = spec
        if clip == "B6":
            hide_hands(True)
        f0, f1 = int(round(fr(t0))), int(round(fr(t1)))
        f0s, f1s = f0, f1
        for f in range(f0s, f1s + 1):
            u = (f - f0s) / max(1, f1s - f0s)
            p, tgt, lens, foc = fn(u)
            aim(cam, p, tgt, focus=foc)
            cam.data.lens = lens
            cam.keyframe_insert("location", frame=f)
            cam.keyframe_insert("rotation_quaternion", frame=f)
            cam.data.keyframe_insert("lens", frame=f)
            cam.data.dof.keyframe_insert("focus_distance", frame=f)
        scene.frame_start, scene.frame_end = f0s, f1s
        outline(0.8 if clip in ("B3", "B4") else 1.0)
        cam.data.dof.aperture_fstop = 3.2
    r.filepath = os.path.join(out, "f_")
    bpy.ops.render.render(animation=True)
    print("broll", clip, aspect, scene.frame_start, scene.frame_end)


if __name__ == "__main__":
    if ARGS and ARGS[0] == "hero":
        render_heroes()
    elif ARGS and ARGS[0] == "broll":
        broll(ARGS[1], ARGS[2])
