"""Preview renders + IK accuracy test for hands.blend.
  Blender -b hands.blend --python render_hand_previews.py [-- only=a,b,c,d] [-- test]
Writes previews/hands_{a_hover,b_strike,c_side,d_closeup}.png and prints fingertip errors."""
import bpy, math, os, sys, time, random
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)
import hands_pose as hp

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ONLY = None
for a in argv:
    if a.startswith("only="): ONLY = set(a[5:].split(","))
OUT = os.path.join(HERE, "previews"); os.makedirs(OUT, exist_ok=True)
scene = bpy.context.scene

def srgb(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple([(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c] + [1.0])

def mat(name, hexcol, rough=0.6, emit=None, estr=0.0):
    m = bpy.data.materials.new(name)
    if m.node_tree is None: m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = srgb(hexcol)
    bsdf.inputs["Roughness"].default_value = rough
    if emit:
        bsdf.inputs["Emission Color"].default_value = srgb(emit); bsdf.inputs["Emission Strength"].default_value = estr
    return m

# ---------------- dummy pad grid ----------------
PITCH, PAD, TOP = 0.0242, 0.0205, 0.009
def pad_center(n):  # 1-based, pad 1 bottom-left (nearest the player at -Y)
    c, r = (n - 1) % 4, (n - 1) // 4
    return Vector(((c - 1.5) * PITCH, (r - 1.5) * PITCH, TOP))

coll = bpy.data.collections.new("PreviewSet"); scene.collection.children.link(coll)
def add_box(name, size, loc, m, bevel=0.0):
    me = bpy.data.meshes.new(name)
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); coll.objects.link(o)
    o.scale = size; o.location = loc; o.data.materials.append(m)
    if bevel:
        b = o.modifiers.new("Bevel", "BEVEL"); b.width = bevel; b.segments = 4; b.affect = "EDGES"
        bpy.context.view_layer.update()
    for p in me.polygons: p.use_smooth = True
    return o

m_desk = mat("Desk", "#0c0c10", 0.9)
m_plate = mat("Plate", "#1b2645", 0.5)
m_pad = mat("PadGrey", "#6a6d74", 0.75)
m_lit_g = mat("PadLitG", "#6a6d74", 0.6, emit="#39e08a", estr=3.0)
m_lit_r = mat("PadLitR", "#6a6d74", 0.6, emit="#ff2a4f", estr=3.0)
m_lit_a = mat("PadLitA", "#6a6d74", 0.6, emit="#ffb000", estr=3.0)
add_box("Desk", (1.2, 1.2, 0.01), (0, 0.1, -0.005), m_desk)
add_box("Plate", (4 * PITCH + 0.01, 4 * PITCH + 0.01, 0.0055), (0, 0, 0.00275), m_plate, 0.002)
pads = {}
for n in range(1, 17):
    c = pad_center(n)
    pads[n] = add_box("DPad_%02d" % n, (PAD, PAD, 0.0035), (c.x, c.y, TOP - 0.00175), m_pad, 0.0012)

# ---------------- render / world / lights ----------------
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 64
scene.render.resolution_x, scene.render.resolution_y = 1080, 1350
scene.view_settings.view_transform = "Standard"; scene.view_settings.look = "None"
scene.render.film_transparent = False
w = bpy.data.worlds.new("W"); scene.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = srgb("#0a0a0e")
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

def add_light(name, typ, loc, target, energy, col, size=0.1, spot=None):
    ld = bpy.data.lights.new(name, typ); ld.energy = energy; ld.color = srgb(col)[:3]
    if typ == "AREA": ld.size = size
    if typ == "SUN": ld.angle = math.radians(3)
    if typ == "SPOT" and spot: ld.spot_size = math.radians(spot); ld.spot_blend = 0.4
    o = bpy.data.objects.new(name, ld); coll.objects.link(o); o.location = loc
    d = Vector(target) - Vector(loc); o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return o
add_light("Key", "SUN", (-0.4, -0.5, 0.9), (0, 0, 0), 3.2, "#fff2e8")
add_light("RimRed", "AREA", (0.30, 0.25, 0.20), (0.03, -0.08, 0.09), 14, "#ff2a4f", 0.15)
add_light("RimAmber", "AREA", (-0.30, 0.25, 0.20), (-0.03, -0.08, 0.09), 10, "#ffb000", 0.15)

cam_d = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cam_d); coll.objects.link(cam); scene.camera = cam
def aim(loc, target, lens):
    cam.location = loc; cam_d.lens = lens
    d = Vector(target) - Vector(loc); cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam_d.clip_start = 0.005; cam_d.dof.use_dof = False

L = hp.HandPoser("L"); R = hp.HandPoser("R")
def show(objnames, on):
    for n in objnames:
        o = bpy.data.objects.get(n)
        if o: o.hide_render = not on

def light_pads(lit):
    for n, o in pads.items():
        o.data.materials[0] = lit.get(n, m_pad)

def render(name):
    if ONLY and name[0] not in ONLY: return
    t = time.time()
    scene.render.filepath = os.path.join(OUT, "hands_%s.png" % name)
    bpy.ops.render.render(write_still=True)
    print("RENDER %s %.1fs" % (name, time.time() - t), flush=True)

def tip_error(poser, fn):
    dg = bpy.context.evaluated_depsgraph_get()
    rig = bpy.data.objects["Rig_%s" % poser.side].evaluated_get(dg)
    tip = rig.matrix_world @ rig.pose.bones["%s.03" % fn].tail
    return (tip - poser.ik[fn].location).length * 1000

# ---------- (a) both hands hovering ----------
ML = L.ctrl_over(pad_center(6), "index", yaw=-24, pitch=4, roll=-6, hover=0.013)
MR = R.ctrl_over(pad_center(7), "index", yaw=24, pitch=4, roll=6, hover=0.013)
L.pose(ML); R.pose(MR); bpy.context.view_layer.update()
light_pads({})
aim((-0.12, -0.60, 0.40), (0.0, -0.07, 0.05), 50)
render("a_hover")

# ---------- (b) right index + left middle strike ----------
ML = L.ctrl_over(pad_center(5), "middle", yaw=-22, pitch=4, roll=-6, hover=0.013)
MR = R.ctrl_over(pad_center(7), "index", yaw=22, pitch=4, roll=6, hover=0.013)
c5 = pad_center(5) + Vector((0, 0, 0.0012)); c7 = pad_center(7) + Vector((0, 0, 0.0012))
L.pose(ML, strikes={"middle": (c5, 1.0)}); R.pose(MR, strikes={"index": (c7, 1.0)})
bpy.context.view_layer.update()
print("STRIKE ERR left middle %.3f mm, right index %.3f mm" % (tip_error(L, "middle"), tip_error(R, "index")))
light_pads({5: m_lit_r, 7: m_lit_g})
render("b_strike")

# ---------- (c) side view, right hand only ----------
show(["Hand_L", "Nails_L", "Sleeve_L"], False)
MR = R.ctrl_over(pad_center(7), "index", yaw=0, pitch=2, roll=0, hover=0.013)
R.pose(MR, strikes={"index": (c7, 1.0)}); bpy.context.view_layer.update()
light_pads({7: m_lit_g})
aim((0.50, -0.06, 0.08), (0.012, -0.06, 0.055), 50)
render("c_side")
show(["Hand_L", "Nails_L", "Sleeve_L"], True)

# ---------- (d) close-up right hand ----------
MR = R.ctrl_over(pad_center(7), "index", yaw=18, pitch=4, roll=6, hover=0.013)
R.pose(MR, strikes={"index": (c7, 0.55)}); bpy.context.view_layer.update()
light_pads({7: m_lit_a})
show(["Hand_L", "Nails_L", "Sleeve_L"], False)
aim((0.22, 0.07, 0.19), (0.045, -0.06, 0.065), 60)
render("d_closeup")
show(["Hand_L", "Nails_L", "Sleeve_L"], True)

# ---------- (e) nails check: front close-up of the right fingertips ----------
MR = R.ctrl_over(pad_center(7), "index", yaw=8, pitch=8, roll=4, hover=0.013)
R.pose(MR); bpy.context.view_layer.update()
light_pads({})
show(["Hand_L", "Nails_L", "Sleeve_L"], False)
tipc = R.rest_target(MR, "middle")
aim((tipc.x + 0.05, tipc.y + 0.16, tipc.z + 0.10), (tipc.x - 0.005, tipc.y - 0.01, tipc.z + 0.02), 85)
render("e_nails")
show(["Hand_L", "Nails_L", "Sleeve_L"], True)

# ---------- IK accuracy sweep ----------
if "test" in argv or True:
    random.seed(7)
    errs = []
    for poser, sgn in ((R, 1), (L, -1)):
        for trial in range(60):
            pad = random.randint(1, 16); fn = random.choice(hp.FINGERS[1:] if trial % 5 else ("thumb",))
            yaw = sgn * random.uniform(5, 30)
            M = poser.ctrl_over(pad_center(pad), fn, yaw=yaw, pitch=random.uniform(-4, 8), roll=sgn * random.uniform(0, 8), hover=random.uniform(0.008, 0.016))
            poser.pose(M, strikes={fn: (pad_center(pad) + Vector((0, 0, 0.001)), 1.0)})
            bpy.context.view_layer.update()
            errs.append((tip_error(poser, fn), poser.side, fn, pad))
    errs.sort(reverse=True)
    import statistics
    e = [x[0] for x in errs]
    print("IK SWEEP n=%d mean %.3f mm  median %.3f  p95 %.3f  max %.3f (%s)" % (len(e), statistics.mean(e), statistics.median(e), e[int(len(e) * 0.05)], e[0], errs[0][1:]))
    thumbs = [x[0] for x in errs if x[2] == "thumb"]
    print("IK SWEEP thumb max %.3f mm, fingers max %.3f mm" % (max(thumbs), max(x[0] for x in errs if x[2] != "thumb")))
