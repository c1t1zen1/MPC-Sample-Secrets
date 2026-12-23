"""MPC Sample Secrets promo — cel-shaded anime hands.

Run headless:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_hands.py

Builds Hand_L/Hand_R (one clean SDF-meshed surface each), Nails_L/R, Sleeve_L/R,
armatures Rig_L/Rig_R with per-finger IK, world-space Ctrl_L/Ctrl_R wrist controllers
and unparented IK_<L|R>_<finger> targets. Saves hands.blend and hand_rest.json next to
this file. Units: metres. Contract: see ../DESIGN.md and hands_api.md.

Hand space (= Ctrl local space): origin at the wrist joint centre, +Y toward the
fingertips, +Z out of the back of the hand, +X = Y x Z (right hand: pinky side;
left hand: thumb side).
"""
import bpy, bmesh, math, json, os, sys, time
import numpy as np
import openvdb as vdb
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
VOX = 0.0006          # SDF voxel size (m)
T0 = time.time()

def log(*a):
    print("[hands %5.1fs]" % (time.time() - T0), *a, flush=True)

# ----------------------------------------------------------------------------
# Skeleton (RIGHT hand, rest pose). Points in hand space.
# ----------------------------------------------------------------------------
def dir_yp(yaw, pitch):
    y, p = math.radians(yaw), math.radians(pitch)
    return np.array([math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), math.sin(p)])

FINGER_DEF = {
    #          MCP joint centre            yaw   phalanx lengths            radii at MCP, PIP, DIP, tip   metacarpal base
    "index":  ((-0.0255, 0.0905, -0.0020), -7.0, (0.0420, 0.0250, 0.0215), (0.0080, 0.0071, 0.0064, 0.0057), (-0.0165, 0.012, -0.001)),
    "middle": ((-0.0065, 0.0950,  0.0000), -1.0, (0.0455, 0.0280, 0.0235), (0.0083, 0.0074, 0.0066, 0.0059), (-0.0045, 0.010,  0.001)),
    "ring":   (( 0.0120, 0.0905, -0.0020),  5.0, (0.0430, 0.0270, 0.0225), (0.0078, 0.0070, 0.0062, 0.0056), ( 0.0075, 0.012, -0.001)),
    "pinky":  (( 0.0290, 0.0815, -0.0060), 12.0, (0.0340, 0.0205, 0.0195), (0.0069, 0.0062, 0.0056, 0.0050), ( 0.0175, 0.017, -0.004)),
}
REST_PITCH = (-6.0, -14.0, -22.0)       # slight natural curl so IK bends the right way
THUMB_DEF = dict(cmc=(-0.0200, 0.0220, -0.0100),
                 yawpitch=((-34.0, -12.0), (-15.0, -16.0), (-4.0, -20.0)),
                 lens=(0.0460, 0.0330, 0.0280),
                 radii=(0.0118, 0.0097, 0.0085, 0.0075),
                 dorsal=(-0.75, 0.0, 0.66))
FINGERS = ["thumb", "index", "middle", "ring", "pinky"]

def build_skeleton():
    sk = {}
    for name, (mcp, yaw, lens, radii, base) in FINGER_DEF.items():
        J = [np.array(mcp, float)]
        dirs = []
        for i in range(3):
            d = dir_yp(yaw, REST_PITCH[i]); dirs.append(d)
            J.append(J[-1] + lens[i] * d)
        sk[name] = dict(joints=J, dirs=dirs, lens=lens, radii=radii, base=np.array(base, float),
                        dorsal=np.array((0.0, 0.0, 1.0)))
    J = [np.array(THUMB_DEF["cmc"], float)]; dirs = []
    for i, (yw, pt) in enumerate(THUMB_DEF["yawpitch"]):
        d = dir_yp(yw, pt); dirs.append(d)
        J.append(J[-1] + THUMB_DEF["lens"][i] * d)
    sk["thumb"] = dict(joints=J, dirs=dirs, lens=THUMB_DEF["lens"], radii=THUMB_DEF["radii"], base=None,
                       dorsal=np.array(THUMB_DEF["dorsal"], float) / np.linalg.norm(THUMB_DEF["dorsal"]))
    sk["_wrist"] = (np.array((0.0, -0.075, -0.001)), np.array((0.0, 0.004, 0.0)))
    return sk

def mirror_skeleton(sk):
    M = np.array((-1.0, 1.0, 1.0))
    out = {}
    for k, v in sk.items():
        if k == "_wrist":
            out[k] = (v[0] * M, v[1] * M); continue
        out[k] = dict(joints=[j * M for j in v["joints"]], dirs=[d * M for d in v["dirs"]], lens=v["lens"],
                      radii=v["radii"], base=None if v["base"] is None else v["base"] * M, dorsal=v["dorsal"] * M)
    return out

# ----------------------------------------------------------------------------
# SDF primitives (vectorised over grid blocks)
# ----------------------------------------------------------------------------
def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)

def sd_round_cone(X, Y, Z, a, b, r1, r2):
    ba = b - a; l2 = float(ba.dot(ba)); rr = r1 - r2; a2 = l2 - rr * rr; il2 = 1.0 / l2
    px, py, pz = X - a[0], Y - a[1], Z - a[2]
    y = px * ba[0] + py * ba[1] + pz * ba[2]
    z = y - l2
    qx = px * l2 - ba[0] * y; qy = py * l2 - ba[1] * y; qz = pz * l2 - ba[2] * y
    x2 = qx * qx + qy * qy + qz * qz
    y2 = y * y * l2; z2 = z * z * l2
    k = np.sign(rr) * rr * rr * x2
    d_end = np.sqrt(x2 + z2) * il2 - r2
    d_start = np.sqrt(x2 + y2) * il2 - r1
    d_mid = (np.sqrt(x2 * a2 * il2) + y * rr) * il2 - r1
    return np.where(np.sign(z) * a2 * z2 > k, d_end, np.where(np.sign(y) * a2 * y2 < k, d_start, d_mid))

def sd_ellipsoid(X, Y, Z, c, r):
    q = np.sqrt(((X - c[0]) / r[0]) ** 2 + ((Y - c[1]) / r[1]) ** 2 + ((Z - c[2]) / r[2]) ** 2)
    return (q - 1.0) * min(r)

def sd_ellip_capsule_y(X, Y, Z, y0, y1, cx, cz, rx, rz):
    qy = np.clip(Y, y0, y1)
    q = np.sqrt(((X - cx) / rx) ** 2 + ((Y - qy) / rz) ** 2 + ((Z - cz) / rz) ** 2)
    return (q - 1.0) * min(rx, rz)

class Grid:
    def __init__(self, lo, hi, vox):
        self.lo = np.array(lo, float); self.vox = vox
        self.n = np.ceil((np.array(hi) - self.lo) / vox).astype(int) + 1
        self.ax = [self.lo[i] + np.arange(self.n[i]) * vox for i in range(3)]

    def new(self, val=0.05):
        return np.full(tuple(self.n), val, dtype=np.float64)

    def block(self, lo, hi):
        i0 = np.clip(np.floor((np.array(lo) - self.lo) / self.vox).astype(int), 0, self.n - 1)
        i1 = np.clip(np.ceil((np.array(hi) - self.lo) / self.vox).astype(int) + 1, 1, self.n)
        sl = tuple(slice(i0[i], i1[i]) for i in range(3))
        X, Y, Z = np.meshgrid(self.ax[0][sl[0]], self.ax[1][sl[1]], self.ax[2][sl[2]], indexing="ij")
        return sl, X, Y, Z

def add_prim(grid, field, lo, hi, fn, k, mode="smin"):
    sl, X, Y, Z = grid.block(lo, hi)
    d = fn(X, Y, Z)
    field[sl] = smin(field[sl], d, k) if mode == "smin" else np.minimum(field[sl], d)

def aabb_seg(a, b, r, pad):
    lo = np.minimum(a, b) - r - pad; hi = np.maximum(a, b) + r + pad
    return lo, hi

def hand_sdf(sk):
    grid = Grid((-0.080, -0.085, -0.075), (0.055, 0.205, 0.035), VOX)
    log("grid", grid.n, "voxels %.1fM" % (np.prod(grid.n) / 1e6))
    # block padding must exceed every later blend radius (max k = 0.022), otherwise the
    # field steps at block edges and the surface gets sub-mm seams the outline hull exposes
    pad = 0.024
    # ---- palm group --------------------------------------------------------
    palm = grid.new()
    for name in ("index", "middle", "ring", "pinky"):
        f = sk[name]; a = f["base"]; b = f["joints"][0]
        r1, r2 = 0.0074, f["radii"][0] + 0.0014
        lo, hi = aabb_seg(a, b, max(r1, r2), pad + 0.016)
        add_prim(grid, palm, lo, hi, lambda X, Y, Z, a=a, b=b, r1=r1, r2=r2: sd_round_cone(X, Y, Z, a, b, r1, r2), 0.022)
    M = sk["index"]["base"][0] < 0  # right hand when index base is at -X
    sx = 1.0 if M else -1.0
    ell = [((0.0015 * sx, 0.047, 0.0004), (0.0335, 0.0505, 0.0104), 0.010),  # smooth dorsal plate (no metacarpal ridges)
           ((0.003 * sx, 0.052, -0.0058), (0.0270, 0.0350, 0.0098), 0.010),   # palm pad
           ((-0.0180 * sx, 0.032, -0.0082), (0.0125, 0.0230, 0.0108), 0.010), # thenar
           ((0.0215 * sx, 0.040, -0.0055), (0.0095, 0.0280, 0.0095), 0.008)]  # hypothenar
    for c, r, k in ell:
        c = np.array(c); r = np.array(r)
        add_prim(grid, palm, c - r - pad - k, c + r + pad + k, lambda X, Y, Z, c=c, r=r: sd_ellipsoid(X, Y, Z, c, r), k)
    w0, w1 = sk["_wrist"]
    add_prim(grid, palm, (-0.04, w0[1] - 0.03, -0.035), (0.04, w1[1] + 0.03, 0.03),
             lambda X, Y, Z: sd_ellip_capsule_y(X, Y, Z, w0[1], w1[1], 0.0, -0.0005, 0.0240, 0.0162), 0.012)
    # ---- thumb (blended into the palm: thenar web) --------------------------
    th = sk["thumb"]; J = th["joints"]; R = th["radii"]
    thumb = grid.new()
    segs = [(J[0], J[1], R[0], R[1]), (J[1], J[2], R[1], R[2]), (J[2], J[3] - th["dirs"][2] * R[3], R[2], R[3])]
    for a, b, r1, r2 in segs:
        lo, hi = aabb_seg(a, b, max(r1, r2), pad)
        add_prim(grid, thumb, lo, hi, lambda X, Y, Z, a=a, b=b, r1=r1, r2=r2: sd_round_cone(X, Y, Z, a, b, r1, r2), 0.003)
    for jj, rr in ((J[2], R[2]),):  # IP knuckle bump
        c = jj + th["dorsal"] * 0.30 * rr
        add_prim(grid, thumb, c - rr - pad, c + rr + pad, lambda X, Y, Z, c=c, r=0.82 * rr: np.sqrt((X - c[0]) ** 2 + (Y - c[1]) ** 2 + (Z - c[2]) ** 2) - r, 0.002)
    palm = smin(palm, thumb, 0.012)
    # ---- fingers: smooth within a finger, hard min between fingers ---------
    fingers = grid.new()
    for name in ("index", "middle", "ring", "pinky"):
        f = sk[name]; J = f["joints"]; R = f["radii"]; D = f["dirs"]
        one = grid.new()
        segs = [(J[0] - D[0] * 0.006, J[1], R[0], R[1]), (J[1], J[2], R[1], R[2]), (J[2], J[3] - D[2] * R[3], R[2], R[3])]
        for a, b, r1, r2 in segs:
            lo, hi = aabb_seg(a, b, max(r1, r2), pad)
            add_prim(grid, one, lo, hi, lambda X, Y, Z, a=a, b=b, r1=r1, r2=r2: sd_round_cone(X, Y, Z, a, b, r1, r2), 0.0025)
        for jj, rr in ((J[1], R[1]), (J[2], R[2])):   # PIP/DIP knuckle bumps on the dorsal side
            c = jj + np.array((0, 0, 1.0)) * 0.32 * rr
            add_prim(grid, one, c - rr - pad, c + rr + pad, lambda X, Y, Z, c=c, r=0.84 * rr: np.sqrt((X - c[0]) ** 2 + (Y - c[1]) ** 2 + (Z - c[2]) ** 2) - r, 0.0022)
        fingers = smin(fingers, one, 0.0030)
    sdf = smin(palm, fingers, 0.0068)
    return grid, sdf

def sdf_to_mesh(grid, sdf, name):
    g = vdb.FloatGrid(0.05)
    g.copyFromArray(sdf.astype(np.float32), ijk=(0, 0, 0), tolerance=0.0)
    pts, quads = g.convertToQuads(0.0)
    pts = np.asarray(pts, dtype=np.float64) * grid.vox + grid.lo
    quads = np.asarray(quads, dtype=np.int64)
    log("mesh", name, "verts", len(pts), "quads", len(quads))
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts.tolist(), [], quads.tolist())
    me.update()
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for _ in range(8):
        bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # keep only the largest connected piece (drops any stray voxel islands)
    bm.verts.ensure_lookup_table()
    seen = set(); best = []
    for v in bm.verts:
        if v.index in seen: continue
        stack = [v]; comp = []
        seen.add(v.index)
        while stack:
            x = stack.pop(); comp.append(x)
            for e in x.link_edges:
                o = e.other_vert(x)
                if o.index not in seen:
                    seen.add(o.index); stack.append(o)
        if len(comp) > len(best): best = comp
    keep = set(id(v) for v in best)
    junk = [v for v in bm.verts if id(v) not in keep]
    if junk:
        bmesh.ops.delete(bm, geom=junk, context="VERTS")
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    return me

# ----------------------------------------------------------------------------
# Geometry helpers for weights / attributes
# ----------------------------------------------------------------------------
def seg_dist(P, a, b):
    ab = b - a
    t = np.clip(((P - a) @ ab) / float(ab @ ab), 0.0, 1.0)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1), t

def bone_segments(sk):
    """name -> (head, tail) for every deform bone except 'hand'."""
    segs = {}
    for fn in FINGERS:
        J = sk[fn]["joints"]
        for i in range(3):
            segs["%s.%02d" % (fn, i + 1)] = (J[i], J[i + 1])
    return segs

def palm_segments(sk):
    s = [sk["_wrist"]]
    for fn in ("index", "middle", "ring", "pinky"):
        s.append((sk[fn]["base"], sk[fn]["joints"][0]))
    return s

def compute_weights(P, sk):
    segs = bone_segments(sk)
    names = ["hand"] + list(segs.keys())
    D = np.zeros((len(P), len(names)))
    D[:, 0] = np.min(np.stack([seg_dist(P, a, b)[0] for a, b in palm_segments(sk)], 1), 1)
    for j, n in enumerate(names[1:], 1):
        D[:, j] = seg_dist(P, *segs[n])[0]
    nearest = np.argmin(D, 1)
    chain_of = {n: n.split(".")[0] for n in names[1:]}
    W = np.zeros_like(D)
    eps = 0.0005
    inv = (D + eps) ** -6.0
    for j, n in enumerate(names):
        rows = nearest == j
        if not rows.any(): continue
        if n == "hand":
            cand = [0] + [names.index(f + ".01") for f in FINGERS]
        else:
            ch = chain_of[n]
            cand = [0] + [names.index("%s.%02d" % (ch, i)) for i in (1, 2, 3)]
        sub = inv[np.ix_(rows, cand)]
        sub = sub / sub.sum(1, keepdims=True)
        sub[sub < 0.02] = 0.0
        sub = sub / sub.sum(1, keepdims=True)
        W[np.ix_(rows, cand)] = sub
    return names, W, D, nearest

def smooth_weights(W, edges, iters=24, alpha=0.5):
    """Diffuse weights over the mesh graph so neighbouring finger chains blend instead of
    switching hard at the webs (hard switches fold the skin and the outline hull pokes through)."""
    n = len(W); e0, e1 = edges[:, 0], edges[:, 1]
    deg = np.bincount(e0, minlength=n) + np.bincount(e1, minlength=n)
    deg = np.maximum(deg, 1).astype(np.float64)
    for _ in range(iters):
        acc = np.empty_like(W)
        for j in range(W.shape[1]):
            acc[:, j] = np.bincount(e0, weights=W[e1, j], minlength=n) + np.bincount(e1, weights=W[e0, j], minlength=n)
        W = (1 - alpha) * W + alpha * acc / deg[:, None]
    W[W < 0.01] = 0.0
    return W / W.sum(1, keepdims=True)

def finger_param(P, sk, fn):
    """arc-length parameter 0 (MCP) .. 1 (tip) along a finger polyline, plus distance."""
    J = sk[fn]["joints"]; L = sum(sk[fn]["lens"])
    best_d = np.full(len(P), 1e9); best_s = np.zeros(len(P)); acc = 0.0
    for i in range(3):
        d, t = seg_dist(P, J[i], J[i + 1])
        s = (acc + t * sk[fn]["lens"][i]) / L
        m = d < best_d
        best_d[m] = d[m]; best_s[m] = s[m]; acc += sk[fn]["lens"][i]
    return best_s, best_d

def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)

def skin_attributes(P, sk, nearest, names):
    n = len(P)
    outline = np.ones(n); blush = np.zeros(n)
    for fn in FINGERS:
        s, d = finger_param(P, sk, fn)
        mine = np.array([names[k].split(".")[0] == fn for k in nearest])
        outline = np.where(mine, 1.0 - 0.48 * np.clip(s, 0, 1) ** 1.2, outline)
        # fingertip blush (palmar + tip) and knuckle blush (dorsal PIP)
        tipb = smoothstep(0.80, 0.97, s) * mine
        J = sk[fn]["joints"]; r = sk[fn]["radii"][1]
        kn = np.exp(-np.sum((P - (J[1] + sk[fn]["dorsal"] * r * 0.9)) ** 2, 1) / (2 * (0.45 * r) ** 2)) * mine
        blush = np.maximum(blush, np.maximum(tipb * 0.9, kn * 0.6))
    return outline, blush

# ----------------------------------------------------------------------------
# Nails: separate thin plates conforming to the distal phalanx
# ----------------------------------------------------------------------------
def make_nails(sk, name):
    verts, faces, hl, owner = [], [], [], []
    for fn in FINGERS:
        f = sk[fn]; J2, T = f["joints"][2], f["joints"][3]
        a = (T - J2) / np.linalg.norm(T - J2)
        D = f["dorsal"]; z = D - (D @ a) * a; z /= np.linalg.norm(z)
        x = np.cross(a, z)
        r2, r3 = f["radii"][2], f["radii"][3]
        L = np.linalg.norm(T - J2)
        big = fn == "thumb"
        t0, t1 = (0.36, 0.90) if big else (0.40, 0.90)
        phi_max = math.radians(54 if big else 50)
        rows, cols = 14, 12
        base = len(verts)
        grid_idx = []
        for i in range(rows + 1):
            t = t0 + (t1 - t0) * i / rows
            q = (t - (t0 + t1) / 2) / ((t1 - t0) / 2)
            w = (1 - abs(q) ** 4) ** 0.25 if abs(q) < 1 else 0.0
            w = max(w, 0.18) if i in (0, rows) else w
            row = []
            for j in range(cols + 1):
                ph = (-1 + 2 * j / cols) * phi_max * (0.55 + 0.45 * w) if i in (0, rows) else (-1 + 2 * j / cols) * phi_max * w
                n = math.cos(ph) * z + math.sin(ph) * x
                p0 = J2 + a * (t * L)
                # radius of the finger surface along n from the axis point: bisection on the distal SDF
                lo_r, hi_r = 0.0, 0.02
                for _ in range(30):
                    m = 0.5 * (lo_r + hi_r); p = p0 + n * m
                    d = sd_round_cone(np.array([p[0]]), np.array([p[1]]), np.array([p[2]]), J2, T - a * r3, r2, r3)[0]
                    if d < 0: lo_r = m
                    else: hi_r = m
                p = p0 + n * (lo_r + 0.00018)
                row.append(len(verts)); verts.append(tuple(p))
                # painted anime glint: elongated blob toward the upper-left of the nail
                hl.append(float(math.exp(-(((t - 0.70) / 0.075) ** 2) - (((ph / phi_max) + 0.28) / 0.17) ** 2)))
                owner.append(fn)
            grid_idx.append(row)
        for i in range(rows):
            for j in range(cols):
                faces.append((grid_idx[i][j], grid_idx[i][j + 1], grid_idx[i + 1][j + 1], grid_idx[i + 1][j]))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces); me.update()
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    at = me.attributes.new("nail_hl", "FLOAT", "POINT")
    at.data.foreach_set("value", np.array(hl, np.float32))
    return me, owner

# ----------------------------------------------------------------------------
# Sleeve: black hoodie cuff + sleeve with a red trim stripe
# ----------------------------------------------------------------------------
def make_sleeve(name, mirror=False):
    ys = [-0.006, -0.009, -0.0145, -0.0185, -0.024, -0.034, -0.044, -0.054, -0.060, -0.066,
          -0.085, -0.11, -0.14, -0.17, -0.20, -0.23, -0.26]
    nseg = 48
    verts, faces, rings = [], [], []
    for i, y in enumerate(ys):
        cuff = y > -0.058
        u = max(0.0, (-y - 0.06) / 0.20)
        rx = 0.0315 + 0.0012 * (y < -0.009) + 0.016 * u
        rz = 0.0240 + 0.0010 * (y < -0.009) + 0.015 * u
        drop = -math.tan(math.radians(10.0)) * max(0.0, -y - 0.05)   # sleeve bends down toward the elbow
        ring = []
        for j in range(nseg):
            ang = 2 * math.pi * j / nseg
            rib = 0.00035 * math.cos(ang * 18) if cuff and i > 1 else 0.0
            fold = 0.0
            if not cuff:
                fold = 0.0016 * math.sin(ang * 3 + y * 90) * min(1.0, (-y - 0.058) / 0.03) + 0.0009 * math.sin(ang * 7 - y * 150)
            r_x = rx + rib + fold; r_z = rz + rib + fold
            x = r_x * math.cos(ang); z = r_z * math.sin(ang) - 0.001 + drop
            if i == 0:   # roll the cuff lip inward a touch
                x *= 0.985; z = z * 0.985
            ring.append(len(verts)); verts.append(((-x if mirror else x), y, z))
        rings.append(ring)
    mat_idx = []
    for i in range(len(ys) - 1):
        trim = abs((ys[i] + ys[i + 1]) / 2 - (-0.0165)) < 0.0025
        for j in range(nseg):
            a, b = rings[i][j], rings[i][(j + 1) % nseg]
            c, d = rings[i + 1][(j + 1) % nseg], rings[i + 1][j]
            faces.append((a, b, c, d) if not mirror else (a, d, c, b))
            mat_idx.append(1 if trim else 0)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces); me.update()
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    for p, mi in zip(me.polygons, mat_idx):
        p.use_smooth = True; p.material_index = mi
    return me

# ----------------------------------------------------------------------------
# Materials (EEVEE toon)
# ----------------------------------------------------------------------------
def srgb(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple([(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c] + [1.0])

def mix_sockets(node):
    ins = [s for s in node.inputs if s.type == "RGBA"]
    out = [s for s in node.outputs if s.type == "RGBA"][0]
    fac = [s for s in node.inputs if s.type == "VALUE"][0]
    return fac, ins[0], ins[1], out

def new_mix(nt, blend="MIX"):
    n = nt.nodes.new("ShaderNodeMix"); n.data_type = "RGBA"; n.blend_type = blend; n.clamp_result = False
    return n

def value_node(nt, name, v, loc):
    n = nt.nodes.new("ShaderNodeValue"); n.name = n.label = name; n.outputs[0].default_value = v; n.location = loc
    return n

def make_toon(name, lit, shadow, rim="#ffd9c2", rim_strength=0.35, threshold=0.20, tint=0.35,
              attr_layers=None):
    """attr_layers: list of (attribute_name, ramp_spec, lit_hex, shadow_hex) painted over the base.
    ramp_spec = list of (pos, value) constant stops producing the mask."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear(); L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (1400, 0)
    diff = nt.nodes.new("ShaderNodeBsdfDiffuse"); diff.location = (-900, 200)
    diff.inputs["Color"].default_value = (1, 1, 1, 1)
    s2r = nt.nodes.new("ShaderNodeShaderToRGB"); s2r.location = (-700, 200); L(diff.outputs[0], s2r.inputs[0])
    bw = nt.nodes.new("ShaderNodeRGBToBW"); bw.location = (-500, 300); L(s2r.outputs["Color"], bw.inputs[0])
    thr = value_node(nt, "ToonThreshold", threshold, (-700, 450))
    band = nt.nodes.new("ShaderNodeMath"); band.operation = "GREATER_THAN"; band.location = (-300, 350)
    L(bw.outputs[0], band.inputs[0]); L(thr.outputs[0], band.inputs[1])
    base = new_mix(nt); base.location = (-100, 250)
    f, a, b, o = mix_sockets(base); L(band.outputs[0], f); a.default_value = srgb(shadow); b.default_value = srgb(lit)
    cur = o
    # painted layers (nails, blush...) — each mixes its own lit/shadow pair by the band
    for (attr, stops, lhex, shex) in (attr_layers or []):
        at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_type = "GEOMETRY"; at.attribute_name = attr
        ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.interpolation = "CONSTANT"
        el = ramp.color_ramp.elements
        el[0].position = 0.0; el[0].color = (0, 0, 0, 1)
        el[1].position = 1.0; el[1].color = (stops[-1][1],) * 3 + (1,)
        for pos, val in stops:
            if pos <= 0.0: el[0].color = (val, val, val, 1); continue
            e = el.new(pos); e.color = (val, val, val, 1)
        L(at.outputs["Fac"], ramp.inputs[0])
        pair = new_mix(nt); pf, pa, pb, po = mix_sockets(pair); L(band.outputs[0], pf)
        pa.default_value = srgb(shex); pb.default_value = srgb(lhex)
        lay = new_mix(nt); lf, la, lb, lo = mix_sockets(lay)
        L(ramp.outputs["Color"], lf); L(cur, la); L(po, lb)
        cur = lo
    # light colour tint: chroma of the incoming light (keeps red/amber rims readable)
    sep = nt.nodes.new("ShaderNodeSeparateColor"); L(s2r.outputs["Color"], sep.inputs[0])
    mx1 = nt.nodes.new("ShaderNodeMath"); mx1.operation = "MAXIMUM"; L(sep.outputs[0], mx1.inputs[0]); L(sep.outputs[1], mx1.inputs[1])
    mx2 = nt.nodes.new("ShaderNodeMath"); mx2.operation = "MAXIMUM"; L(mx1.outputs[0], mx2.inputs[0]); L(sep.outputs[2], mx2.inputs[1])
    eps = nt.nodes.new("ShaderNodeMath"); eps.operation = "MAXIMUM"; eps.inputs[1].default_value = 0.03
    L(mx2.outputs[0], eps.inputs[0])
    div = nt.nodes.new("ShaderNodeVectorMath"); div.operation = "DIVIDE"
    L(s2r.outputs["Color"], div.inputs[0]); L(eps.outputs[0], div.inputs[1])
    clampv = nt.nodes.new("ShaderNodeVectorMath"); clampv.operation = "MINIMUM"
    clampv.inputs[1].default_value = (1.0, 1.0, 1.0); L(div.outputs[0], clampv.inputs[0])
    tint_amt = value_node(nt, "TintAmount", tint, (200, -300))
    tmix = new_mix(nt); tf, ta, tb, to = mix_sockets(tmix); L(tint_amt.outputs[0], tf)
    ta.default_value = (1, 1, 1, 1); L(clampv.outputs[0], tb)
    mult = new_mix(nt, "MULTIPLY"); mf, ma, mb, mo = mix_sockets(mult); mf.default_value = 1.0
    L(cur, ma); L(to, mb)
    # warm rim on the lit side
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    rr = nt.nodes.new("ShaderNodeMapRange"); rr.inputs["From Min"].default_value = 0.74; rr.inputs["From Max"].default_value = 0.86
    L(lw.outputs["Facing"], rr.inputs["Value"])
    rs = value_node(nt, "RimStrength", rim_strength, (600, -400))
    rm1 = nt.nodes.new("ShaderNodeMath"); rm1.operation = "MULTIPLY"; L(rr.outputs["Result"], rm1.inputs[0]); L(band.outputs[0], rm1.inputs[1])
    rm2 = nt.nodes.new("ShaderNodeMath"); rm2.operation = "MULTIPLY"; L(rm1.outputs[0], rm2.inputs[0]); L(rs.outputs[0], rm2.inputs[1])
    add = new_mix(nt, "ADD"); af, aa, ab, ao = mix_sockets(add); L(rm2.outputs[0], af); L(mo, aa); ab.default_value = srgb(rim)
    em = nt.nodes.new("ShaderNodeEmission"); em.location = (1200, 0); L(ao, em.inputs["Color"]); em.inputs["Strength"].default_value = 1.0
    L(em.outputs[0], out.inputs["Surface"])
    return m

def make_flat(name, hexcol, backface=True):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = srgb(hexcol); em.inputs["Strength"].default_value = 1.0
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    m.use_backface_culling = backface
    if hasattr(m, "use_backface_culling_shadow"): m.use_backface_culling_shadow = True
    return m

def make_nail_mat():
    # nail body toon + crisp glint from the nail_hl attribute
    return make_toon("M_Nail_Toon", "#fbe9e3", "#e2b4ad", rim="#ffffff", rim_strength=0.25, threshold=0.42, tint=0.30,
                     attr_layers=[("nail_hl", [(0.0, 0.0), (0.42, 1.0)], "#ffffff", "#f4dcd8")])

# ----------------------------------------------------------------------------
# Rig
# ----------------------------------------------------------------------------
LIMITS = {  # degrees, relative to rest. Flexion = negative X (tip curls toward the palm).
    "01": dict(x=(-95, 24), z=(-24, 24), lock_y=True),
    "02": dict(x=(-110, 10), lock_y=True, lock_z=True),
    "03": dict(x=(-90, 10), lock_y=True, lock_z=True),
    "thumb.01": dict(x=(-40, 30), z=(-35, 35), lock_y=True),
    "thumb.02": dict(x=(-70, 12), lock_y=True, lock_z=True),
    "thumb.03": dict(x=(-85, 15), lock_y=True, lock_z=True),
}

def make_rig(side, sk, coll):
    S = side
    arm = bpy.data.armatures.new("Rig_%s" % S)
    arm.display_type = "OCTAHEDRAL"
    rig = bpy.data.objects.new("Rig_%s" % S, arm)
    coll.objects.link(rig)
    rig.show_in_front = False
    bpy.context.view_layer.objects.active = rig
    for o in bpy.context.view_layer.objects: o.select_set(False)
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones
    h = eb.new("hand"); h.head = (0, 0, 0); h.tail = (0, 0.08, 0); h.roll = 0.0
    for fn in FINGERS:
        f = sk[fn]; J = f["joints"]; prev = h
        for i in range(3):
            b = eb.new("%s.%02d" % (fn, i + 1))
            b.head = Vector(J[i]); b.tail = Vector(J[i + 1])
            b.align_roll(Vector(f["dorsal"]))
            b.parent = prev; b.use_connect = i > 0
            prev = b
    bpy.ops.object.mode_set(mode="OBJECT")
    # controllers & IK targets
    ctrl = bpy.data.objects.new("Ctrl_%s" % S, None); ctrl.empty_display_type = "ARROWS"; ctrl.empty_display_size = 0.03
    coll.objects.link(ctrl)
    pb = rig.pose.bones["hand"]
    c = pb.constraints.new("COPY_TRANSFORMS"); c.target = ctrl; c.target_space = "WORLD"; c.owner_space = "WORLD"
    targets = {}
    for fn in FINGERS:
        t = bpy.data.objects.new("IK_%s_%s" % (S, fn), None)
        t.empty_display_type = "SPHERE"; t.empty_display_size = 0.0035
        coll.objects.link(t); targets[fn] = t
        t.location = Vector(sk[fn]["joints"][3])
        tip = rig.pose.bones["%s.03" % fn]
        ik = tip.constraints.new("IK"); ik.target = t; ik.chain_count = 3; ik.use_tail = True
        ik.use_stretch = False; ik.iterations = 500; ik.name = "IK"
        for i in (1, 2, 3):
            p = rig.pose.bones["%s.%02d" % (fn, i)]
            spec = LIMITS.get("%s.%02d" % (fn, i)) or LIMITS["%02d" % i]
            p.rotation_mode = "XYZ"
            p.lock_ik_y = spec.get("lock_y", False); p.lock_ik_z = spec.get("lock_z", False)
            if "x" in spec:
                p.use_ik_limit_x = True; p.ik_min_x = math.radians(spec["x"][0]); p.ik_max_x = math.radians(spec["x"][1])
            if "z" in spec and not p.lock_ik_z:
                p.use_ik_limit_z = True; p.ik_min_z = math.radians(spec["z"][0]); p.ik_max_z = math.radians(spec["z"][1])
            p.ik_stretch = 0.0
    rig["hand_side"] = S
    return rig, ctrl, targets

def add_armature_mod(obj, rig):
    m = obj.modifiers.new("Armature", "ARMATURE"); m.object = rig; m.use_vertex_groups = True
    obj.parent = rig
    return m

def add_outline(obj, thickness, mat_index_offset, vgroup=None, factor=0.35):
    s = obj.modifiers.new("Outline", "SOLIDIFY")
    s.thickness = thickness; s.offset = 1.0; s.use_flip_normals = True; s.use_rim = False
    s.material_offset = mat_index_offset; s.use_quality_normals = True
    if vgroup:
        s.vertex_group = vgroup; s.thickness_vertex_group = factor
    return s

# ----------------------------------------------------------------------------
# Hover pose: FK angles that define the relaxed "hovering over pads" fingertip offsets
# ----------------------------------------------------------------------------
HOVER_FK = {  # added rotation about bone X (deg) per joint, relative to rest
    "index": (-18, -27, -12), "middle": (-16, -29, -14), "ring": (-18, -31, -15), "pinky": (-20, -32, -15),
    "thumb": (6, -6, -10),
}

def pose_world_tip(rig, fn):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = rig.evaluated_get(dg)
    return ev.matrix_world @ ev.pose.bones["%s.03" % fn].tail

def set_ik_enabled(rig, on):
    for fn in FINGERS:
        rig.pose.bones["%s.03" % fn].constraints["IK"].mute = not on

def measure_hover(rig):
    set_ik_enabled(rig, False)
    for fn in FINGERS:
        for i, ang in enumerate(HOVER_FK[fn], 1):
            rig.pose.bones["%s.%02d" % (fn, i)].rotation_euler = (math.radians(ang), 0, 0)
    bpy.context.view_layer.update()
    tips = {fn: tuple(pose_world_tip(rig, fn)) for fn in FINGERS}
    for fn in FINGERS:
        for i in (1, 2, 3):
            rig.pose.bones["%s.%02d" % (fn, i)].rotation_euler = (0, 0, 0)
    set_ik_enabled(rig, True)
    bpy.context.view_layer.update()
    return tips

# ----------------------------------------------------------------------------
def main():
    # clean scene
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections): bpy.data.collections.remove(c)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"; scene.unit_settings.scale_length = 1.0
    coll = bpy.data.collections.new("Hands"); scene.collection.children.link(coll)

    skR = build_skeleton(); skL = mirror_skeleton(skR)
    grid, sdf = hand_sdf(skR)
    meR = sdf_to_mesh(grid, sdf, "Hand_R_mesh")
    P = np.zeros(len(meR.vertices) * 3); meR.vertices.foreach_get("co", P); P = P.reshape(-1, 3)
    names, W, D, nearest = compute_weights(P, skR)
    E = np.zeros(len(meR.edges) * 2, dtype=np.int64); meR.edges.foreach_get("vertices", E); E = E.reshape(-1, 2)
    W = smooth_weights(W, E)
    outline_w, blush = skin_attributes(P, skR, nearest, names)
    log("weights done; verts", len(P))

    # mirrored left mesh (same vertex order => same weights/attributes)
    meL = meR.copy(); meL.name = "Hand_L_mesh"
    PL = P * np.array((-1.0, 1, 1)); meL.vertices.foreach_set("co", PL.ravel())
    bm = bmesh.new(); bm.from_mesh(meL); bmesh.ops.reverse_faces(bm, faces=bm.faces); bm.to_mesh(meL); bm.free()
    meL.update()

    mat_skin = make_toon("M_Skin_Toon", "#f6dcc8", "#d9a092", rim="#fff0e4", rim_strength=0.22, threshold=0.42, tint=0.22,
                         attr_layers=[("blush", [(0.0, 0.0), (0.35, 0.0), (0.55, 1.0)], "#f3c0b4", "#cf8d86")])
    mat_out = make_flat("M_Outline", "#0d0f1a")
    mat_nail = make_nail_mat()
    mat_out_nail = make_flat("M_Outline_Nail", "#7a4a4c")
    mat_sleeve = make_toon("M_Sleeve_Toon", "#2a2a33", "#101016", rim="#5a5f7a", rim_strength=0.45, threshold=0.42, tint=0.45)
    mat_trim = make_toon("M_Trim_Toon", "#e4002b", "#8c0019", rim="#ff8a9c", rim_strength=0.35, threshold=0.42, tint=0.25)

    rest_json = {"units": "metres",
                 "ctrl_axes": {"+Y": "wrist -> fingertips", "+Z": "out of the back of the hand (dorsal)",
                               "+X": "Y x Z: right hand -> pinky side, left hand -> thumb side"},
                 "origin": "wrist joint centre (Ctrl location)", "hands": {}}

    for S, sk, me in (("R", skR, meR), ("L", skL, meL)):
        rig, ctrl, targets = make_rig(S, sk, coll)
        hand = bpy.data.objects.new("Hand_%s" % S, me); coll.objects.link(hand)
        me.materials.clear(); me.materials.append(mat_skin); me.materials.append(mat_out)
        for j, n in enumerate(names):
            vg = hand.vertex_groups.new(name=n)
            idx = np.nonzero(W[:, j] > 0)[0]
            for wv in np.unique(np.round(W[idx, j], 3)):
                sel = idx[np.round(W[idx, j], 3) == wv]
                vg.add(sel.tolist(), float(wv), "REPLACE")
        vg = hand.vertex_groups.new(name="outline_w");
        for wv in np.unique(np.round(outline_w, 2)):
            vg.add(np.nonzero(np.round(outline_w, 2) == wv)[0].tolist(), float(wv), "REPLACE")
        at = me.attributes.get("blush") or me.attributes.new("blush", "FLOAT", "POINT")
        at.data.foreach_set("value", blush.astype(np.float32))
        add_armature_mod(hand, rig)
        add_outline(hand, 0.00070, 1, "outline_w", 0.30)

        # nails (rigid to each distal bone)
        nme, owner = make_nails(sk, "Nails_%s_mesh" % S)
        nails = bpy.data.objects.new("Nails_%s" % S, nme); coll.objects.link(nails)
        nme.materials.append(mat_nail); nme.materials.append(mat_out_nail)
        for fn in FINGERS:
            g = nails.vertex_groups.new(name="%s.03" % fn)
            g.add([i for i, o in enumerate(owner) if o == fn], 1.0, "REPLACE")
        add_armature_mod(nails, rig)
        add_outline(nails, 0.00028, 1)

        # sleeve (rigid to the hand bone)
        sme = make_sleeve("Sleeve_%s_mesh" % S, mirror=(S == "L"))
        sleeve = bpy.data.objects.new("Sleeve_%s" % S, sme); coll.objects.link(sleeve)
        sme.materials.append(mat_sleeve); sme.materials.append(mat_trim); sme.materials.append(mat_out); sme.materials.append(mat_out)
        g = sleeve.vertex_groups.new(name="hand"); g.add(list(range(len(sme.vertices))), 1.0, "REPLACE")
        add_armature_mod(sleeve, rig)
        th = sleeve.modifiers.new("Fabric", "SOLIDIFY"); th.thickness = 0.0016; th.offset = -1.0; th.use_rim = True
        th.use_even_offset = True
        add_outline(sleeve, 0.0009, 2)

        # hover pose -> IK targets
        bpy.context.view_layer.update()
        tips = measure_hover(rig)
        for fn in FINGERS:
            targets[fn].location = Vector(tips[fn])
        bpy.context.view_layer.update()
        err = max((pose_world_tip(rig, fn) - Vector(tips[fn])).length for fn in FINGERS)
        log(S, "hover IK max error %.3f mm" % (err * 1000))

        per = {}
        for fn in FINGERS:
            f = sk[fn]; J = f["joints"]
            per[fn] = {"hover_tip": [round(v, 6) for v in tips[fn]],
                       "rest_tip_straightish": [round(float(v), 6) for v in J[3]],
                       "root_joint": [round(float(v), 6) for v in J[0]],
                       "segment_lengths": [round(float(v), 5) for v in f["lens"]],
                       "reach_max": round(float(sum(f["lens"])), 5),
                       "reach_comfort": [round(float(sum(f["lens"]) * 0.62), 5), round(float(sum(f["lens"]) * 0.95), 5)],
                       "tip_radius": f["radii"][3],
                       "wrist_to_tip_rest": round(float(np.linalg.norm(J[3])), 5)}
        lowest = min(tips[fn][2] for fn in FINGERS if fn != "thumb")
        rest_json["hands"][S] = {"fingers": per, "hover_lowest_fingertip_z": round(lowest, 5),
                                 "note": "hover_tip = fingertip position in Ctrl space for the relaxed hover pose"}
        rig.location = (0, 0, 0)

    # wrist-crease -> middle fingertip length check (crease ~4 mm distal of the joint)
    mid = skR["middle"]["joints"][3]
    rest_json["middle_tip_from_wrist_crease_m"] = round(float(np.linalg.norm(mid - np.array((0, 0.004, 0)))), 4)
    with open(os.path.join(HERE, "hand_rest.json"), "w") as fh:
        json.dump(rest_json, fh, indent=1)

    # tidy: collection for targets, park the hands apart for viewing
    scene.frame_start = 1; scene.frame_end = 1
    bpy.data.objects["Ctrl_R"].location = (0.07, 0, 0.12)
    bpy.data.objects["Ctrl_L"].location = (-0.07, 0, 0.12)
    for S in "LR":
        hj = rest_json["hands"][S]["fingers"]
        c = bpy.data.objects["Ctrl_%s" % S]
        for fn in FINGERS:
            bpy.data.objects["IK_%s_%s" % (S, fn)].location = c.matrix_world @ Vector(hj[fn]["hover_tip"])
    bpy.context.view_layer.update()
    path = os.path.join(HERE, "hands.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    log("saved", path)

main()
