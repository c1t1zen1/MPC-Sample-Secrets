"""Build the Akai MPC Sample replica from scratch.

Run:  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_device.py
      (add `-- --no-previews` to skip the preview renders)
Needs the decals from make_decals.py in ./tex. Saves mpc_device.blend + device_map.json and renders
previews/device_{3q,top,rear,side}.png. See ../DESIGN.md for the naming/coordinate contract.
"""
import json
import math
import os
import sys
import time

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mpc_layout as L  # noqa: E402

TEX = os.path.join(HERE, "tex")
FONTS = os.path.join(HERE, "..", "fonts")
PREV = os.path.join(HERE, "previews")
ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DO_PREVIEWS = "--no-previews" not in ARGV
TEX_H = (round(L.Z_REAR * 1000 * 20) + 20) / 20000.0   # height (m) covered by the side decals

# --------------------------------------------------------------------------- utils


def srgb(h, a=1.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (*lin, a)


def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for blk in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.curves):
        for x in list(blk):
            blk.remove(x)


scene = bpy.context.scene
clear_scene()
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        scene.render.engine = eng
        break
    except TypeError:
        pass

COL = bpy.data.collections.new("MPC")
scene.collection.children.link(COL)
RIG = bpy.data.collections.new("PreviewRig")
scene.collection.children.link(RIG)

ROOT = bpy.data.objects.new("MPC_Root", None)
ROOT.empty_display_type = "PLAIN_AXES"
ROOT.empty_display_size = 0.05
COL.objects.link(ROOT)
ROOT["outline"] = 1.0
ROOT["top_z"] = L.Z_FRONT
ROOT["pad_travel"] = L.PAD_TRAVEL
ROOT["button_travel"] = L.BTN_TRAVEL


def new_obj(name, data, parent=ROOT, col=COL, loc=(0, 0, 0), rot=(0, 0, 0)):
    ob = bpy.data.objects.new(name, data)
    col.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    ob.location = loc
    ob.rotation_euler = rot
    if data is not None and hasattr(ob, "color"):
        ob.color = (0, 0, 0, 1)
    return ob


def rr_poly(w, h, r, seg=8, cx=0.0, cy=0.0):
    r = min(r, w / 2 - 1e-6, h / 2 - 1e-6)
    pts = []
    for k, (sx, sy, a0) in enumerate(((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180))):
        ccx, ccy = cx + sx * (w / 2 - r), cy + sy * (h / 2 - r)
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
    return pts


def prism_mesh(name, poly, z0, z1):
    bm = bmesh.new()
    vb = [bm.verts.new((x, y, z0)) for x, y in poly]
    f = bm.faces.new(vb)
    ret = bmesh.ops.extrude_face_region(bm, geom=[f])
    for e in ret["geom"]:
        if isinstance(e, bmesh.types.BMVert):
            e.co.z = z1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def cyl_mesh(name, r_bot, r_top, z0, z1, seg=48, ridges=0, ridge_depth=0.0, cap_top=True):
    bm = bmesh.new()
    n = seg if not ridges else ridges * 2

    def ring(r, z):
        vs = []
        for i in range(n):
            a = 2 * math.pi * i / n
            rr = r - (ridge_depth if (ridges and i % 2) else 0.0)
            vs.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        return vs
    b, t = ring(r_bot, z0), ring(r_top, z1)
    bm.faces.new(list(reversed(b)))
    if cap_top:
        bm.faces.new(t)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((b[i], b[j], t[j], t[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def join_meshes(name, parts):
    """parts: list of (mesh, material_index, matrix). Returns a single mesh."""
    bm = bmesh.new()
    for me, mi, mat in parts:
        tmp = bmesh.new()
        tmp.from_mesh(me)
        bmesh.ops.transform(tmp, matrix=mat, verts=tmp.verts)
        for f in tmp.faces:
            f.material_index = mi
        m2 = bpy.data.meshes.new("_tmp")
        tmp.to_mesh(m2)
        tmp.free()
        bm.from_mesh(m2)
        bpy.data.meshes.remove(m2)
        bpy.data.meshes.remove(me)
    out = bpy.data.meshes.new(name)
    bm.to_mesh(out)
    bm.free()
    return out


def smooth(me):
    try:
        me.shade_smooth()
    except AttributeError:
        for p in me.polygons:
            p.use_smooth = True


def bevel(ob, width, segs=3, angle=30, harden=True):
    m = ob.modifiers.new("Bevel", "BEVEL")
    m.width = width
    m.segments = segs
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle)
    m.harden_normals = harden
    m.miter_outer = "MITER_ARC"
    return m


OUTLINED = []


def outline_mod(ob, thickness, mat_index):
    """Inverted-hull outline. MPC_Root["outline"] scales the thickness (0 = hidden, 1 = default)."""
    m = ob.modifiers.new("Outline", "SOLIDIFY")
    m.thickness = thickness
    m.offset = 1.0
    m.use_flip_normals = True
    m.use_rim = False
    m.use_even_offset = True
    m.material_offset = mat_index
    m.material_offset_rim = mat_index
    for prop in ("show_render", "show_viewport"):
        fc = m.driver_add(prop)
        drv = fc.driver
        drv.type = "AVERAGE"
        v = drv.variables.new()
        v.type = "SINGLE_PROP"
        v.targets[0].id = ROOT
        v.targets[0].data_path = '["outline"]'
    fc = m.driver_add("thickness")
    drv = fc.driver
    drv.type = "SCRIPTED"
    v = drv.variables.new()
    v.name = "outline"
    v.type = "SINGLE_PROP"
    v.targets[0].id = ROOT
    v.targets[0].data_path = '["outline"]'
    drv.expression = "outline * %r" % thickness   # simple expression: no Python auto-exec needed
    ob["outline_base"] = thickness
    OUTLINED.append(ob.name)
    return m


def outline(ob, thickness):
    ob.data.materials.append(MAT["outline"])
    return outline_mod(ob, thickness, len(ob.data.materials) - 1)


def slope_place(u, v, lift=0.0):
    """Location + rotation for an object sitting on the panel at (u, v)."""
    x, y = L.ux(u), L.vy(v)
    if L.on_slope(v):
        z = L.surface_z(y) + 0.0007 + lift  # sits on the black glass plate
        return Vector((x, y, z)), (L.SLOPE_ANGLE, 0, 0)
    return Vector((x, y, L.Z_FRONT + lift)), (0, 0, 0)

# --------------------------------------------------------------------------- materials


class NB:
    """Tiny node-builder helper."""

    def __init__(self, mat):
        mat.use_nodes = True
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.x = 0

    def n(self, kind, **kw):
        node = self.nt.nodes.new(kind)
        for k, v in kw.items():
            setattr(node, k, v)
        node.location = (self.x, 0)
        self.x += 40
        return node

    def link(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=None, clamp=False):
        m = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, val in enumerate((a, b)):
            if val is None:
                continue
            if isinstance(val, (int, float)):
                m.inputs[i].default_value = val
            else:
                self.link(val, m.inputs[i])
        return m.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        m = self.n("ShaderNodeVectorMath", operation=op)
        for i, val in enumerate((a, b)):
            if val is None:
                continue
            if isinstance(val, (tuple, list)):
                m.inputs[i].default_value = val
            else:
                self.link(val, m.inputs[i])
        if scale is not None:
            if isinstance(scale, (int, float)):
                m.inputs["Scale"].default_value = scale
            else:
                self.link(scale, m.inputs["Scale"])
        return m.outputs[0] if op not in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else m.outputs["Value"]

    def mix(self, fac, a, b):
        m = self.n("ShaderNodeMix", data_type="RGBA", clamp_factor=True)
        fin = m.inputs["Factor"]
        ain = [s for s in m.inputs if s.name == "A" and s.type == "RGBA"][0]
        bin_ = [s for s in m.inputs if s.name == "B" and s.type == "RGBA"][0]
        for sock, val in ((fin, fac), (ain, a), (bin_, b)):
            if isinstance(val, (tuple, list)):
                sock.default_value = val
            elif isinstance(val, (int, float)):
                sock.default_value = val
            else:
                self.link(val, sock)
        return [s for s in m.outputs if s.type == "RGBA"][0]

    def maprange(self, val, a, b, c=0.0, d=1.0, smooth=True):
        m = self.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP" if smooth else "LINEAR", clamp=True)
        self.link(val, m.inputs["Value"])
        m.inputs["From Min"].default_value = a
        m.inputs["From Max"].default_value = b
        m.inputs["To Min"].default_value = c
        m.inputs["To Max"].default_value = d
        return m.outputs["Result"]

    def image(self, img, vec, name=None, interp="Linear"):
        t = self.n("ShaderNodeTexImage", image=img, interpolation=interp, extension="EXTEND")
        if name:
            t.name = name
            t.label = name
        self.link(vec, t.inputs["Vector"])
        return t

    def principled(self, base, rough=0.5, metal=0.0, coat=0.0, emit=None, emit_strength=1.0, spec=0.5, sheen=0.0):
        p = self.n("ShaderNodeBsdfPrincipled")
        for k, v in (("Base Color", base),):
            if isinstance(v, (tuple, list)):
                p.inputs[k].default_value = v
            else:
                self.link(v, p.inputs[k])
        if isinstance(rough, (int, float)):
            p.inputs["Roughness"].default_value = rough
        else:
            self.link(rough, p.inputs["Roughness"])
        p.inputs["Metallic"].default_value = metal
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.06
        p.inputs["Specular IOR Level"].default_value = spec
        p.inputs["Sheen Weight"].default_value = sheen
        if emit is not None:
            self.link(emit, p.inputs["Emission Color"])
            p.inputs["Emission Strength"].default_value = emit_strength
        out = self.n("ShaderNodeOutputMaterial")
        self.link(p.outputs[0], out.inputs["Surface"])
        return p


def load_img(name, colorspace="sRGB"):
    img = bpy.data.images.load(os.path.join(TEX, name), check_existing=True)
    img.colorspace_settings.name = colorspace
    img.pack()
    return img


IMG_TOP = load_img("top_decal.png")
IMG_FRONT = load_img("front_decal.png")
IMG_REAR = load_img("rear_decal.png")
IMG_DISP = load_img("display_placeholder.png")
IMG_DISP.name = "display_placeholder"


def top_uv(nb):
    tc = nb.n("ShaderNodeTexCoord", object=ROOT)
    v = nb.vmath("MULTIPLY", tc.outputs["Object"], (1 / L.W, 1 / L.D, 1.0))
    return nb.vmath("ADD", v, (0.5, 0.5, 0.0)), tc


def object_normal_z(nb):
    tc = nb.n("ShaderNodeTexCoord")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.link(tc.outputs["Normal"], sep.inputs[0])
    return sep, tc


MAT = {}


def mat_outline():
    m = bpy.data.materials.new("M_Outline")
    nb = NB(m)
    em = nb.n("ShaderNodeEmission")
    em.inputs["Color"].default_value = srgb("#0a0a0d")
    em.inputs["Strength"].default_value = 1.0
    tr = nb.n("ShaderNodeBsdfTransparent")
    lp = nb.n("ShaderNodeLightPath")
    mx = nb.n("ShaderNodeMixShader")
    nb.link(lp.outputs["Is Shadow Ray"], mx.inputs[0])
    nb.link(em.outputs[0], mx.inputs[1])
    nb.link(tr.outputs[0], mx.inputs[2])
    out = nb.n("ShaderNodeOutputMaterial")
    nb.link(mx.outputs[0], out.inputs["Surface"])
    m.use_backface_culling = True
    try:
        m.use_backface_culling_shadow = True
    except AttributeError:
        pass
    return m


def mat_chassis():
    m = bpy.data.materials.new("M_Chassis")
    nb = NB(m)
    uv, tc = top_uv(nb)
    top = nb.image(IMG_TOP, uv, "TopDecal")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.link(tc.outputs["Object"], sep.inputs[0])
    # side decals: U from x, V from z
    u_front = nb.math("ADD", nb.math("MULTIPLY", sep.outputs[0], 1 / L.W), 0.5)
    u_rear = nb.math("SUBTRACT", 0.5, nb.math("MULTIPLY", sep.outputs[0], 1 / L.W))
    v_side = nb.math("MULTIPLY", sep.outputs[2], 1 / TEX_H)
    cf = nb.n("ShaderNodeCombineXYZ")
    nb.link(u_front, cf.inputs[0])
    nb.link(v_side, cf.inputs[1])
    cr = nb.n("ShaderNodeCombineXYZ")
    nb.link(u_rear, cr.inputs[0])
    nb.link(v_side, cr.inputs[1])
    front = nb.image(IMG_FRONT, cf.outputs[0], "FrontDecal")
    rear = nb.image(IMG_REAR, cr.outputs[0], "RearDecal")
    nsep, _ = object_normal_z(nb)
    f_top = nb.maprange(nsep.outputs[2], 0.55, 0.8)
    f_front = nb.maprange(nsep.outputs[1], -0.75, -0.9)
    f_rear = nb.maprange(nsep.outputs[1], 0.75, 0.9)
    grey = srgb("#d9d6d0")
    c = nb.mix(f_front, grey, front.outputs["Color"])
    c = nb.mix(f_rear, c, rear.outputs["Color"])
    c = nb.mix(f_top, c, top.outputs["Color"])
    nb.principled(c, rough=0.52, spec=0.45, sheen=0.05)
    return m


def mat_glass():
    """Gloss-black hood plate; colour from the top decal (logo + print)."""
    m = bpy.data.materials.new("M_BlackGlass")
    nb = NB(m)
    uv, _ = top_uv(nb)
    top = nb.image(IMG_TOP, uv, "TopDecal")
    nb.principled(top.outputs["Color"], rough=0.22, coat=0.45, spec=0.28)
    return m


def mat_plain(name, hexcol, rough=0.5, metal=0.0, coat=0.0, spec=0.5, sheen=0.0):
    m = bpy.data.materials.new(name)
    nb = NB(m)
    nb.principled(srgb(hexcol), rough=rough, metal=metal, coat=coat, spec=spec, sheen=sheen)
    return m


def mat_pad():
    m = bpy.data.materials.new("M_Pad")
    nb = NB(m)
    oi = nb.n("ShaderNodeObjectInfo")
    tc = nb.n("ShaderNodeTexCoord")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.link(tc.outputs["Object"], sep.inputs[0])
    ax = nb.math("ABSOLUTE", sep.outputs[0])
    ay = nb.math("ABSOLUTE", sep.outputs[1])
    edge = nb.maprange(nb.math("MAXIMUM", ax, ay), L.PAD_SIZE / 2 - 0.0010, L.PAD_SIZE / 2 - 0.0001)
    nsep = nb.n("ShaderNodeSeparateXYZ")
    nb.link(tc.outputs["Normal"], nsep.inputs[0])
    side = nb.math("SUBTRACT", 1.0, nb.math("ABSOLUTE", nsep.outputs[2]))
    low = nb.maprange(sep.outputs[2], -0.0012, -0.0034)   # bottom of the pad glows hardest
    f = nb.math("ADD", nb.math("MULTIPLY", edge, 4.0), 0.03)
    f = nb.math("ADD", f, nb.math("MULTIPLY", nb.math("MULTIPLY", side, nb.math("ADD", low, 0.25)), 3.2))
    emit = nb.vmath("SCALE", oi.outputs["Color"], scale=f)
    # base rubber darkens a touch when lit so the colour reads
    nb.principled(srgb("#606369"), rough=0.74, spec=0.32, sheen=0.2, emit=emit, emit_strength=2.4)
    return m


def mat_padglow():
    m = bpy.data.materials.new("M_PadGlow")
    nb = NB(m)
    uv, _ = top_uv(nb)
    top = nb.image(IMG_TOP, uv, "TopDecal")
    oi = nb.n("ShaderNodeObjectInfo")
    tc = nb.n("ShaderNodeTexCoord")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.link(tc.outputs["Object"], sep.inputs[0])
    d = nb.math("SUBTRACT", nb.math("MAXIMUM", nb.math("ABSOLUTE", sep.outputs[0]), nb.math("ABSOLUTE", sep.outputs[1])),
                L.PAD_SIZE / 2)
    halo = nb.maprange(d, 0.0021, -0.0002)
    emit = nb.vmath("SCALE", oi.outputs["Color"], scale=nb.math("MULTIPLY", halo, halo))
    nb.principled(top.outputs["Color"], rough=0.6, spec=0.4, emit=emit, emit_strength=4.5)
    return m


def mat_button(kind, hexcol):
    m = bpy.data.materials.new("M_Btn_" + kind)
    nb = NB(m)
    uv, _ = top_uv(nb)
    top = nb.image(IMG_TOP, uv, "TopDecal")
    nsep, _ = object_normal_z(nb)
    f_top = nb.maprange(nsep.outputs[2], 0.75, 0.95)
    col = nb.mix(f_top, srgb(hexcol), top.outputs["Color"])
    # legend mask: bright pixels of the decal on the cap top
    bw = nb.n("ShaderNodeRGBToBW")
    nb.link(top.outputs["Color"], bw.inputs[0])
    legend = nb.math("MULTIPLY", nb.maprange(bw.outputs[0], 0.45, 0.75), f_top)
    oi = nb.n("ShaderNodeObjectInfo")
    emit = nb.vmath("SCALE", oi.outputs["Color"], scale=nb.math("ADD", nb.math("MULTIPLY", legend, 3.0), 0.25))
    nb.principled(col, rough=0.58, spec=0.4, sheen=0.15, emit=emit, emit_strength=2.0)
    return m


def mat_led():
    """Lens: unlit tint from the object's `lens` custom property; light = object colour."""
    m = bpy.data.materials.new("M_LED")
    nb = NB(m)
    at = nb.n("ShaderNodeAttribute", attribute_type="OBJECT", attribute_name="lens")
    oi = nb.n("ShaderNodeObjectInfo")
    emit = nb.vmath("SCALE", oi.outputs["Color"], scale=1.0)
    nb.principled(at.outputs["Color"], rough=0.25, coat=0.6, spec=0.6, emit=emit, emit_strength=9.0)
    return m


def mat_display():
    m = bpy.data.materials.new("M_Display")
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    img = nb.image(IMG_DISP, tc.outputs["UV"], "DisplayTex")
    p = nb.principled(srgb("#020203"), rough=0.06, coat=1.0, spec=0.7, emit=img.outputs["Color"], emit_strength=1.6)
    return m


MAT["outline"] = mat_outline()
MAT["chassis"] = mat_chassis()
MAT["glass"] = mat_glass()
MAT["base"] = mat_plain("M_BaseRubber", "#232427", rough=0.8, spec=0.3)
MAT["palm"] = mat_plain("M_PalmRubber", "#505257", rough=0.86, spec=0.3, sheen=0.35)
MAT["pad"] = mat_pad()
MAT["padglow"] = mat_padglow()
MAT["led"] = mat_led()
MAT["display"] = mat_display()
MAT["alu"] = mat_plain("M_Aluminium", "#d6d7d9", rough=0.42, metal=1.0)
MAT["alu_top"] = mat_plain("M_AluTop", "#b4b6b9", rough=0.5, metal=0.85)
MAT["knob_skirt"] = mat_plain("M_KnobSkirt", "#121214", rough=0.45, spec=0.5)
MAT["white"] = mat_plain("M_Indicator", "#f4f4f4", rough=0.35)
MAT["jack"] = mat_plain("M_JackBlack", "#0d0d0f", rough=0.35, spec=0.6)
MAT["hole"] = mat_plain("M_Hole", "#020202", rough=0.9, spec=0.0)
MAT["fader"] = mat_plain("M_FaderCap", "#dddcda", rough=0.38, spec=0.5)
MAT["fader_dark"] = mat_plain("M_FaderStem", "#1a1a1c", rough=0.5)
BTN_COLS = {"dark": "#3a3c41", "orange": "#ee5c26", "blue": "#3a92da", "fn": "#33363c"}
for k, hx in BTN_COLS.items():
    MAT["btn_" + k] = mat_button(k, hx)

# --------------------------------------------------------------------------- chassis
t0 = time.time()
plan = rr_poly(L.W, L.D, L.CORNER_R, seg=16)
body = new_obj("Chassis", prism_mesh("Chassis", plan, L.Z_BASE, L.Z_REAR + 0.004))
bm = bmesh.new()
prof = [(-0.3, L.Z_FRONT), (L.Y_CREASE, L.Z_FRONT), (L.Y_RIDGE, L.Z_REAR), (0.3, L.Z_REAR), (0.3, 0.3), (-0.3, 0.3)]
va = [bm.verts.new((-0.2, y, z)) for y, z in prof]
vb = [bm.verts.new((0.2, y, z)) for y, z in prof]
bm.faces.new(va)
bm.faces.new(list(reversed(vb)))
for i in range(len(prof)):
    j = (i + 1) % len(prof)
    bm.faces.new((va[i], va[j], vb[j], vb[i]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
cme = bpy.data.meshes.new("_cutter")
bm.to_mesh(cme)
bm.free()
cutter = bpy.data.objects.new("_cutter", cme)
COL.objects.link(cutter)
boo = body.modifiers.new("Cut", "BOOLEAN")
boo.operation = "DIFFERENCE"
boo.solver = "EXACT"
boo.object = cutter
bpy.context.view_layer.objects.active = body
body.select_set(True)
bpy.ops.object.modifier_apply(modifier="Cut")
bpy.data.objects.remove(cutter, do_unlink=True)
bpy.data.meshes.remove(cme)
body.data.materials.clear()
body.data.materials.append(MAT["chassis"])
for poly_ in body.data.polygons:
    poly_.material_index = 0
smooth(body.data)
bevel(body, 0.0017, segs=4, angle=14)

# microSD slot + strap recess on the left side (see akai_0043… side photo)
sd = new_obj("Side_SD", prism_mesh("Side_SD", rr_poly(0.0012, 0.013, 0.0005), -0.0012, 0.0012),
             loc=(-L.W / 2 + 0.0004, 0.045, 0.0175), rot=(0, math.radians(90), 0))
sd.data.materials.append(MAT["hole"])

base = new_obj("Base", prism_mesh("Base", rr_poly(L.W - 0.0016, L.D - 0.0016, L.CORNER_R - 0.0008, 16), 0.0, L.Z_BASE + 0.0006))
base.data.materials.append(MAT["base"])
smooth(base.data)
bevel(base, 0.0008, segs=2, angle=40)

# gloss-black hood plate draped on the slope
u0, v0, u1, v1, r = L.BLACK_PANEL
pw, ph = (u1 - u0) * L.SX, (v1 - v0) * L.SY
pcx, pcy = L.ux((u0 + u1) / 2), L.vy((v0 + v1) / 2)
poly = rr_poly(pw, ph + 2 * r * L.SY, r * L.SX, 10, pcx, pcy - r * L.SY)
poly = [(x, max(y, L.vy(v1))) for x, y in poly]   # square off the front corners at the crease
_dedup = []
for pt in poly:
    if not _dedup or (abs(pt[0] - _dedup[-1][0]) + abs(pt[1] - _dedup[-1][1])) > 1e-6:
        _dedup.append(pt)
poly = _dedup
pme = prism_mesh("BlackPanel", poly, 0.0, 1.0)
for vtx in pme.vertices:
    vtx.co.z = L.surface_z(vtx.co.y) + (0.0003 if vtx.co.z < 0.5 else 0.0007)
plate = new_obj("BlackPanel", pme)
plate.data.materials.append(MAT["glass"])
smooth(plate.data)
bevel(plate, 0.00025, segs=2, angle=40)

# palm rest
a0, b0, a1, b1, pr = L.PALM
palm = new_obj("PalmRest", prism_mesh("PalmRest", rr_poly((a1 - a0) * L.SX, (b1 - b0) * L.SY, pr * L.SX, 10,
                                                         L.ux((a0 + a1) / 2), L.vy((b0 + b1) / 2)),
                                      L.Z_FRONT - 0.0004, L.Z_FRONT + 0.0038))
palm.data.materials.append(MAT["palm"])
smooth(palm.data)
bevel(palm, 0.0030, segs=6, angle=40)

# --------------------------------------------------------------------------- pads
pad_me = prism_mesh("PadMesh", rr_poly(L.PAD_SIZE, L.PAD_SIZE, 0.0017, 6), -(L.PAD_H + 0.0004), 0.0)
pad_me.materials.append(MAT["pad"])
smooth(pad_me)
glow_me = prism_mesh("PadGlowMesh", rr_poly(L.PAD_SIZE + 0.0068, L.PAD_SIZE + 0.0068, 0.0035, 6), -0.00005, 0.00005)
glow_me.materials.append(MAT["padglow"])
DEVMAP = {"pads": {}, "buttons": {}, "knobs": {}, "leds": {}}


def add_color_driver(dst, src):
    for i in range(4):
        fc = dst.driver_add("color", i)
        drv = fc.driver
        drv.type = "AVERAGE"
        v = drv.variables.new()
        v.type = "SINGLE_PROP"
        v.targets[0].id = src
        v.targets[0].data_path = "color[%d]" % i


for n in range(1, 17):
    u, v = L.pad_uv(n)
    x, y = L.ux(u), L.vy(v)
    pad = new_obj("Pad_%02d" % n, pad_me, loc=(x, y, L.Z_FRONT + L.PAD_H))
    bevel(pad, 0.0009, segs=3, angle=40)
    outline(pad, 0.00022) if n == 1 else None
    pad["pad"] = n
    pg = new_obj("PadGlow_%02d" % n, glow_me, loc=(x, y, L.Z_FRONT + 0.00012))
    add_color_driver(pg, pad)
# outline() appended the outline slot to the shared pad mesh once; give every pad the modifier
for n in range(2, 17):
    ob = bpy.data.objects["Pad_%02d" % n]
    outline_mod(ob, 0.00022, 1)

# --------------------------------------------------------------------------- buttons
btn_meshes = {}
for nm, (u, v, w, h, kind, legend, shiftleg, extra) in L.BUTTONS.items():
    key = (w, h, kind)
    hgt = 0.0018 if kind == "fn" else L.BTN_H
    if key not in btn_meshes:
        me = prism_mesh("BtnMesh_%d_%d_%s" % key, rr_poly(w * L.SX, h * L.SY, 5 * L.SX, 6), -(hgt + 0.0005), 0.0)
        me.materials.append(MAT["btn_" + kind])
        smooth(me)
        btn_meshes[key] = me
    loc, rot = slope_place(u, v)
    ob = new_obj("Btn_" + nm, btn_meshes[key], loc=loc, rot=rot)
    # move the origin to the cap top along the local normal
    ob.location = loc + Matrix.Rotation(rot[0], 3, "X") @ Vector((0, 0, hgt))
    bevel(ob, 0.00055, segs=2, angle=40)
    ob["button"] = nm
for key, me in btn_meshes.items():
    me.materials.append(MAT["outline"])
for nm in L.BUTTONS:
    outline_mod(bpy.data.objects["Btn_" + nm], 0.0002, 1)

# --------------------------------------------------------------------------- knobs + encoder


def knob_mesh(name, r, h, ridges=60, indicator=True):
    parts = []
    I = Matrix.Identity(4)
    parts.append((cyl_mesh("sk", r * 1.12, r * 1.08, -h, -h + 0.0022, seg=64), 0, I))
    parts.append((cyl_mesh("bd", r, r * 0.965, -h + 0.0018, -0.0007, ridges=ridges, ridge_depth=r * 0.018, cap_top=False), 1, I))
    parts.append((cyl_mesh("ch", r * 0.965, r * 0.9, -0.0007, 0.0, seg=64), 1, I))
    parts.append((cyl_mesh("tp", r * 0.9, r * 0.9, -0.00005, 0.00005, seg=64), 2, I))
    if indicator:
        bm_ = bmesh.new()
        bmesh.ops.create_cube(bm_, size=1.0)
        bmesh.ops.scale(bm_, vec=(0.0009, r * 0.62, 0.0003), verts=bm_.verts)
        bmesh.ops.translate(bm_, vec=(0, r * 0.52, 0.00012), verts=bm_.verts)
        ime = bpy.data.meshes.new("ind")
        bm_.to_mesh(ime)
        bm_.free()
        parts.append((ime, 3, I))
    me = join_meshes(name, parts)
    for k in ("knob_skirt", "alu", "alu_top", "white"):
        me.materials.append(MAT[k])
    smooth(me)
    return me


for nm, (u, v, ru, h) in L.KNOBS.items():
    r = ru * (L.SX + L.SY) / 2
    loc, rot = slope_place(u, v)
    me = knob_mesh("KnobMesh_" + nm, r, h)
    ob = new_obj("Knob_" + nm, me, loc=loc + Matrix.Rotation(rot[0], 3, "X") @ Vector((0, 0, h)), rot=rot)
    ob.rotation_mode = "XYZ"
    outline(ob, 0.00025)
    ob["radius"] = r

eu, ev, er, eh = L.ENCODER
r = er * (L.SX + L.SY) / 2
me = knob_mesh("EncoderMesh", r, eh, ridges=90, indicator=False)
enc = new_obj("Encoder", me, loc=(L.ux(eu), L.vy(ev), L.Z_FRONT + eh))
outline(enc, 0.0003)
enc["radius"] = r

# --------------------------------------------------------------------------- fader
fu, fv, fw, fh = L.FADER_CAP
cap_h = 0.0078
bm = bmesh.new()
for (zz0, zz1, sx, sy) in ((-cap_h, -cap_h + 0.0035, 1.0, 1.0), (-cap_h + 0.0035, 0.0, 0.94, 0.92)):
    tmp = prism_mesh("_c", rr_poly(fw * L.SX * sx, fh * L.SY * sy, 0.0012, 5), zz0, zz1)
    bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)
stem = prism_mesh("_s", rr_poly(0.0022, 0.0040, 0.0005, 3), -cap_h - 0.006, -cap_h + 0.0002)
bm2 = bmesh.new()
bm2.from_mesh(stem)
for f in bm2.faces:
    f.material_index = 1
m2 = bpy.data.meshes.new("_s2")
bm2.to_mesh(m2)
bm2.free()
bm.from_mesh(m2)
bpy.data.meshes.remove(m2)
bpy.data.meshes.remove(stem)
fme = bpy.data.meshes.new("FaderCapMesh")
bm.to_mesh(fme)
bm.free()
fme.materials.append(MAT["fader"])
fme.materials.append(MAT["fader_dark"])
smooth(fme)
fader = new_obj("Fader_Cap", fme, loc=(L.ux(fu), L.vy(fv), L.Z_FRONT + 0.0012 + cap_h))
bevel(fader, 0.0006, segs=2, angle=40)
outline(fader, 0.00022)
s0_, s1_, s2_, s3_ = L.FADER_SLOT
fader["y_min"] = L.vy(s3_ - fh / 2)
fader["y_max"] = L.vy(s1_ + fh / 2)
# slot well (dark recess)
slot = new_obj("Fader_Slot", prism_mesh("Fader_Slot", rr_poly((s2_ - s0_) * L.SX, (s3_ - s1_) * L.SY, 0.0008, 4,
                                                             L.ux((s0_ + s2_) / 2), L.vy((s1_ + s3_) / 2)),
                                          L.Z_FRONT - 0.004, L.Z_FRONT + 0.00008))
slot.data.materials.append(MAT["hole"])

# --------------------------------------------------------------------------- LEDs, display


def led(name, u, v, wu, hu, lens, depth=0.0004, r=0.0004):
    loc, rot = slope_place(u, v)
    me = prism_mesh(name + "Mesh", rr_poly(wu * L.SX, hu * L.SY / (math.cos(rot[0]) if rot[0] else 1), r, 4), 0.0, depth)
    me.materials.append(MAT["led"])
    ob = new_obj(name, me, loc=loc, rot=rot)
    ob["lens"] = lens
    DEVMAP["leds"][name] = [round(c, 5) for c in loc]
    return ob


for side, x in (("L", L.METER_X[0]), ("R", L.METER_X[1])):
    for j in range(6):
        idx = 6 - j      # 1 = bottom ... 6 = top
        colr = (0.02, 0.06, 0.02) if idx <= 3 else ((0.07, 0.05, 0.0) if idx <= 5 else (0.08, 0.01, 0.01))
        led("Meter_%s_%d" % (side, idx), x + L.METER_W / 2, L.METER_Y0 + j * L.METER_DY + L.METER_HH / 2, L.METER_W, L.METER_HH, colr)
bu, bv, bw, bh = L.BATT
led("Batt_LED", bu, bv, bw, bh, (0.02, 0.05, 0.03), r=0.0011)
lu, lv, lw, lh = L.FADER_LED
led("Fader_LED", lu, lv, lw, lh, (0.06, 0.06, 0.07))

font = bpy.data.fonts.load(os.path.join(FONTS, "SpaceGrotesk-Bold.ttf"))
for i, ch in enumerate(L.BANK_LETTERS):
    u, v = L.bank_uv(i)
    cu = bpy.data.curves.new("_bank", type="FONT")
    cu.body = ch
    cu.font = font
    cu.size = 0.0038
    cu.extrude = 0.00012
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    tmp = bpy.data.objects.new("_bank", cu)
    COL.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.curves.remove(cu)
    me.name = "BankLED_%s_Mesh" % ch
    me.materials.append(MAT["led"])
    loc, rot = slope_place(u, v, lift=0.00012)
    ob = new_obj("BankLED_" + ch, me, loc=loc, rot=rot)
    ob["lens"] = (0.035, 0.035, 0.04)
    DEVMAP["leds"]["BankLED_" + ch] = [round(c, 5) for c in loc]

du, dv, dw, dh = L.DISPLAY
dloc, drot = slope_place(du, dv, lift=0.00008)
bm = bmesh.new()
uvl = bm.loops.layers.uv.new("UVMap")
hw, hh = dw / 2, dh / 2
vs = [bm.verts.new(c) for c in ((-hw, -hh, 0), (hw, -hh, 0), (hw, hh, 0), (-hw, hh, 0))]
f = bm.faces.new(vs)
for loop, uvc in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
    loop[uvl].uv = uvc
dme = bpy.data.meshes.new("DisplayMesh")
bm.to_mesh(dme)
bm.free()
dme.materials.append(MAT["display"])
disp = new_obj("Display", dme, loc=dloc, rot=drot)

# --------------------------------------------------------------------------- rear I/O (static)
f_of = lambda xp: (xp - 17) / 586.0  # noqa: E731
zj = L.Z_REAR - (98 - 16) / (133 - 16) * (L.Z_REAR - L.Z_BASE)
Rx = Matrix.Rotation(math.radians(-90), 4, "X")   # local +Z -> world +Y (out of the rear face)
parts = []
y_face = L.D / 2
jacks = [(65.5, "s"), (102.5, "s"), (139.5, "s"), (176, "s"), (219.5, "q"), (271.5, "q"), (335, "q"), (388, "q")]
for xp, kind in jacks:
    x = (0.5 - f_of(xp)) * L.W
    ro, ri = (0.0039, 0.0018) if kind == "s" else (0.0047, 0.0032)
    T = Matrix.Translation((x, y_face, zj)) @ Rx
    parts.append((cyl_mesh("j", ro, ro * 0.96, -0.0002, 0.0010, seg=32), 0, T))
    parts.append((cyl_mesh("h", ri, ri, 0.0, 0.00105, seg=24), 1, T))
x = (0.5 - f_of(443)) * L.W
T = Matrix.Translation((x, y_face, zj)) @ Rx
parts.append((cyl_mesh("g", 0.0060, 0.0057, -0.0002, 0.0055, seg=48, ridges=30, ridge_depth=0.0002), 0, T))
bmi = bmesh.new()
bmesh.ops.create_cube(bmi, size=1.0)
bmesh.ops.scale(bmi, vec=(0.0008, 0.004, 0.0003), verts=bmi.verts)
bmesh.ops.translate(bmi, vec=(0, -0.0026, 0.0056), verts=bmi.verts)
ime = bpy.data.meshes.new("gi")
bmi.to_mesh(ime)
bmi.free()
parts.append((ime, 2, T))
x = (0.5 - f_of(498.5)) * L.W
T = Matrix.Translation((x, y_face, zj)) @ Rx
parts.append((prism_mesh("u", rr_poly(0.0086, 0.0032, 0.0015, 6), -0.0002, 0.0003), 0, T))
parts.append((prism_mesh("uh", rr_poly(0.0072, 0.0021, 0.0010, 6), 0.0, 0.00035), 1, T))
x = (0.5 - f_of(543.5)) * L.W
T = Matrix.Translation((x, y_face, zj)) @ Rx
parts.append((cyl_mesh("p", 0.0056, 0.0056, -0.0002, 0.0002, seg=48), 0, T))
parts.append((cyl_mesh("pb", 0.0047, 0.0044, 0.0, 0.0016, seg=48), 0, T))
rme = join_meshes("RearIOMesh", parts)
for k in ("jack", "hole", "white"):
    rme.materials.append(MAT[k])
smooth(rme)
rear_io = new_obj("Rear_IO", rme)

# outlines on the big shells
outline(body, 0.0004)
outline(base, 0.0003)
outline(palm, 0.0003)
outline(plate, 0.0002)

print("geometry built in %.1fs" % (time.time() - t0))

# --------------------------------------------------------------------------- device map
bpy.context.view_layer.update()


def wpos(ob, local=(0, 0, 0)):
    return [round(c, 6) for c in (ob.matrix_world @ Vector(local))]


def wdir(ob, d=(0, 0, 1)):
    return [round(c, 6) for c in (ob.matrix_world.to_3x3() @ Vector(d)).normalized()]


for n in range(1, 17):
    ob = bpy.data.objects["Pad_%02d" % n]
    DEVMAP["pads"][ob.name] = {"top": wpos(ob), "glow_obj": "PadGlow_%02d" % n, "u_v": L.pad_uv(n)}
for nm, spec in L.BUTTONS.items():
    ob = bpy.data.objects["Btn_" + nm]
    DEVMAP["buttons"][ob.name] = {"top": wpos(ob), "normal": wdir(ob), "size": [round(spec[2] * L.SX, 5), round(spec[3] * L.SY, 5)],
                                  "kind": spec[4]}
for nm in list(L.KNOBS) + ["ENC"]:
    ob = bpy.data.objects["Knob_" + nm] if nm != "ENC" else enc
    h = L.KNOBS[nm][3] if nm != "ENC" else L.ENCODER[3]
    DEVMAP["knobs"][ob.name] = {"top": wpos(ob), "base": wpos(ob, (0, 0, -h)), "axis": wdir(ob), "radius": round(ob["radius"], 5),
                                "height": h}
corners = {k: wpos(disp, c) for k, c in (("tl", (-hw, hh, 0)), ("tr", (hw, hh, 0)), ("bl", (-hw, -hh, 0)), ("br", (hw, -hh, 0)))}
DEVMAP.update({
    "units": "metres; positions are in MPC_Root space (== world when MPC_Root is at the origin, unrotated)",
    "axes": "+X right, +Y toward the rear/screen, +Z up; pad 1 = bottom-left (player view)",
    "top_z": L.Z_FRONT,
    "surface": {"z_front": L.Z_FRONT, "z_rear": L.Z_REAR, "y_crease": round(L.Y_CREASE, 5), "y_ridge": round(L.Y_RIDGE, 5),
                "slope_deg": round(math.degrees(L.SLOPE_ANGLE), 2), "z_base": L.Z_BASE},
    "bbox": {"x": [-L.W / 2, L.W / 2], "y": [-L.D / 2, L.D / 2], "z": [0, L.Z_REAR]},
    "pad": {"size": L.PAD_SIZE, "pitch_x": round(92 * L.SX, 5), "pitch_y": round(92.3 * L.SY, 5), "height": L.PAD_H,
            "press_travel": L.PAD_TRAVEL, "press_axis": "local -Z (pads are unrotated)"},
    "button": {"press_travel": L.BTN_TRAVEL, "press_axis": "local -Z; B1-B3 are tilted with the slope"},
    "fader": {"obj": "Fader_Cap", "cap_top": wpos(fader), "axis": "MPC_Root +Y (location.y)", "y_min": round(fader["y_min"], 5),
              "y_max": round(fader["y_max"], 5), "y_rest": round(fader.location.y, 5), "led": "Fader_LED"},
    "display": {"obj": "Display", "center": wpos(disp), "corners": corners, "size": [dw, dh], "normal": wdir(disp),
                "texture_node": "M_Display > DisplayTex", "native_res": [320, 240]},
    "lighting": "Set obj.color = (r*i, g*i, b*i, 1) on Pad_xx / Btn_xx / Meter_* / BankLED_* / Batt_LED / Fader_LED. "
                "(0,0,0,1) = off. PadGlow_xx copy their pad's colour via drivers.",
})
with open(os.path.join(HERE, "device_map.json"), "w") as fh:
    json.dump(DEVMAP, fh, indent=1)

# --------------------------------------------------------------------------- preview rig (excludable)


def look_at(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


world = bpy.data.worlds.new("PreviewWorld")
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = srgb("#e9e9eb")
bg.inputs["Strength"].default_value = 0.28
scene.world = world

floor = new_obj("Preview_Floor", prism_mesh("Preview_Floor", rr_poly(3, 3, 0.1), -0.002, 0.0), parent=None, col=RIG)
floor.data.materials.append(mat_plain("M_PreviewFloor", "#f2f2f2", rough=0.65))


def area(name, loc, energy, size, target=(0, 0, 0.02), color="#ffffff"):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy
    ld.size = size
    ld.color = srgb(color)[:3]
    ob = new_obj(name, ld, parent=None, col=RIG, loc=loc)
    look_at(ob, target)
    return ob


area("Preview_Key", (-0.45, -0.55, 0.75), 17, 0.6)
area("Preview_Fill", (0.6, -0.35, 0.35), 6, 0.8)
area("Preview_Rim", (0.25, 0.65, 0.55), 11, 0.5)
area("Preview_Top", (0, 0, 0.9), 5, 1.0)

cam_d = bpy.data.cameras.new("Preview_Cam")
cam = new_obj("Preview_Cam", cam_d, parent=None, col=RIG)
scene.camera = cam

bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "mpc_device.blend"), compress=True)
print("saved mpc_device.blend")

# --------------------------------------------------------------------------- previews (demo light state, not saved)
if DO_PREVIEWS:
    os.makedirs(PREV, exist_ok=True)
    green = (0.25, 1.0, 0.45)
    for n in range(1, 17):
        k = 1.0 if n == 1 else 0.16
        bpy.data.objects["Pad_%02d" % n].color = (green[0] * k, green[1] * k, green[2] * k, 1)
    for side in "LR":
        for i in range(1, 7):
            c = (0.1, 1.0, 0.15) if i <= 3 else ((1.0, 0.55, 0.0) if i <= 5 else (1.0, 0.05, 0.05))
            on = 1.0 if (i <= 4 or (side == "L" and i == 6)) else 0.0
            bpy.data.objects["Meter_%s_%d" % (side, i)].color = (c[0] * on, c[1] * on, c[2] * on, 1)
    bpy.data.objects["BankLED_A"].color = (1, 1, 1, 1)
    bpy.data.objects["Batt_LED"].color = (0.1, 1.0, 0.6, 1)
    bpy.data.objects["Fader_LED"].color = (1, 1, 1, 1)
    bpy.data.objects["Btn_SAMPLE"].color = (0.6, 0.6, 0.6, 1)
    try:
        scene.eevee.taa_render_samples = 48
        scene.eevee.use_raytracing = True
    except AttributeError:
        pass
    scene.render.film_transparent = False
    views = {
        "3q": dict(res=(1600, 1340), ortho=False, loc=None, az=38, el=36, dist=0.78, lens=70, target=(0.004, 0.006, 0.018)),
        "top": dict(res=(1600, 1946), ortho=True, loc=(0, 0, 0.8), target=(0, 0, 0), scale=0.2475),
        "rear": dict(res=(1600, 600), ortho=True, loc=(0, 0.8, 0.024), target=(0, 0, 0.024), scale=0.205),
        "side": dict(res=(1600, 700), ortho=True, loc=(-0.8, 0, 0.026), target=(0, 0, 0.026), scale=0.252),
    }
    times = {}
    for name, vw in views.items():
        scene.render.resolution_x, scene.render.resolution_y = vw["res"]
        scene.render.resolution_percentage = 100
        if vw["ortho"]:
            cam_d.type = "ORTHO"
            cam_d.ortho_scale = vw["scale"]
            cam.location = vw["loc"]
        else:
            cam_d.type = "PERSP"
            cam_d.lens = vw["lens"]
            az, el = math.radians(vw["az"]), math.radians(vw["el"])
            tgt = Vector(vw["target"])
            cam.location = tgt + vw["dist"] * Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        cam_d.clip_start, cam_d.clip_end = 0.01, 5
        look_at(cam, vw["target"])
        if name == "top":
            cam.rotation_euler = (0, 0, 0)
        scene.render.filepath = os.path.join(PREV, "device_%s.png" % name)
        t = time.time()
        bpy.ops.render.render(write_still=True)
        times[name] = round(time.time() - t, 2)
        print("rendered", name, times[name], "s")
    with open(os.path.join(PREV, "render_times.json"), "w") as fh:
        json.dump(times, fh)

tris = 0
dg = bpy.context.evaluated_depsgraph_get()
for ob in COL.objects:
    if ob.type == "MESH":
        me = ob.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        ob.evaluated_get(dg).to_mesh_clear()
print("TRIS", tris)
