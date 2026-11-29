"""Posing helpers for the promo hands (import inside Blender after loading/appending hands.blend).

    import sys; sys.path.append(BLENDER_DIR); import hands_pose as hp
    R = hp.HandPoser("R")
    M = R.ctrl_over(pad_top_world, "index", yaw=20)          # wrist matrix that hovers index above the pad
    R.pose(M, strikes={"index": (pad_top_world, 1.0)})      # 1.0 = fingertip on the pad
    R.key(frame)                                            # keyframe Ctrl + 5 IK targets

Conventions (Ctrl local space, see hand_rest.json): +Y wrist->fingertips, +Z back of hand,
+X = Y x Z. yaw = rotation about world Z (+ turns the fingers toward -X), pitch = about the
hand's X (+ lifts the fingertips), roll = about the hand's Y (+ tips the pinky side... see doc).
"""
import json, math, os
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
FINGERS = ("thumb", "index", "middle", "ring", "pinky")
_REST = None

def rest():
    global _REST
    if _REST is None:
        with open(os.path.join(HERE, "hand_rest.json")) as fh:
            _REST = json.load(fh)
    return _REST

def rot(yaw=0.0, pitch=0.0, roll=0.0):
    """World rotation for the hand: yaw about Z, then pitch about the hand X, then roll about hand Y."""
    return (Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(pitch), 4, "X")
            @ Matrix.Rotation(math.radians(roll), 4, "Y"))

class HandPoser:
    def __init__(self, side):
        self.side = side
        self.ctrl = bpy.data.objects["Ctrl_%s" % side]
        self.ik = {fn: bpy.data.objects["IK_%s_%s" % (side, fn)] for fn in FINGERS}
        self.fingers = rest()["hands"][side]["fingers"]
        for o in [self.ctrl] + list(self.ik.values()):
            o.rotation_mode = "XYZ"
        self._last_e = None   # keeps successive wrist Eulers compatible (no 360-degree flips between keys)

    def hover_tip(self, fn):
        return Vector(self.fingers[fn]["hover_tip"])

    def ctrl_over(self, point, fn, yaw=0.0, pitch=0.0, roll=0.0, hover=0.012):
        """Wrist matrix that puts finger `fn`'s relaxed fingertip `hover` m straight above `point`."""
        R = rot(yaw, pitch, roll)
        off = R.to_3x3() @ self.hover_tip(fn)
        loc = Vector(point) + Vector((0, 0, hover)) - off
        return Matrix.Translation(loc) @ R

    def rest_target(self, M, fn):
        return M @ self.hover_tip(fn)

    def follow(self, M, strikes, reach_frac=0.97):
        """Wrist dip: translate M toward the strike points just enough that every striking
        finger stays within reach_frac of its full length (a straight finger can't hit exactly
        and looks locked). Returns the adjusted matrix."""
        shift = Vector((0, 0, 0))
        for _ in range(3):
            worst = Vector((0, 0, 0))
            for fn, (c, a) in strikes.items():
                if a <= 0: continue
                root = (Matrix.Translation(shift) @ M) @ Vector(self.fingers[fn]["root_joint"])
                tgt = self.rest_target(Matrix.Translation(shift) @ M, fn).lerp(Vector(c), min(1.0, a))
                v = tgt - root; L = self.fingers[fn]["reach_max"] * reach_frac
                if v.length > L:
                    need = v.normalized() * (v.length - L)
                    if need.length > worst.length: worst = need
            if worst.length < 1e-5: break
            shift += worst
        return Matrix.Translation(shift) @ M

    def pose(self, M, strikes=None, extra=None, follow=True):
        """Set Ctrl to matrix M (dipped toward the pads if follow and a strike is out of reach).
        strikes: {finger: (contact_point_world, amount -0.6..1)}; extra: {finger: world offset}.
        Returns the matrix actually used for the wrist."""
        if follow and strikes:
            M = self.follow(M, strikes)
        loc, q, _ = M.decompose()
        e = q.to_euler("XYZ", self._last_e) if self._last_e is not None else q.to_euler("XYZ")
        self.ctrl.location = loc; self.ctrl.rotation_euler = e; self._last_e = e.copy()
        for fn in FINGERS:
            p = self.rest_target(M, fn)
            if extra and fn in extra:
                p = p + Vector(extra[fn])
            if strikes and fn in strikes:
                c, a = strikes[fn]
                p = p.lerp(Vector(c), max(-0.6, min(1.0, a)))  # negative = wind-up lift
            self.ik[fn].location = p
        return M

    def key(self, frame):
        self.ctrl.keyframe_insert("location", frame=frame)
        self.ctrl.keyframe_insert("rotation_euler", frame=frame)
        for o in self.ik.values():
            o.keyframe_insert("location", frame=frame)

def strike_amount(t, t_hit, pre=0.10, down=0.045, hold=0.03, up=0.12):
    """0..1 envelope for a finger strike landing at t_hit (seconds).
    Small wind-up lift (negative) before the down-stroke, contact hold, then release."""
    dt = t - t_hit
    if dt < -(down + pre) or dt > hold + up:
        return 0.0
    if dt < -down:                       # wind-up: lift a little (returns a negative amount)
        u = (dt + down + pre) / pre
        return -0.35 * math.sin(math.pi * u)
    if dt < 0:                           # fast down-stroke, ease-in (accelerating into the pad)
        u = (dt + down) / down
        return u * u
    if dt < hold:
        return 1.0
    u = (dt - hold) / up                 # release, ease-out
    return 1.0 - (1 - (1 - u) ** 3)
