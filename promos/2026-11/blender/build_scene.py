"""MPC Sample Secrets promo: assemble + animate the whole 30 s scene from music/out/events.json.

    Blender -b --factory-startup --python blender/build_scene.py            # builds promo.blend
    Blender -b blender/promo.blend --python blender/build_scene.py -- --test 60,176,260,360,470,600,660,740,800,880

Frame f shows time t = (f - 1) / 30. Everything (pads, fingers, LCD, cameras) keys off the same event times.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.append(HERE)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

EV = json.load(open(os.path.join(ROOT, "music/out/events.json")))
DM = json.load(open(os.path.join(HERE, "device_map.json")))
FPS, NF = EV["fps"], int(EV["duration"] * EV["fps"])
SEC = {s["id"]: s for s in EV["sections"]}
EVENTS = EV["events"]


def fr(t):
    return t * FPS + 1.0


def tt(f):
    return (f - 1) / FPS


def V(x):
    return Vector(x)


def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)


def smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * u * (u * (6 * u - 15) + 10)


bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"

# =============================================================================== load + append
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "mpc_device.blend"))
scene = bpy.context.scene
with bpy.data.libraries.load(os.path.join(HERE, "hands.blend"), link=False) as (src, dst):
    dst.collections = ["Hands"]
scene.collection.children.link(bpy.data.collections["Hands"])
import hands_pose as hp  # noqa: E402  (needs the hand objects to exist)

for lc in scene.view_layers[0].layer_collection.children:
    if lc.name == "PreviewRig":
        lc.exclude = True
OB = bpy.data.objects

# darker pad rubber (the real pads are a deeper grey than the studio preview suggests)
for mname in ("M_Pad",):
    m = bpy.data.materials.get(mname)
    if m:
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                n.inputs["Base Color"].default_value = (*srgb("#3d4046"), 1)

# =============================================================================== render settings
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        scene.render.engine = eng
        break
    except TypeError:
        pass
r = scene.render
r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
r.fps = FPS
scene.frame_start, scene.frame_end = 1, NF
r.use_motion_blur = True
r.motion_blur_shutter = 0.3
ee = scene.eevee
ee.taa_render_samples = 40
for k, v in (("use_raytracing", True), ("use_shadows", True), ("shadow_ray_count", 2), ("use_gtao", True)):
    if hasattr(ee, k):
        setattr(ee, k, v)
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.view_settings.exposure = 0.0
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
r.image_settings.compression = 15
r.filepath = os.path.join(ROOT, "renders/main/f_")

# =============================================================================== world: void + brand glows
w = bpy.data.worlds.new("PromoWorld")
scene.world = w
w.use_nodes = True
nt = w.node_tree
nt.nodes.clear()
out = nt.nodes.new("ShaderNodeOutputWorld")
bg = nt.nodes.new("ShaderNodeBackground")
tc = nt.nodes.new("ShaderNodeTexCoord")


def glow_dir(direction, power, col, strength):
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    nt.links.new(tc.outputs["Generated"], dot.inputs[0])
    dot.inputs[1].default_value = Vector(direction).normalized()
    mx = nt.nodes.new("ShaderNodeMath")
    mx.operation = "MAXIMUM"
    nt.links.new(dot.outputs["Value"], mx.inputs[0])
    mx.inputs[1].default_value = 0
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    nt.links.new(mx.outputs[0], pw.inputs[0])
    pw.inputs[1].default_value = power
    mul = nt.nodes.new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    mul.inputs[0].default_value = (col[0] * strength, col[1] * strength, col[2] * strength)
    nt.links.new(pw.outputs[0], mul.inputs["Scale"])
    return mul


g1 = glow_dir((0.45, 0.85, 0.28), 5, srgb("#e4002b"), 0.3)
g2 = glow_dir((-0.85, -0.2, 0.3), 7, srgb("#ffb000"), 0.12)
g3 = glow_dir((0.0, 0.0, 1.0), 3, srgb("#1b2645"), 0.25)
a1 = nt.nodes.new("ShaderNodeVectorMath")
a1.operation = "ADD"
nt.links.new(g1.outputs[0], a1.inputs[0])
nt.links.new(g2.outputs[0], a1.inputs[1])
a2 = nt.nodes.new("ShaderNodeVectorMath")
a2.operation = "ADD"
nt.links.new(a1.outputs[0], a2.inputs[0])
nt.links.new(g3.outputs[0], a2.inputs[1])
a3 = nt.nodes.new("ShaderNodeVectorMath")
a3.operation = "ADD"
nt.links.new(a2.outputs[0], a3.inputs[0])
a3.inputs[1].default_value = srgb("#050506")
nt.links.new(a3.outputs[0], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 1.0
nt.links.new(bg.outputs[0], out.inputs[0])

STAGE = bpy.data.collections.new("Stage")
scene.collection.children.link(STAGE)


def link(o, coll=STAGE):
    for c in o.users_collection:
        c.objects.unlink(o)
    coll.objects.link(o)
    return o


def mat_emit(name, color, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes
    n.clear()
    o = n.new("ShaderNodeOutputMaterial")
    e = n.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color, 1)
    e.inputs["Strength"].default_value = strength
    m.node_tree.links.new(e.outputs[0], o.inputs[0])
    return m


# desk: deep gloss black with the site's faint 32-px grid
bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, 0))
desk = link(bpy.context.active_object)
desk.name = "Desk"
md = bpy.data.materials.new("M_Desk")
md.use_nodes = True
n = md.node_tree.nodes
L_ = md.node_tree.links
bsdf = n["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (*srgb("#08080a"), 1)
bsdf.inputs["Roughness"].default_value = 0.22
tco = n.new("ShaderNodeTexCoord")
sep = n.new("ShaderNodeSeparateXYZ")
md.node_tree.links.new(tco.outputs["Object"], sep.inputs[0])


def grid_axis(sock, cell=0.032, width=0.0009):
    m1 = n.new("ShaderNodeMath")
    m1.operation = "WRAP"
    L_.new(sock, m1.inputs[0])
    m1.inputs[1].default_value = 0
    m1.inputs[2].default_value = cell
    m2 = n.new("ShaderNodeMath")
    m2.operation = "LESS_THAN"
    L_.new(m1.outputs[0], m2.inputs[0])
    m2.inputs[1].default_value = width
    return m2


gx, gy = grid_axis(sep.outputs[0]), grid_axis(sep.outputs[1])
gm = n.new("ShaderNodeMath")
gm.operation = "MAXIMUM"
L_.new(gx.outputs[0], gm.inputs[0])
L_.new(gy.outputs[0], gm.inputs[1])
fade_r = n.new("ShaderNodeVectorMath")
fade_r.operation = "LENGTH"
L_.new(tco.outputs["Object"], fade_r.inputs[0])
fr_m = n.new("ShaderNodeMapRange")
L_.new(fade_r.outputs["Value"], fr_m.inputs[0])
fr_m.inputs[1].default_value = 0.15
fr_m.inputs[2].default_value = 0.9
fr_m.inputs[3].default_value = 1.0
fr_m.inputs[4].default_value = 0.0
gmul = n.new("ShaderNodeMath")
gmul.operation = "MULTIPLY"
L_.new(gm.outputs[0], gmul.inputs[0])
L_.new(fr_m.outputs[0], gmul.inputs[1])
L_.new(gmul.outputs[0], bsdf.inputs["Emission Strength"])
bsdf.inputs["Emission Color"].default_value = (0.035, 0.035, 0.045, 1)
desk.data.materials.append(md)

# out-of-focus neon bars far away (anime bokeh)
NEON = [("#e4002b", 30), ("#ffb000", 95), ("#e4002b", 150), ("#1f8fe5", 205), ("#ff5a1f", 260), ("#b583ff", 320)]
for i, (hx, ang) in enumerate(NEON):
    a = math.radians(ang)
    rr = 1.6 + 0.25 * (i % 2)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(rr * math.sin(a), rr * math.cos(a), 0.35 + 0.25 * (i % 3)))
    b = link(bpy.context.active_object)
    b.name = f"Neon_{i}"
    b.scale = (0.006, 0.006, 0.35 + 0.15 * (i % 2))
    b.rotation_euler = (0, 0, -a)
    b.data.materials.append(mat_emit(f"M_Neon_{i}", srgb(hx), 3.5))

# =============================================================================== lights
def add_light(name, kind, loc, rot_deg, energy, color, size=0.2, angle=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = color
    if kind == "AREA":
        ld.size = size
    if kind == "SUN" and angle is not None:
        ld.angle = math.radians(angle)
    if hasattr(ld, "use_shadow"):
        ld.use_shadow = True
    o = OB.new(name, ld)
    STAGE.objects.link(o)
    o.location = loc
    o.rotation_euler = [math.radians(a) for a in rot_deg]
    return o


KEY = add_light("Key", "SUN", (0, 0, 1), (48, 0, -32), 3.2, (1.0, 0.95, 0.88), angle=4)
RIM_R = add_light("RimRed", "AREA", (-0.32, 0.36, 0.26), (-62, 0, -138), 11, srgb("#ff2a4f"), size=0.35)
RIM_A = add_light("RimAmber", "AREA", (0.36, 0.32, 0.22), (-64, 0, 132), 6, srgb("#ffb000"), size=0.3)
FILL = add_light("FillBlue", "AREA", (0.3, -0.42, 0.12), (72, 0, 36), 3.5, srgb("#4f7bff"), size=0.5)


def track_light(o, tgt=(0, 0, 0.03)):
    c = o.constraints.new("TRACK_TO")
    e = OB.new(o.name + "_tgt", None)
    STAGE.objects.link(e)
    e.location = tgt
    c.target = e
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"


for o in (RIM_R, RIM_A, FILL):
    track_light(o)

# =============================================================================== display (LCD image sequence)
lcd = bpy.data.images.load(os.path.join(ROOT, "screens/display/lcd_0001.png"))
lcd.source = "SEQUENCE"
dn = bpy.data.materials["M_Display"].node_tree.nodes["DisplayTex"]
dn.image = lcd
dn.image_user.frame_duration = NF
dn.image_user.frame_start = 1
dn.image_user.frame_offset = 0
dn.image_user.use_auto_refresh = True

# =============================================================================== device animation
PADS = {int(k.split("_")[1]): V(v["top"]) for k, v in DM["pads"].items()}
BTNS = {k: V(v if isinstance(v, list) else v["top"]) for k, v in DM["buttons"].items()}
KN = DM["knobs"]
HIT_GAIN = 2.0
IDLE = 0.07

frames = np.arange(1, NF + 1)
T = (frames - 1) / FPS


def section_at(t):
    for s in EV["sections"]:
        if s["t0"] <= t < s["t1"]:
            return s
    return EV["sections"][-1]


pad_rgb = np.zeros((NF, 16, 3))
# idle glow in the section colour, alternating main/alt across the grid like an MPC pad colour layout
for i, t in enumerate(T):
    s = section_at(t)
    for p in range(16):
        c = np.array(s["color"] if (p // 4 + p % 4) % 2 == 0 else s["alt"])
        pad_rgb[i, p] = c * IDLE
alloff = [e for e in EVENTS if e["kind"] == "alloff"]
t_off = alloff[0]["t"] if alloff else 1e9
for i, t in enumerate(T):
    if t >= t_off:
        pad_rgb[i] = 0.0
    if t < SEC["S1"]["t0"]:
        pad_rgb[i] *= 0.35 + 0.65 * (t / SEC["S1"]["t0"]) ** 3
for e in EVENTS:
    if e["kind"] not in ("pad", "light"):
        continue
    if e["kind"] == "pad" and e.get("sound") in ("mute",):
        pass
    p = e["pad"] - 1
    inten = e.get("vel", e.get("intensity", 0.7))
    col = np.array(e.get("color", (1, 0.7, 0)))
    f0 = int(round(e["t"] * FPS))
    for k in range(0, int(0.7 * FPS)):
        fi = f0 + k
        if fi >= NF:
            break
        dt = k / FPS
        v = inten * HIT_GAIN * math.exp(-dt / 0.17)
        pad_rgb[fi, p] = np.maximum(pad_rgb[fi, p], col * v)
for e in EVENTS:
    if e["kind"] == "mute":
        for i, t in enumerate(T):
            if e["t0"] - 0.1 <= t < e["t1"]:
                pad_rgb[i, e["pad"] - 1] = np.array((0.89, 0.0, 0.17)) * 1.4

# pad presses from hand strikes
pad_press = np.zeros((NF, 16))
for e in EVENTS:
    if e["kind"] == "pad" and e.get("who") in ("L", "R"):
        for i, t in enumerate(T):
            a = hp.strike_amount(t, e["t"])
            if a > 0:
                pad_press[i, e["pad"] - 1] = max(pad_press[i, e["pad"] - 1], a)

for p in range(16):
    ob = OB["Pad_%02d" % (p + 1)]
    z0 = ob.location.z
    for i, f in enumerate(frames):
        ob.color = (*pad_rgb[i, p], 1.0)
        ob.keyframe_insert("color", frame=int(f))
        ob.location.z = z0 - 0.0012 * pad_press[i, p]
        ob.keyframe_insert("location", index=2, frame=int(f))
print("pads keyed")


# buttons: press travel along local -Z, LED glow while held
def hold_env(t, t0, hold, down=0.045, up=0.1):
    if t < t0 - down or t > t0 + hold + up:
        return 0.0
    if t < t0:
        return smooth((t - (t0 - down)) / down)
    if t <= t0 + hold:
        return 1.0
    return 1.0 - smooth((t - t0 - hold) / up)


BTN_LED = {"Btn_SHIFT": (0.89, 0.0, 0.17), "Btn_STOP": (1, 1, 1), "Btn_ERASE": (1, 1, 1), "Btn_MUTE": (0.3, 0.7, 1.0),
           "Btn_16LEVELS": (0.3, 0.7, 1.0), "Btn_PADFX": (1.0, 0.35, 0.12), "Btn_B3": (0, 0, 0)}
btn_ev = {}
for e in EVENTS:
    if e["kind"] == "button":
        btn_ev.setdefault(e["name"], []).append(e)
led_ev = [e for e in EVENTS if e["kind"] == "led"]
depsg = bpy.context.evaluated_depsgraph_get()
for name in set(list(btn_ev) + [e["name"] for e in led_ev]):
    ob = OB.get(name)
    if not ob:
        continue
    zax = ob.matrix_world.to_3x3() @ Vector((0, 0, 1))
    loc0 = ob.location.copy()
    for i, f in enumerate(frames):
        t = T[i]
        a = max([hold_env(t, e["t"], e["hold"]) for e in btn_ev.get(name, [])] + [0.0])
        ob.location = loc0 - zax * 0.001 * a
        ob.keyframe_insert("location", frame=int(f))
        led = 0.0
        for e in btn_ev.get(name, []):
            led = max(led, a * 2.2)
        for e in led_ev:
            if e["name"] == name and e["t0"] <= t <= e["t1"]:
                led = max(led, 1.6 + 0.6 * math.sin(t * 30))
        c = BTN_LED.get(name, (1, 1, 1))
        ob.color = (c[0] * led, c[1] * led, c[2] * led, 1)
        ob.keyframe_insert("color", frame=int(f))
print("buttons keyed")

# knobs + encoder rotation (clockwise = negative local Z)
for e in EVENTS:
    if e["kind"] not in ("knob", "encoder"):
        continue
    ob = OB[e["name"]]
    r0 = ob.rotation_euler.copy()
    for i, f in enumerate(frames):
        t = T[i]
        u = smooth((t - e["t0"]) / (e["t1"] - e["t0"]))
        deg = e["deg_from"] + (e["deg_to"] - e["deg_from"]) * u
        ob.rotation_euler = (r0.x, r0.y, r0.z - math.radians(deg - e["deg_from"]))
        if i % 1 == 0:
            ob.keyframe_insert("rotation_euler", index=2, frame=int(f))

# meters from the music bed RMS
try:
    import wave

    with wave.open(os.path.join(ROOT, "music/out/music_bed.wav")) as wf:
        sr, nch, sw = wf.getframerate(), wf.getnchannels(), wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    a = np.frombuffer(raw, dtype=np.uint8).reshape(-1, sw)
    if sw == 3:
        ints = (a[:, 0].astype(np.int32) | (a[:, 1].astype(np.int32) << 8) | (a[:, 2].astype(np.int32) << 16))
        ints = np.where(ints & 0x800000, ints - 0x1000000, ints)
        x = (ints / 8388608.0).reshape(-1, nch)
    else:
        x = np.frombuffer(raw, dtype=np.int16).reshape(-1, nch) / 32768.0
    hop = sr // FPS
    lev = np.zeros((NF, 2))
    for i in range(NF):
        seg = x[i * hop:(i + 1) * hop]
        if len(seg):
            lev[i] = 20 * np.log10(np.sqrt((seg ** 2).mean(0)) + 1e-9)
    # peak-hold-ish smoothing
    for i in range(1, NF):
        lev[i] = np.maximum(lev[i], lev[i - 1] - 2.2)
    thr = [-34, -26, -19, -13, -8, -4]
    cols = [(0.22, 0.88, 0.4)] * 4 + [(1.0, 0.78, 0.0), (0.95, 0.05, 0.1)]
    for side, ci in (("L", 0), ("R", 1)):
        segs = sorted([OB[f"Meter_{side}_{k}"] for k in range(1, 7)], key=lambda o: o.matrix_world.translation.y)
        for k, ob in enumerate(segs):
            for i, f in enumerate(frames):
                on = 1.0 if lev[i, ci] > thr[k] else 0.06
                c = cols[k]
                ob.color = (c[0] * on * 1.6, c[1] * on * 1.6, c[2] * on * 1.6, 1)
                ob.keyframe_insert("color", frame=int(f))
except Exception as ex:  # pragma: no cover
    print("meters skipped:", ex)
for name, c in (("BankLED_A", (1, 1, 1, 1)), ("Batt_LED", (0.22, 0.88, 0.54, 1)), ("Fader_LED", (0.7, 0.5, 1.0, 1))):
    if name in OB:
        OB[name].color = tuple(v * 1.2 if i < 3 else v for i, v in enumerate(c))
print("meters keyed")

# =============================================================================== hands choreography
POSER = {"L": hp.HandPoser("L"), "R": hp.HandPoser("R")}
STYLE = {"L": dict(yaw=-20, pitch=3, roll=-7, hover=0.013), "R": dict(yaw=20, pitch=3, roll=7, hover=0.013)}
HOME = {"L": (PADS[5] + PADS[6]) / 2 + Vector((0, -0.01, 0)), "R": (PADS[7] + PADS[8]) / 2 + Vector((0, -0.01, 0))}


def solve_two(side, tA, fA, tB, fB, hover=0.012, pitch=3, roll=None):
    """Wrist matrix that places two relaxed fingertips over two world targets (yaw aligned)."""
    P = POSER[side]
    ra, rb = P.hover_tip(fA), P.hover_tip(fB)
    d = (tB - tA)
    rv = (rb - ra)
    yaw = math.degrees(math.atan2(d.y, d.x) - math.atan2(rv.y, rv.x))
    yaw = (yaw + 180) % 360 - 180
    yaw = max(-80, min(80, yaw))
    roll = STYLE[side]["roll"] if roll is None else roll
    R = hp.rot(yaw, pitch, roll)
    off = R.to_3x3() @ ((ra + rb) / 2)
    loc = (tA + tB) / 2 + Vector((0, 0, hover)) - off
    return Matrix.Translation(loc) @ R


def pose_for(side, act, t):
    st = STYLE[side]
    if act["kind"] in ("strike", "press"):
        if act.get("with"):
            o = act["with"]
            return solve_two(side, o["target"], o["finger"], act["target"], act["finger"])
        return POSER[side].ctrl_over(act["target"], act["finger"], st["yaw"], st["pitch"], st["roll"], st["hover"])
    if act["kind"] == "hover":
        return POSER[side].ctrl_over(act["target"], act["finger"], st["yaw"] + 4, st["pitch"] + 4, st["roll"], 0.016)
    if act["kind"] == "twist":
        c, rad, phi = twist_geom(act, t)
        if act["finger"] == "thumb_on_rim":
            # index holds 16 LEVELS, thumb rides the encoder rim
            pA = act["hold_target"]
            pB = c + Vector((math.cos(phi) * rad, math.sin(phi) * rad, -0.002))
            return solve_two(side, pA, "index", pB, "thumb", hover=0.014)
        pT = c + Vector((math.cos(phi) * rad, math.sin(phi) * rad, -0.003))
        pI = c - Vector((math.cos(phi) * rad, math.sin(phi) * rad, 0.003))
        return solve_two(side, pT, "thumb", pI, "index", hover=0.01, pitch=-6)
    raise ValueError(act)


def twist_geom(act, t):
    e = act["ev"]
    k = KN[e["name"]]
    c = Vector(k["top"])
    rad = k["radius"] + 0.0015
    u = smooth((t - e["t0"]) / (e["t1"] - e["t0"]))
    deg = e["deg_from"] + (e["deg_to"] - e["deg_from"]) * u
    phi0 = math.radians(205 if act["finger"] != "thumb_on_rim" else 240)
    return c, rad, phi0 - math.radians(deg - e["deg_from"])


ACTS = {"L": [], "R": []}
for e in EVENTS:
    who = e.get("who")
    if who not in ("L", "R"):
        continue
    if e["kind"] == "pad":
        ACTS[who].append(dict(kind="strike", t=e["t"], finger=e["finger"], target=PADS[e["pad"]] + Vector((0, 0, 0.001)),
                              hold=0.03, pad=e["pad"]))
    elif e["kind"] == "button":
        ACTS[who].append(dict(kind="press", t=e["t"], finger=e["finger"], target=BTNS[e["name"]] + Vector((0, 0, 0.0008)),
                              hold=e["hold"], name=e["name"]))
    elif e["kind"] in ("knob", "encoder"):
        ACTS[who].append(dict(kind="twist", t=e["t0"], t1=e["t1"], finger="thumb_on_rim" if e["kind"] == "encoder" else "grip",
                              ev=e, hold_target=BTNS["Btn_16LEVELS"] + Vector((0, 0, 0.0008))))
    elif e["kind"] == "hover":
        ACTS[who].append(dict(kind="hover", t=e["t"], t_end=e["until"], finger=e["finger"], target=PADS[e["pad"]]))
for side in ACTS:
    ACTS[side].sort(key=lambda a: a["t"])
    # chords: a strike/press that happens while another press by the same hand is held → two-finger pose
    for a in ACTS[side]:
        for b in ACTS[side]:
            if b is a or b["kind"] != "press" or a["kind"] not in ("strike", "press"):
                continue
            if b["t"] < a["t"] <= b["t"] + b["hold"] and b["finger"] != a["finger"]:
                a["with"] = b
                b.setdefault("chord", []).append(a)


def window(a):
    if a["kind"] == "strike":
        return a["t"] - 0.09, a["t"] + 0.06
    if a["kind"] == "press":
        return a["t"] - 0.1, a["t"] + a["hold"] + 0.06
    if a["kind"] == "twist":
        return a["t"] - 0.14, a["t1"] + 0.08
    if a["kind"] == "hover":
        return a["t"], a["t_end"] - 0.1
    return a["t"], a["t"]


def lerp_M(A, B, u):
    la, qa, _ = A.decompose()
    lb, qb, _ = B.decompose()
    return Matrix.Translation(la.lerp(lb, u)) @ qa.slerp(qb, u).to_matrix().to_4x4()


def home_M(side, t):
    st = STYLE[side]
    M = POSER[side].ctrl_over(HOME[side], "middle", st["yaw"], st["pitch"] + 6, st["roll"], 0.03)
    return M


def retreat_M(side):
    st = STYLE[side]
    p = HOME[side] + Vector((0.05 if side == "R" else -0.05, -0.16, 0.06))
    return POSER[side].ctrl_over(p, "middle", st["yaw"] * 1.5, 10, st["roll"], 0.04)


T_RETREAT = SEC["S7"]["t0"] + 2.25


def wrist(side, t):
    acts = ACTS[side]
    # active window?
    cur = [a for a in acts if window(a)[0] <= t <= window(a)[1]]
    if cur:
        a = max(cur, key=lambda a: a["t"])
        # a held press that has chord strikes: blend toward the chord pose while those strikes happen
        if a["kind"] == "press" and a.get("chord"):
            for c in a["chord"]:
                if window(c)[0] - 0.08 <= t <= window(c)[1] + 0.05:
                    return pose_for(side, c, t)
            return pose_for(side, a, t) if not a.get("with") else pose_for(side, a, t)
        if a["kind"] == "press" and a.get("with") is None:
            holds = [b for b in acts if b["kind"] == "press" and b is not a and b["t"] <= t <= b["t"] + b["hold"]]
            if holds:
                return solve_two(side, holds[0]["target"], holds[0]["finger"], a["target"], a["finger"])
        return pose_for(side, a, t)
    prev = [a for a in acts if window(a)[1] < t]
    nxt = [a for a in acts if window(a)[0] > t]
    if side == "R" and t >= T_RETREAT - 0.4 and not nxt:
        Pm = pose_for(side, prev[-1], window(prev[-1])[1]) if prev else home_M(side, t)
        return lerp_M(Pm, retreat_M(side), smooth((t - (T_RETREAT - 0.4)) / 0.7))
    if not prev and not nxt:
        return home_M(side, t)
    if not prev:
        a = nxt[0]
        return lerp_M(home_M(side, t), pose_for(side, a, window(a)[0]), smooth(1 - (window(a)[0] - t) / 0.5))
    if not nxt:
        a = prev[-1]
        Pm = pose_for(side, a, window(a)[1])
        end = retreat_M(side) if t > SEC["S6"]["t1"] else home_M(side, t)
        return lerp_M(Pm, end, smooth((t - window(a)[1]) / 0.8))
    a, b = prev[-1], nxt[0]
    t0, t1 = window(a)[1], window(b)[0]
    PA, PB = pose_for(side, a, t0), pose_for(side, b, t1)
    gap = t1 - t0
    u = smooth((t - t0) / gap)
    M = lerp_M(PA, PB, u)
    if gap > 0.9:  # long gap: drift up to an idle hover in between
        mid = home_M(side, t)
        k = math.sin(math.pi * u) ** 2
        M = lerp_M(M, mid, 0.6 * k)
    # small lift arc while travelling
    lift = 0.012 * math.sin(math.pi * u) * min(1.0, gap / 0.35)
    return Matrix.Translation((0, 0, lift)) @ M


def strikes_at(side, t):
    out = {}
    for a in ACTS[side]:
        if a["kind"] == "strike":
            amt = hp.strike_amount(t, a["t"])
            if amt != 0:
                c = a["target"] - Vector((0, 0, 0.0012 * max(0, amt)))
                if a["finger"] not in out or abs(amt) > abs(out[a["finger"]][1]):
                    out[a["finger"]] = (c, amt)
        elif a["kind"] == "press":
            amt = hold_env(t, a["t"], a["hold"])
            if amt > 0:
                c = a["target"] - Vector((0, 0, 0.001 * amt))
                if a["finger"] not in out or amt > abs(out[a["finger"]][1]):
                    out[a["finger"]] = (c, amt)
        elif a["kind"] == "twist":
            t0, t1 = a["t"], a["t1"]
            g = hold_env(t, t0, t1 - t0, down=0.12, up=0.12)
            if g > 0:
                c, rad, phi = twist_geom(a, t)
                if a["finger"] == "thumb_on_rim":
                    out["index"] = (a["hold_target"] - Vector((0, 0, 0.001 * g)), g)
                    out["thumb"] = (c + Vector((math.cos(phi) * rad, math.sin(phi) * rad, -0.002)), g)
                else:
                    out["thumb"] = (c + Vector((math.cos(phi) * rad, math.sin(phi) * rad, -0.003)), g)
                    out["index"] = (c - Vector((math.cos(phi) * rad, math.sin(phi) * rad, 0.003)), g)
    return out


for side in ("L", "R"):
    P = POSER[side]
    ph = 0.0 if side == "L" else 1.7
    for i, f in enumerate(frames):
        t = T[i]
        M = wrist(side, t)
        S = strikes_at(side, t)
        if not S:
            M = Matrix.Translation((0, 0, 0.0016 * math.sin(2 * math.pi * 0.6 * t + ph))) @ M
        if side == "R" and t < SEC["S1"]["t0"]:  # nervous hover tremble in the hook
            M = Matrix.Translation((0.0004 * math.sin(t * 23), 0.0003 * math.sin(t * 17 + 1), 0.0008 * math.sin(t * 9))) @ M
        P.pose(M, S)
        P.key(int(f))
print("hands keyed")

# =============================================================================== holo cards (S4) + phone (S5)
CARD_DIR = os.path.join(ROOT, "screens/site")
CARDS = ["card_03_REPLACEMENT_OSES.png", "card_05_BOOT_MENUS_GAMES__DEV.png", "card_01_DEV_ENHANCEMENTS_BETA.png",
         "card_02_INMUSIC_ON_GITHUB.png"]
HOLO = bpy.data.collections.new("Holo")
scene.collection.children.link(HOLO)
s4 = SEC["S4"]
for i, fn in enumerate(CARDS):
    img = bpy.data.images.load(os.path.join(CARD_DIR, fn))
    w_, h_ = img.size
    width = 0.13
    height = width * h_ / w_
    if height > 0.17:
        height = 0.17
        width = height * w_ / h_
    bpy.ops.mesh.primitive_plane_add(size=1)
    pl = link(bpy.context.active_object, HOLO)
    pl.name = f"Holo_{i}"
    pl.scale = (width, height, 1)
    bpy.ops.object.transform_apply(scale=True)
    m = bpy.data.materials.new(f"M_Holo_{i}")
    m.use_nodes = True
    nn = m.node_tree.nodes
    nn.clear()
    o = nn.new("ShaderNodeOutputMaterial")
    tex = nn.new("ShaderNodeTexImage")
    tex.image = img
    em = nn.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.35
    tr = nn.new("ShaderNodeBsdfTransparent")
    mix = nn.new("ShaderNodeMixShader")
    # scanline + flicker mask
    tcn = nn.new("ShaderNodeTexCoord")
    wave = nn.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    wave.inputs["Scale"].default_value = 60
    m.node_tree.links.new(tcn.outputs["UV"], wave.inputs["Vector"])
    mr = nn.new("ShaderNodeMapRange")
    m.node_tree.links.new(wave.outputs["Fac"], mr.inputs[0])
    mr.inputs[3].default_value = 0.55
    mr.inputs[4].default_value = 0.92
    m.node_tree.links.new(tex.outputs["Color"], em.inputs["Color"])
    m.node_tree.links.new(mr.outputs[0], mix.inputs["Fac"])
    m.node_tree.links.new(tr.outputs[0], mix.inputs[1])
    m.node_tree.links.new(em.outputs[0], mix.inputs[2])
    m.node_tree.links.new(mix.outputs[0], o.inputs[0])
    pl.data.materials.append(m)
    # orbit: radius 0.2 m, facing outward, popping in on the bass
    base = math.radians(90 * i + 20)
    t_in = s4["t0"] + 0.15 * i
    for f in range(int(fr(s4["t0"])) - 2, int(fr(s4["t1"])) + 3):
        t = tt(f)
        ang = base + 1.1 * (t - s4["t0"])
        rad = 0.23
        z = 0.1 + 0.012 * math.sin(2.1 * t + i)
        pl.location = (rad * math.sin(ang), rad * math.cos(ang), z)
        pl.rotation_euler = (math.radians(80), 0, -ang + math.pi)
        k = smooth((t - t_in) / 0.18) * (1 - smooth((t - (s4["t1"] - 0.12)) / 0.12))
        glitch = any(e["kind"] == "pad" and e.get("sound") == "glitch" and 0 <= t - e["t"] < 0.05 for e in EVENTS)
        sc = k * (1.0 if not glitch else 1.06)
        pl.scale = (sc, sc if not glitch else sc * 0.94, sc)
        pl.hide_render = k <= 0.001
        pl.keyframe_insert("location", frame=f)
        pl.keyframe_insert("rotation_euler", frame=f)
        pl.keyframe_insert("scale", frame=f)
        pl.keyframe_insert("hide_render", frame=f)
    for f in (1, int(fr(s4["t0"])) - 3, int(fr(s4["t1"])) + 4, NF):
        pl.hide_render = not (int(fr(s4["t0"])) - 2 <= f <= int(fr(s4["t1"])) + 3)
        pl.keyframe_insert("hide_render", frame=f)

# phone with the live site scrolling
s5 = SEC["S5"]
PH_W, PH_H, PH_D = 0.0715, 0.1468, 0.0078
bpy.ops.mesh.primitive_cube_add(size=1)
phone = link(bpy.context.active_object)
phone.name = "Phone"
phone.scale = (PH_W, PH_H, PH_D)
bpy.ops.object.transform_apply(scale=True)
bv = phone.modifiers.new("Bevel", "BEVEL")
bv.width = 0.0085
bv.segments = 8
bv.limit_method = "NONE"
mph = bpy.data.materials.new("M_PhoneBody")
mph.use_nodes = True
pb = mph.node_tree.nodes["Principled BSDF"]
pb.inputs["Base Color"].default_value = (*srgb("#16161a"), 1)
pb.inputs["Metallic"].default_value = 0.8
pb.inputs["Roughness"].default_value = 0.25
phone.data.materials.append(mph)
bpy.ops.mesh.primitive_plane_add(size=1)
scr = link(bpy.context.active_object)
scr.name = "PhoneScreen"
scr.scale = (PH_W - 0.004, PH_H - 0.004, 1)
bpy.ops.object.transform_apply(scale=True)
scr.location = (0, 0, PH_D / 2 + 0.0002)
scr.parent = phone
site = bpy.data.images.load(os.path.join(CARD_DIR, "phone_index_full.png"))
msc = bpy.data.materials.new("M_PhoneScreen")
msc.use_nodes = True
sn = msc.node_tree.nodes
sn.clear()
so = sn.new("ShaderNodeOutputMaterial")
stc = sn.new("ShaderNodeTexCoord")
smap = sn.new("ShaderNodeMapping")
stx = sn.new("ShaderNodeTexImage")
stx.image = site
stx.extension = "CLIP"
sem = sn.new("ShaderNodeEmission")
sem.inputs["Strength"].default_value = 1.15
msc.node_tree.links.new(stc.outputs["UV"], smap.inputs["Vector"])
msc.node_tree.links.new(smap.outputs["Vector"], stx.inputs["Vector"])
msc.node_tree.links.new(stx.outputs["Color"], sem.inputs["Color"])
msc.node_tree.links.new(sem.outputs[0], so.inputs[0])
scr.data.materials.append(msc)
SW_, SH_ = site.size
win = (SW_ * (PH_H - 0.004) / (PH_W - 0.004)) / SH_
smap.inputs["Scale"].default_value[1] = win
# scroll keys: top → UPDATED note → featured grid
SCROLL = [(s5["t0"] + 0.0, 0), (s5["t0"] + 1.0, 0), (s5["t0"] + 2.0, 1350), (s5["t0"] + 3.0, 1350), (s5["t0"] + 4.3, 3500),
          (s5["t1"], 3700)]
for tk, px in SCROLL:
    off = px / SH_
    smap.inputs["Location"].default_value[1] = 1 - win - off
    smap.inputs["Location"].keyframe_insert("default_value", index=1, frame=int(fr(tk)))
PH_POS = Vector((0.155, 0.055, 0.145))
for f in range(1, NF + 1):
    t = tt(f)
    kin = smooth((t - s5["t0"]) / 0.45)
    kout = smooth((t - (s5["t1"] - 0.25)) / 0.25)
    vis = kin * (1 - kout)
    phone.location = PH_POS + Vector((0.25 * (1 - kin) + 0.2 * kout, 0.05 * (1 - kin), 0.01 * math.sin(1.3 * t)))
    phone.rotation_euler = (math.radians(72 + 4 * math.sin(0.9 * t)), math.radians(-4), math.radians(38 - 70 * (1 - kin) + 60 * kout))
    phone.hide_render = vis <= 0.001
    scr.hide_render = phone.hide_render
    if s5["t0"] - 0.1 <= t <= s5["t1"] + 0.1 or f in (1, NF) or abs(t - s5["t0"] + 0.15) < 0.04 or abs(t - s5["t1"] - 0.15) < 0.04:
        phone.keyframe_insert("location", frame=f)
        phone.keyframe_insert("rotation_euler", frame=f)
        phone.keyframe_insert("hide_render", frame=f)
        scr.keyframe_insert("hide_render", frame=f)

# =============================================================================== cameras (one per shot, bound to markers)
CENTER = Vector((0, -0.005, 0.032))
PADC = (PADS[6] + PADS[11]) / 2
DISP = V(DM["display"]["center"])


def sph(target, az, el, R):
    az, el = math.radians(az), math.radians(el)
    return target + Vector((R * math.cos(el) * math.sin(az), -R * math.cos(el) * math.cos(az), R * math.sin(el)))


def look(cam_pos, target, roll=0.0):
    d = (target - cam_pos).normalized()
    q = d.to_track_quat("-Z", "Y")
    if roll:
        q = q @ Quaternion((0, 0, 1), math.radians(roll))
    return q


def kick_punch(t, times, amt, tau=0.09):
    v = 0.0
    for k in times:
        if 0 <= t - k < 0.5:
            v = max(v, amt * math.exp(-(t - k) / tau))
    return v


def shake(t, amp, seed=0.0):
    return Vector((amp * math.sin(t * 37 + seed) * math.sin(t * 13 + 2 * seed), amp * math.sin(t * 29 + 3 * seed),
                   amp * 0.7 * math.sin(t * 41 + seed)))


tech_kicks = [e["t"] for e in EVENTS if e["kind"] == "pad" and e["section"] == "S6" and e.get("sound") == "kick"]
house_kicks = [e["t"] for e in EVENTS if e["kind"] == "pad" and e["section"] == "S5" and e.get("sound") == "kick"]
t_shot = [e["t"] for e in EVENTS if e["kind"] == "ui" and e["screen"] == "screenshot"][0]
t_hit = SEC["S1"]["t0"]
t_stop = [e["t"] for e in EVENTS if e["kind"] == "button" and e["name"] == "Btn_STOP" and e["section"] == "S6"]


def SHOT_S0(t, u):
    # side-on macro from the left so the hand never sits between lens and pad
    tgt = PADS[1] + Vector((0.002, 0.0, 0.009))
    p = sph(tgt, 160 + 6 * u, 20 - 4 * u, 0.17 - 0.04 * smooth(u)) + shake(t, 0.0004)
    tip = OB["IK_R_index"].matrix_world.translation if False else tgt + Vector((0, 0, 0.006))
    return p, tgt, 2, 50, (p - tip).length, 4.0


def SHOT_S1a(t, u):
    tgt = CENTER + Vector((0, -0.005, -0.004))
    p = sph(tgt, -66 + 18 * smooth(u), 26 + 6 * u, 0.42 - 0.06 * u)
    p += shake(t, 0.006 * math.exp(-(t - t_hit) / 0.25) + 0.0007)
    return p, tgt, -6 + 8 * u, 30, (p - PADC).length, 3.6


def SHOT_S1b(t, u):
    z = smooth((t - t_shot + 0.08) / 0.12) * (1 - smooth((t - t_shot - 0.45) / 0.35))
    tgt = CENTER.lerp(DISP, 0.25 + 0.55 * z)
    whip = smooth((u - 0.86) / 0.14)
    p = sph(tgt, 12 - 30 * u - 55 * whip, 64 + 10 * u - 6 * z, 0.4 - 0.11 * z)
    return p, tgt, 0, 34, (p - tgt).length, 4.5


def SHOT_S2(t, u):
    # high over the left shoulder: SHIFT (left thumb) + B3 (right index) both read, then the K1 twist by the TAPE DELAY page
    rack = smooth((t - (SEC["S2"]["t0"] + 0.47)) / 0.4)
    focus_pt = BTNS["Btn_B3"].lerp(V(KN["Knob_K1"]["top"]), rack)
    tgt = Vector((-0.004, 0.06, 0.036))
    p = sph(tgt, -30 - 12 * u, 58 + 5 * u, 0.27 - 0.04 * u) + shake(t, 0.0005, 2)
    return p, tgt, 4 - 2 * u, 40, (p - focus_pt).length, 4.5


def SHOT_S3(t, u):
    tgt = CENTER + Vector((0, -0.01, 0))
    p = sph(tgt, 0 + 75 * smooth(u), 84, 0.43 - 0.06 * u)
    return p, tgt, 0, 34, (p - PADC).length, 3.4


def SHOT_S4(t, u):
    tgt = CENTER + Vector((0, 0, 0.03))
    jumps = sum(1 for e in EVENTS if e["kind"] == "pad" and e.get("sound") == "glitch" and SEC["S4"]["t0"] <= e["t"] <= t)
    az = 70 + 300 * u + 4 * (jumps % 3)
    p = sph(tgt, az, 34 + 8 * math.sin(u * math.pi), 0.6 - 0.05 * math.sin(u * math.pi))
    return p, tgt, 4 * math.sin(u * 6.28), 26, (p - CENTER).length, 5.6


def SHOT_S5a(t, u):
    tgt = CENTER + Vector((0.09, 0.03, 0.035))
    p = sph(tgt, 72 - 50 * smooth(u), 14 + 22 * smooth(u), 0.58 - 0.07 * u)
    p += Vector((0, 0, 0.002)) * kick_punch(t, house_kicks, 1.0)
    return p, tgt, -3, 30, (p - CENTER).length, 4.5


def SHOT_S5b(t, u):
    pull = smooth(u)
    # phone sits in the lower two-thirds so the titles above stay clean
    tgt = (PH_POS + Vector((0, 0, 0.032))).lerp(CENTER + Vector((0.05, 0.01, 0.025)), pull)
    p = sph(tgt, 46 + 14 * pull, 18 + 18 * pull, 0.25 + 0.3 * pull)
    focus = (PH_POS if pull < 0.45 else PADC)
    return p, tgt, 3 - 6 * pull, 40, (p - focus).length, 2.8


def SHOT_S6a(t, u):
    m = [e for e in EVENTS if e["kind"] == "mute"][0]
    mz = smooth((t - m["t0"] + 0.1) / 0.2) * (1 - smooth((t - m["t1"]) / 0.1))
    tgt = PADC.lerp(PADS[1], 0.6 * mz) + Vector((0, 0.01, 0.004))
    p = sph(tgt, -24 + 40 * u, 74 + 6 * mz, 0.36 - 0.13 * mz) + shake(t, 0.0011)
    foc = 32 + 10 * kick_punch(t, tech_kicks, 1.0) * (1 - mz)
    return p, tgt, 4 * math.sin(t * 2), foc, (p - tgt).length, 3.4


def SHOT_S6b(t, u):
    push = smooth((t - (t_stop[0] - 0.35)) / 0.4)
    tgt = ((PADS[13] + PADS[14]) / 2).lerp(BTNS["Btn_STOP"], push) + Vector((0, 0, 0.004))
    p = sph(tgt, 98 - 26 * push, 22 + 18 * push, 0.34 - 0.15 * push) + shake(t, 0.0014)
    foc = 32 + 9 * kick_punch(t, tech_kicks, 1.0)
    return p, tgt, -6 + 10 * push, foc, (p - tgt).length, 3.2


def SHOT_S7(t, u):
    tgt = CENTER + Vector((0, 0.01, 0.055))
    p = sph(tgt, 34 - 18 * u, 32, 0.6 - 0.05 * u)
    return p, tgt, 0, 36, (p - PADC).length, 4.5


SHOTS = [("CAM_S0", 0.0, SEC["S1"]["t0"], SHOT_S0, 0.45),
         ("CAM_S1a", SEC["S1"]["t0"], SEC["S1"]["t0"] + 8 * 60 / 90 / 2, SHOT_S1a, 0.8),
         ("CAM_S1b", SEC["S1"]["t0"] + 8 * 60 / 90 / 2, SEC["S1"]["t1"], SHOT_S1b, 0.8),
         ("CAM_S2", SEC["S2"]["t0"], SEC["S2"]["t1"], SHOT_S2, 0.5),
         ("CAM_S3", SEC["S3"]["t0"], SEC["S3"]["t1"], SHOT_S3, 0.8),
         ("CAM_S4", SEC["S4"]["t0"], SEC["S4"]["t1"], SHOT_S4, 1.0),
         ("CAM_S5a", SEC["S5"]["t0"], SEC["S5"]["t0"] + 3.0, SHOT_S5a, 1.0),
         ("CAM_S5b", SEC["S5"]["t0"] + 3.0, SEC["S5"]["t1"], SHOT_S5b, 0.7),
         ("CAM_S6a", SEC["S6"]["t0"], SEC["S6"]["t0"] + 8 * 60 / SEC["S6"]["bpm"] / 2, SHOT_S6a, 0.7),
         ("CAM_S6b", SEC["S6"]["t0"] + 8 * 60 / SEC["S6"]["bpm"] / 2, SEC["S6"]["t1"], SHOT_S6b, 0.6),
         ("CAM_S7", SEC["S7"]["t0"], SEC["S7"]["t1"], SHOT_S7, 1.0)]

CAMS = bpy.data.collections.new("Cameras")
scene.collection.children.link(CAMS)
scene.timeline_markers.clear()
outline_keys = []
for name, t0, t1, fn, outline in SHOTS:
    cd = bpy.data.cameras.new(name)
    cd.sensor_fit = "AUTO"
    cd.sensor_width = 36
    cd.clip_start = 0.005
    cd.clip_end = 20
    cd.dof.use_dof = True
    cam = OB.new(name, cd)
    CAMS.objects.link(cam)
    cam.rotation_mode = "QUATERNION"
    f0, f1 = int(round(fr(t0))), int(round(fr(t1)))
    for f in range(f0 - 1, f1 + 2):
        t = tt(f)
        u = (t - t0) / max(1e-6, (t1 - t0))
        p, tgt, roll, foc, fd, fst = fn(t, u)
        cam.location = p
        cam.rotation_quaternion = look(p, tgt, roll)
        cd.lens = foc
        cd.dof.focus_distance = fd
        cd.dof.aperture_fstop = fst
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cd.keyframe_insert("lens", frame=f)
        cd.dof.keyframe_insert("focus_distance", frame=f)
        cd.dof.keyframe_insert("aperture_fstop", frame=f)
    mk = scene.timeline_markers.new(name, frame=f0)
    mk.camera = cam
    outline_keys.append((f0, f1, outline))
scene.camera = OB["CAM_S0"]

# outline width per shot (world units; macro thinner)
for oname in ("Hand_L", "Hand_R", "Sleeve_L", "Sleeve_R"):
    ob = OB.get(oname)
    if not ob or "Outline" not in ob.modifiers:
        continue
    mod = ob.modifiers["Outline"]
    base = mod.thickness
    for f0, f1, k in outline_keys:
        mod.thickness = base * (k / 0.7)
        mod.keyframe_insert("thickness", frame=f0)
        mod.keyframe_insert("thickness", frame=max(f0, f1 - 1))
root = OB["MPC_Root"]
for f0, f1, k in outline_keys:
    root["outline"] = 0.6 + 0.6 * k
    root.keyframe_insert('["outline"]', frame=f0)
    root.keyframe_insert('["outline"]', frame=max(f0, f1 - 1))

# =============================================================================== compositor: bloom
try:
    if hasattr(scene, "compositing_node_group"):
        ng = bpy.data.node_groups.new("PromoComp", "CompositorNodeTree")
        scene.compositing_node_group = ng
        rl = ng.nodes.new("CompositorNodeRLayers")
        gl = ng.nodes.new("CompositorNodeGlare")
        go = ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        out_n = ng.nodes.new("NodeGroupOutput")
    else:
        scene.use_nodes = True
        ng = scene.node_tree
        ng.nodes.clear()
        rl = ng.nodes.new("CompositorNodeRLayers")
        gl = ng.nodes.new("CompositorNodeGlare")
        out_n = ng.nodes.new("CompositorNodeComposite")
    for k, v in (("glare_type", "BLOOM"), ("quality", "HIGH"), ("threshold", 1.05), ("size", 7), ("mix", 0.0)):
        if hasattr(gl, k):
            try:
                setattr(gl, k, v)
            except Exception:
                pass
    for sock, v in (("Threshold", 1.4), ("Strength", 0.55), ("Size", 0.55), ("Smoothness", 0.2), ("Saturation", 1.1)):
        if sock in gl.inputs:
            try:
                gl.inputs[sock].default_value = v
            except Exception:
                pass
    for sock, opts in (("Type", ("BLOOM", "Bloom")), ("Quality", ("HIGH", "High"))):
        if sock in gl.inputs:
            for o_ in opts:
                try:
                    gl.inputs[sock].default_value = o_
                    break
                except Exception:
                    pass
    print("glare type:", gl.inputs["Type"].default_value if "Type" in gl.inputs else "?")
    ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
    ng.links.new(gl.outputs["Image"], out_n.inputs[0])
    print("compositor bloom ok")
except Exception as ex:  # pragma: no cover
    print("compositor skipped:", ex)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "promo.blend"), compress=False)
print("saved promo.blend")

# =============================================================================== optional test stills
if "--test" in ARGS:
    flist = [int(x) for x in ARGS[ARGS.index("--test") + 1].split(",")]
    os.makedirs(os.path.join(ROOT, "renders/test"), exist_ok=True)
    r.resolution_percentage = int(ARGS[ARGS.index("--pct") + 1]) if "--pct" in ARGS else 50
    for f in flist:
        scene.frame_set(f)
        for mk in sorted(scene.timeline_markers, key=lambda m: m.frame):
            if mk.frame <= f:
                scene.camera = mk.camera
        r.filepath = os.path.join(ROOT, f"renders/test/t_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        print("rendered test", f)
