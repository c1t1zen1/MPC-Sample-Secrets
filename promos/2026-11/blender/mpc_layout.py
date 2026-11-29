"""Shared MPC Sample layout (pure Python, no deps).

Panel-art units (u, v) come from ref/panel.js, traced from the User Guide v1.3.0 top view.
Chassis spans u 80..820, v 60..932 (v grows toward the player). Device size is Akai's
official 194 W x 236 D mm. World: metres, origin at the footprint centre on the desk,
+X right, +Y toward the rear/screen, +Z up.
"""
import math

W, D = 0.194, 0.236
U0, U1, V0, V1 = 80.0, 820.0, 60.0, 932.0
SX = W / (U1 - U0)          # m per unit, x
SY = D / (V1 - V0)          # m per unit, y
CORNER_R = 46 * (SX + SY) / 2  # plan corner radius (~12 mm)

Z_BASE = 0.0055     # top of the dark base tray
Z_FRONT = 0.024     # flat front section top surface
Z_REAR = 0.046      # ridge of the sloped rear hood
V_CREASE = 292.0    # slope starts (just in front of the black panel)
V_RIDGE = 70.0      # slope ends (rear lip)


def ux(u):
    return (u - 450.0) * SX


def vy(v):
    return (496.0 - v) * SY


Y_CREASE = vy(V_CREASE)
Y_RIDGE = vy(V_RIDGE)
SLOPE_ANGLE = math.atan2(Z_REAR - Z_FRONT, Y_RIDGE - Y_CREASE)  # rad, ~20 deg


def surface_z(y):
    """Top surface height of the chassis at world y (no controls)."""
    if y <= Y_CREASE:
        return Z_FRONT
    if y >= Y_RIDGE:
        return Z_REAR
    return Z_FRONT + (y - Y_CREASE) / (Y_RIDGE - Y_CREASE) * (Z_REAR - Z_FRONT)


def on_slope(v):
    return v < V_CREASE


# ---- controls -------------------------------------------------------------
# name: (u, v, w_units, h_units, colour kind, legend, SHIFT legend, extra)
BUTTONS = {
    "SAMPLE": (139, 337, 58, 30, "dark", "SAMPLE", "INPUT CONFIG", None),
    "SEQ": (212, 337, 58, 30, "dark", "SEQ", "STEP EDIT", None),
    "PADFX": (139, 385, 58, 30, "orange", "PAD|FX", "FLEX BEAT", None),
    "KNOBFX": (212, 385, 58, 30, "orange", "KNOB|FX", "FX SELECT", None),
    "SHIFT": (139, 447, 54, 30, "dark", "", "", "shift"),
    "PADBANK": (212, 448, 58, 30, "dark", "PAD|BANK", "", None),
    "CHOP": (682, 337, 58, 30, "blue", "CHOP", "NOTE ON", None),
    "MUTE": (756, 337, 58, 30, "blue", "MUTE", "UNMUTE ALL", None),
    "LOOP": (682, 385, 58, 30, "blue", "LOOP", "REVERSE", None),
    "16LEVELS": (756, 385, 58, 30, "blue", "16|LEVELS", "TYPE", None),
    "SAMPLESELECT": (682, 448, 58, 30, "dark", "SAMPLE|SELECT", "SAVE SAMPLE", None),
    "TAPTEMPO": (756, 448, 58, 30, "dark", "TAP|TEMPO", "METRO", None),
    "MINUS": (682, 632, 58, 30, "dark", "−", "UNDO", None),
    "PLUS": (756, 632, 58, 30, "dark", "+", "REDO", None),
    "SAMPLERECORD": (682, 694, 58, 34, "dark", "SAMPLE|RECORD", "RECALL", "redbar"),
    "SEQRECORD": (756, 694, 58, 34, "dark", "SEQ|RECORD", "RECALL", "redbar"),
    "STOP": (682, 752, 58, 34, "dark", "", "", "stop"),
    "PLAY": (756, 752, 58, 34, "dark", "", "CONTINUE", "play"),
    "ERASE": (139, 759, 58, 30, "dark", "ERASE", "COPY", None),
    "NOTEREPEAT": (212, 759, 58, 30, "dark", "NOTE|REPEAT", "TRIPLET", None),
    "B1": (384, 98, 56, 22, "fn", "", "", None),
    "B2": (447, 98, 56, 22, "fn", "", "", None),
    "B3": (511, 98, 56, 22, "fn", "", "", None),
}

# name: (u, v, cap radius in units, height m)
KNOBS = {
    "VOL": (176, 190, 29, 0.0115),
    "K1": (310, 360, 25, 0.0105),
    "K2": (448, 360, 25, 0.0105),
    "K3": (586, 360, 25, 0.0105),
}
ENCODER = (720, 552, 41, 0.0135)

PAD_COLS = [310, 402, 494, 586]
PAD_ROWS = [738, 646, 553, 460]          # pads 1-4, 5-8, 9-12, 13-16
PAD_SIZE = 0.0206                        # square, m
PAD_H = 0.0032                           # pad height above the well
PAD_TRAVEL = 0.0012
BTN_H = 0.0026
BTN_TRAVEL = 0.0010
SHIFT_PADS = ["FULL LEVEL", "HALF SEQ", "DOUBLE SEQ", "COUNT-IN", "COMPRESSOR", "HALF SPEED",
              "DOUBLE SPEED", "MIDI CONFIG", "FADER", "REC QUANTIZE", "RESAMPLE", "SONG",
              "TRIM SAMPLE", "TIME CORRECT", "WARP", "PROJECT"]


def pad_uv(n):  # n = 1..16
    i = n - 1
    return PAD_COLS[i % 4], PAD_ROWS[i // 4]


PAD_WELL = (261, 414, 635, 796, 4)
BLACK_PANEL = (92, 72, 808, 290, 36)   # top corners rounded
PALM = (92, 806, 808, 918, 20)
DISPLAY = (448.5, 202.0, 0.0500, 0.0375)   # centre u, v, width m, height m (4:3)
SPEAKER = (645, 127, 775, 257, 12)
METER_X = [583, 601]
METER_Y0, METER_DY, METER_W, METER_HH = 134, 23, 10, 17
FADER_HOUSING = (152, 506, 200, 702, 9)
FADER_SLOT = (170, 528, 182, 680)
FADER_CAP = (176, 604, 38, 28)        # u, v, w, h units
FADER_LED = (221.5, 604.5, 17, 9)
BANK_LETTERS = "ABCDEFGH"


def bank_uv(i):
    row = 1 if i < 4 else 0
    return 254 + (i % 4) * 15, 183 + row * 20 - 5   # centre of the glyph


BATT = (265, 259.5, 22, 9)
MIC = (782, 502, 14, 20)
