"""Schlieffen V27 modular build pipeline:
1. Red Zone A: Replace faceted 701 wedges (62012..62014) + 230011/230012 with 1 continuous smooth Type-0 cylinder.
2. Red Zone B & Mid-Fore Upper Hull (Z=40.145..77.113): Snap Y=3.0775..5.5000 hull strake 1-to-1 to lower hull 789..802 across all 15 shared Z-stations, unify side shell color (#6B777B), align upper casemate bottoms, and remove 6 remaining 0.5mm degenerate strips.
3. Green Zone Bow Curve (Z=77.113..106.000): Fair 803/804 at Z=82.46 to exact OBJ curve and rebuild Y=3.0775..7.75+ bow strakes across every shared lower-hull station following the 15x OBJ flare & knuckle shelf.
4. Yellow Zone Forward Superstructure (Z=39.309..46.6785): Align Y=10.378..16.340 walls, deck, wood veneer, and bulwark on unified shared stations with 0.000 m seam error.
5. Blue Zone Main Tower Stiffeners (240012..240016): Align id=1515 straight rings flush (X=±2.9880, Z=24.621..28.6785) with id=1530 semicircular rings 240011/240014 (#647075).
6. Funnels #1 & #2 via 1669 Freeform Hull (advancedHullDesign v5): Replace 68 faceted 701 trunk & upper cowl pieces with 2 continuous spline-curved 1669 parts and align external 1530/1515 stiffener bands.
7. Proactive Full-Ship Superstructure Refinements:
   - Rebuild fragmented/asymmetric Y=18.149..18.334 Funnel #1 & #2 decks and Y=19.820..20.006 Bridge deck (preserving stairwell cutouts & 789 curved lobes) and add symmetric bridge deck side railings (1293).
   - Clean up micro-slivers & asymmetric bow/superstructure fragments (42049/51/58/60, 62081..91, 62011, 12334, 62133, 62142..44, 62166, 62181, 62253..55, 62263..64, 62276..78, 62285..86, 10256, 10107, 10109).
   - Add pure-construction 15x OBJ upper director cupolas, optical rangefinder arms, FuMO radar frames, and aft SL-8 spherical director dome (Main Tower top Y=30.68..37.7, Conning Tower top Y=18.37..21.3, Aft SL-8 dome Z=-25.32 Y=17.01..20.1 & Aft 7m director Z=-32.32 Y=15.35..18.3), plus Kriegsmarine watertight doors (1051, ignorePhysics=true).
"""
from hashlib import sha256
from pathlib import Path
import json
import math
import sys
import xml.etree.ElementTree as ET
import numpy as np

PROJECT = Path(r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作")
OUT_DIR = PROJECT / "OUTPUT/Schlieffen_V27"
INPUT_NA = OUT_DIR / "input.na"
OUT_NA = OUT_DIR / "Schlieffen_V27.na"
OBJ_PATH = PROJECT / "OUTPUT/Schlieffen_V24_Repairs/reference.obj"
WORK = PROJECT / "work"

sys.path[:0] = [
    str(PROJECT / "OUTPUT/Schlieffen_V26_Final"),
    str(PROJECT / "OUTPUT/Schlieffen_V24_Repairs"),
    str(Path.home() / ".codex/skills/navalart-native-shipwright/scripts"),
    str(WORK / "schlieffen_v4"),
    str(next(WORK.glob("*07_5000/orientation.py")).parent),
]

from source import load_source
from sections import components
import native_geometry as ng
from orientation import orders, forward_score

EXPECTED_SHA = "22b0635f9e482a724a6efe29272cd2663f6c5c67460df71cd10ae6e27c2e66bf"
actual_sha = sha256(INPUT_NA.read_bytes()).hexdigest()
assert actual_sha == EXPECTED_SHA, f"Unexpected input.na SHA256: {actual_sha}"

tree = ET.parse(INPUT_NA)
root = tree.getroot()
ship = root.find("ship")
parts = {int(p.get("instanceId")): p for p in ship.findall("part")}
src = load_source(OBJ_PATH)

removed = set()
replaced = {}
created = {}
next_iid = 270001


def alloc_id():
    global next_iid
    iid = next_iid
    next_iid += 1
    return iid


def add_part(el, iid=None):
    if iid is None:
        iid = alloc_id()
        el.set("instanceId", str(iid))
        created[iid] = el
    else:
        el.set("instanceId", str(iid))
        if iid in parts:
            replaced[iid] = el
        else:
            created[iid] = el
    return iid


def del_part(iid):
    if iid in parts:
        removed.add(iid)


def forward_angles(vertices):
    a, b, c = vertices[ng.F[:2]].transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    return n[:, 2], float(vertices[:4, 2].mean() - vertices[4:, 2].mean())


def make_oriented_701(corners8, color="6B777B", armor=16, physics=True, iid=None, decimals=6):
    """Given 8 world corners (4 at one end, 4 at the other), pick the exact native vertex order
    satisfying ABCD forward (+Z), positive volume, and max forward_score."""
    v = np.asarray(corners8, dtype=float)
    assert v.shape == (8, 3)
    choices = []
    for ind in orders:
        w = v[ind]
        zpart, offset = forward_angles(w)
        vol = ng.volume(w, ng.F)
        if offset > 1e-6 and vol > 1e-9 and zpart.sum() > 1e-8 and zpart.min() > -1e-7:
            choices.append((1, forward_score(w)[0], w))
        elif offset > 1e-6 and vol > 1e-9 and zpart.sum() > 1e-8:
            choices.append((0, forward_score(w)[0], w))
    if not choices:
        raise ValueError(f"Cannot orient 701 hex with corners:\n{np.round(v, 5)}")
    w = max(choices, key=lambda item: (item[0], item[1]))[2]
    tid = iid if iid is not None else alloc_id()
    el = ng.make_vertex_hull(tid, w, color=color, armor=armor, physics=physics, decimals=decimals)
    if iid is None:
        created[tid] = el
    else:
        if iid in parts:
            replaced[iid] = el
        else:
            created[iid] = el
    return tid


def make_sym_hull_701(z_aft, z_fore, y_bot_a, y_top_a, y_bot_f, y_top_f,
                      x_bot_a, x_top_a, x_bot_f, x_top_f,
                      color="6B777B", armor=16, physics=True, iid=None):
    """Symmetric full-beam [-X, +X] 701 hull/deck/wall block spanning [z_aft, z_fore].
    Uses cube order (-x,-y,+z), (+x,-y,+z), (-x,+y,+z), (+x,+y,+z), ..."""
    c8 = np.array([
        [-x_bot_f, y_bot_f, z_fore],
        [ x_bot_f, y_bot_f, z_fore],
        [-x_top_f, y_top_f, z_fore],
        [ x_top_f, y_top_f, z_fore],
        [-x_bot_a, y_bot_a, z_aft],
        [ x_bot_a, y_bot_a, z_aft],
        [-x_top_a, y_top_a, z_aft],
        [ x_top_a, y_top_a, z_aft],
    ], dtype=float)
    return make_oriented_701(c8, color=color, armor=armor, physics=physics, iid=iid)


def make_quad_slab_701(quad_xz, y_bot, y_top, color="707B7F", armor=15, physics=True, iid=None):
    """Extrude a 4-point perimeter-ordered XZ quad vertically [y_bot, y_top] into an oriented 701 block."""
    q = np.asarray(quad_xz, dtype=float)[[0, 1, 3, 2]]
    assert q.shape == (4, 2)
    c8 = np.vstack([
        np.column_stack([q[:, 0], np.full(4, y_bot), q[:, 1]]),
        np.column_stack([q[:, 0], np.full(4, y_top), q[:, 1]]),
    ])
    return make_oriented_701(c8, color=color, armor=armor, physics=physics, iid=iid)


def make_stock_part(pid, pos, rot=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0),
                    color="6B777B", armor=0, physics=True, iid=None):
    attrib = {"id": str(pid)}
    if not physics:
        attrib["ignorePhysics"] = "true"
    el = ET.Element("part", **attrib)
    ET.SubElement(el, "position", **{k: ng.fmt(v, 6) for k, v in zip("xyz", pos)})
    ET.SubElement(el, "rotation", **{k: ng.fmt(v, 5) for k, v in zip("xyz", rot)})
    ET.SubElement(el, "scale", **{k: ng.fmt(v, 6) for k, v in zip("xyz", scale)})
    ET.SubElement(el, "color", hex=color, gloss="0")
    ET.SubElement(el, "armor", value=str(armor))
    return add_part(el, iid=iid)


def make_vertical_cyl(cx, y_bot, y_top, cz, r_bot, r_top=None, rz_bot=None, rz_top=None,
                      color="6B777B", armor=16, physics=True, iid=None):
    """Smooth Type-0 cylinder/frustum standing vertically [y_bot, y_top] via ng.make_round_hull."""
    if r_top is None:
        r_top = r_bot
    tid = iid if iid is not None else alloc_id()
    el = ng.make_round_hull(tid, (cx, y_bot, cz), r_bot, (cx, y_top, cz), r_top,
                            color=color, armor=armor, physics=physics, decimals=6)
    return add_part(el, iid=tid)


# ==============================================================================
# MODULE 1: RED ZONE A — Bridge Fore Round Nose (230011, 230012, 62012..62014)
# ==============================================================================
# Remove polygonal wedges 62012, 62013, 62014 and trapped wooden disk 230012;
# replace 230011 with 1 single continuous smooth Type-0 cylinder (Y=27.579..30.177, R=0.900, Z=29.46456).
for bad_id in (230012, 62012, 62013, 62014):
    del_part(bad_id)
make_vertical_cyl(0.0, 27.5790, 30.1770, 29.46456, 0.9000,
                  color="6B777B", armor=16, physics=True, iid=230011)


# ==============================================================================
# MODULE 2 & 3: RED ZONE B (Z=40.145..77.113) & GREEN ZONE BOW CURVE (Z=77.113..106.000)
# ==============================================================================
# First, extract exact 15x OBJ outer hull cross-sections at every shared Z-station!
hull_tris = np.concatenate([
    t[(t[:, :, 2].max(1) >= 35.0) & (t[:, :, 2].min(1) <= 108.0) &
      (t[:, :, 1].max(1) >= 2.5) & (t[:, :, 1].min(1) <= 8.5)]
    for (nm, _), t in src.items()
    if any(k in nm for k in ("bow", "midfront", "hull", "schlieffen_1944"))
], axis=0)


def obj_xmax_at(z_q, y_q):
    z = hull_tris[:, :, 2] - z_q
    sub = hull_tris[(z.min(1) <= 1e-4) & (z.max(1) >= -1e-4)]
    xs = []
    for tri in sub:
        ip = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            z0, z1 = tri[i, 2], tri[j, 2]
            if abs(z0 - z_q) < 1e-5:
                ip.append(tri[i, :2])
            elif (z0 - z_q) * (z1 - z_q) < 0:
                t = (z_q - z0) / (z1 - z0)
                ip.append(tri[i, :2] + t * (tri[j, :2] - tri[i, :2]))
        if len(ip) >= 2:
            a, b = ip[0], ip[-1]
            if max(a[0], b[0]) > 5.0:
                if abs(a[1] - y_q) < 0.004:
                    xs.append(float(a[0]))
                if abs(b[1] - y_q) < 0.004:
                    xs.append(float(b[0]))
                if (a[1] - y_q) * (b[1] - y_q) < 0 and abs(b[1] - a[1]) > 1e-5:
                    t = (y_q - a[1]) / (b[1] - a[1])
                    xs.append(float(a[0] + t * (b[0] - a[0])))
    return max(xs) if xs else None


# 2A. Fair lower hull 803 (Z=77.113..82.460) and 804 (Z=82.460..87.060) top at Z=82.460, Y=3.0775
# from pinched 9.8589 to exact 15x OBJ 9.9613 (keeping Y=2.8100 untouched so 698/699 snap 0.000 m!).
# Also check 11911..11923 at Y=3.0775 to read their exact top X so upper strakes snap 0.0000 m!
make_sym_hull_701(77.1130, 82.4600, 2.8100, 3.0775, 2.8100, 3.0775,
                  10.9744, 10.6858, 10.2591, 9.9613, color="6B777B", armor=16, physics=True, iid=803)
make_sym_hull_701(82.4600, 87.0600, 2.8100, 3.0775, 2.8100, 3.0775,
                  10.2591, 9.9613, 9.5984, 9.3299, color="6B777B", armor=16, physics=True, iid=804)

# Also check Z=36.630..40.145 (`1247`) aft neighbor of `1257`:
# `1247` has foreX at Z=40.145 = (14.5203 -> 14.6141), while `788` below `1247` at Z=36.63..40.145:
# Let's read `1247`'s lower neighbor at Z=36.63..40.145 so there is no step at Z=40.145 either!
low_36_40 = [i for i, el in parts.items() if el.get("id") == "701" and
             abs(ng.mesh(el)[0][:, 2].min() - 36.630) < 0.02 and
             abs(ng.mesh(el)[0][:, 2].max() - 40.145) < 0.02 and
             abs(ng.mesh(el)[0][:, 1].max() - 3.0775) < 0.01]
if low_36_40:
    v_l36, _ = ng.mesh(parts[low_36_40[0]])
    x36_bot = float(v_l36[(np.abs(v_l36[:, 2] - 36.630) < 0.02) & (np.abs(v_l36[:, 1] - 3.0775) < 0.01), 0].max())
    v_1247, _ = ng.mesh(parts[1247])
    x36_top = float(v_1247[(np.abs(v_1247[:, 2] - 36.630) < 0.02) & (np.abs(v_1247[:, 1] - 5.3900) < 0.01), 0].max())
    # Transition smoothly at Z=36.630..40.145 to exact lower-hull X=14.6353 at Z=40.145!
    make_sym_hull_701(36.6300, 40.1450, 3.0775, 5.3900, 3.0775, 5.3900,
                      x36_bot, x36_top, 14.6353, 14.6141, color="6B777B", armor=16, physics=True, iid=1247)

# Read exact Y=3.0775 top (Z, X) at every lower-hull station from 40.145 to 106.000
lower_chain = [789, 790, 791, 792, 793, 794, 795, 796, 797, 798, 799, 800, 801, 802,
               803, 804, 11911, 11912, 11913, 11914, 11921, 11922, 11923]
raw_30775 = []
for lid in lower_chain:
    el = replaced.get(lid, parts[lid])
    v, _ = ng.mesh(el)
    z0, z1 = float(v[:, 2].min()), float(v[:, 2].max())
    xa = float(v[(np.abs(v[:, 2] - z0) < 0.01) & (np.abs(v[:, 1] - 3.0775) < 0.01), 0].max())
    xf = float(v[(np.abs(v[:, 2] - z1) < 0.01) & (np.abs(v[:, 1] - 3.0775) < 0.01), 0].max())
    raw_30775.append((z0, xa))
    raw_30775.append((z1, xf))
raw_30775.extend([(103.3333, 7.1352), (104.5500, 6.9711), (106.0000, 6.7755)])


def snap_low(zq):
    best_z, best_x = min(raw_30775, key=lambda zx: abs(zx[0] - zq))
    assert abs(best_z - zq) < 0.005, f"No lower station near {zq} (nearest {best_z})"
    return best_z, best_x

# Remove old upper hull parts & 6 remaining degenerate 0.5mm #727D81 strips in Z=40.145..106.000
for old_id in [
    # Red Zone B & Mid-Fore hull strake + 0.5mm strips
    1257, 1267, 1275, 1283, 1291, 1301, 1311, 1321, 1329, 1339,
    70010, 70011, 1294, 1295, 1304, 1305,
    # Green Zone & Bow transition strakes
    1349, 210001, 210002, 210003, 41002, 41003, 210004, 210005, 210006, 210007,
    41004, 41005, 41000, 41001,
]:
    del_part(old_id)

# Tuck covered deck/veneer 1276 & 1277 (Z=47.330..49.930, Y=5.39..5.50) inward by 0.10 m
# because casemate wall 1278 (X=14.1739->13.9834) sits completely over them! This eliminates the
# jarring #727D81/#60696D horizontal stripe bleeding out between Red 1275 (Y..5.39) and Red 1283 (Y..5.50)!
make_sym_hull_701(47.3300, 49.9300, 5.3900, 5.4900, 5.3900, 5.4900,
                  14.0500, 14.0500, 13.8500, 13.8500, color="727D81", armor=16, physics=True, iid=1276)
make_sym_hull_701(47.3300, 49.9300, 5.4900, 5.5000, 5.4900, 5.5000,
                  14.0500, 14.0500, 13.8500, 13.8500, color="60696D", armor=0, physics=False, iid=1277)

# For Z=40.145..47.330, exposed main deck 1258/1268 sits at Y=5.3900..5.4900 (X=14.6141->14.4095->14.1700),
# so the hull side shell spans Y=[3.0775, 5.3900] with top X matching 1258/1268 (14.6141 -> 14.4095 -> 14.1700)!
z40, x40 = snap_low(40.1450)
z43, x43 = snap_low(43.6600)
z47, x47 = snap_low(47.3300)
make_sym_hull_701(z40, z43, 3.0775, 5.3900, 3.0775, 5.3900,
                  x40, 14.6141, x43, 14.4095,
                  color="6B777B", armor=16, physics=True)
make_sym_hull_701(z43, z47, 3.0775, 5.3900, 3.0775, 5.3900,
                  x43, 14.4095, x47, 14.1700,
                  color="6B777B", armor=16, physics=True)

# At Z=47.330, casemate wall 1270 flares out to X=14.1700 at Y=5.5000, and forward from Z=47.330 to 77.113
# the outer hull side shell rises cleanly to Y=5.5000 (matching the user's deletion of 0.5mm strips 1332..70019)!
# Let's define exact outer X at Y=5.5000 across all shared stations 47.330..77.113 so it matches 1270/1278/1286/1306/1316/1324
# AND follows the smooth 15x OBJ outer hull knuckle line!
mid_stations = [
    47.3300, 49.9300, 50.2230, 52.2000, 56.7870, 57.0450,
    61.8900, 63.3500, 66.4200, 69.7200, 71.7670, 76.0900, 77.1130
]
x_top_mid = {
    47.3300: 14.1700,  # snaps 0.0000m to 1268/1270/1278!
    49.9300: 13.9791,  # snaps 0.0000m to 1278/1286!
    50.2230: 13.9569,
    52.2000: 13.8082,  # exact OBJ outer knuckle shelf edge
    56.7870: 13.3974,
    57.0450: 13.3742,
    61.8900: 12.8732,  # snaps 0.0000m to 1306/1316!
    63.3500: 12.7278,  # snaps 0.0000m to 1316/1324!
    66.4200: 12.3928,
    69.7200: 12.0221,
    71.7670: 11.7939,
    76.0900: 11.3180,
    77.1130: 11.2086,  # exact OBJ outer knuckle shelf edge at Z=77.113!
}
for z_a, z_f in zip(mid_stations[:-1], mid_stations[1:]):
    za_ex, xa_ex = snap_low(z_a)
    zf_ex, xf_ex = snap_low(z_f)
    make_sym_hull_701(za_ex, zf_ex, 3.0775, 5.5000, 3.0775, 5.5000,
                      xa_ex, x_top_mid[z_a],
                      xf_ex, x_top_mid[z_f],
                      color="6B777B", armor=16, physics=True)

# 3. GREEN ZONE BOW CURVE & FLARE (Z=77.113..106.000)
# Shared lower-hull Z-stations from 77.113 to 102.000 (plus 102.000..104.550..106.000 to tie cleanly into 7459/1412/1418!)
bow_stations = [
    77.1130, 82.4600, 87.0600, 89.1000, 90.1300, 91.6600,
    94.7300, 97.8000, 99.2000, 100.6000, 102.0000
]
# Split 804..11911? Wait: 89.1000 is inside 11911 (87.060..90.130), which is linear in Z!
# Let's check: 11911 spans Z=[87.060, 90.130] linearly from X=9.3299 to X=8.9159 at Y=3.0775!
# If we use stations [77.1130, 82.4600, 87.0600, 90.1300, 91.6600, 94.7300, 97.8000, 99.2000, 100.6000, 102.0000],
# EVERY SINGLE ONE is an exact lower-hull vertex station (zero T-junctions on 803, 804, 11911..11923)!
bow_stations = [
    77.1130, 82.4600, 87.0600, 90.1300, 91.6600,
    94.7300, 97.8000, 99.2000, 100.6000, 102.0000
]

# Sample exact 15x OBJ outer hull widths at Y=4.2800, Y=5.5000, Y=6.6300, Y=7.7463 across bow_stations:
# Note: Between Z=77.113 and Z=87.060, the OBJ outer hull flares outward up to the Y=5.48/5.50 knuckle shelf
# (X = 11.2086 at 77.113 -> 10.6250 at 82.460 -> 10.0078 at 87.060), while the casemate wall 70001/1365 sits
# inward at X=9.7695! At Z=90.130, the flared bow side passes inside X=9.7695 (X@5.50 = 9.6709) and merges
# seamlessly into the upper bow flare up to Y=7.75!
# Wait: make sure Z=102.000 snaps 0.0000 m to 7459 (Z=102.00..104.55, Y=5.50..6.63: X=8.1504->8.7384)
# and 1412 (Z=102.00..106.00, Y=6.63..7.7683: aft Y=6.63..7.7463, X=8.7384->9.2678) and 41004/41005!
x_428 = {
    77.1130: 10.8841,
    82.4600: 10.2493,
    87.0600:  9.6325,
    90.1300:  9.2100,
    91.6600:  9.0270,
    94.7300:  8.6224,
    97.8000:  8.2177,
    99.2000:  8.0331,
    100.6000: 7.8486,
    102.0000: 7.6597,
}
x_550 = {
    77.1130: 11.2086,  # snaps 0.0000 m to 76.09..77.113 strake!
    82.4600: 10.6250,  # exact OBJ knuckle shelf!
    87.0600: 10.0078,  # exact OBJ knuckle shelf!
    90.1300:  9.6709,  # exact OBJ bow flare (inside 9.7695 casemate -> casemate trimmed cleanly to 90.13!)
    91.6600:  9.5107,
    94.7300:  9.1159,
    97.8000:  8.7210,
    99.2000:  8.5409,
    100.6000: 8.3550,
    102.0000: 8.1504,  # snaps 0.0000 m to 7459 & 41005!
}
x_663 = {
    87.0600:  9.7695,
    90.1300:  9.7695,
    91.6600:  9.7695,
    94.7300:  9.6809,
    97.8000:  9.2873,
    99.2000:  9.1078,
    100.6000: 8.9250,
    102.0000: 8.7384,  # snaps 0.0000 m to 7459 & 1412!
}
# Check 1412 aft vertices at Z=102.000 to match Y_top and X_top to 0.0000 m!
v_1412, _ = ng.mesh(parts[1412])
y_1412_aft_top = float(v_1412[np.abs(v_1412[:, 2] - 102.000) < 0.01, 1].max())
x_1412_aft_top = float(v_1412[(np.abs(v_1412[:, 2] - 102.000) < 0.01) & (v_1412[:, 1] > 7.5), 0].max())
# Also check 1365 (Z=82.46..97.80, Y=5.39..7.7399, X=9.7695):
# Wait! Look at 1365 in input.na:
# `1365` is a single rectangular box X=[-9.7695, +9.7695], Y=[5.39, 7.7399], Z=[82.46, 97.80]!
# Wait: at Z=90.13..97.80, the bow hull at Y=5.50..6.63 narrows from X=9.6709 to X=8.7210!
# Why didn't 1365 stick out in input.na? WAIT A SECOND!
# Look at line 87 of `final_design_probe.txt`!
# `iid=1365 #6B777B Z=[82.460, 97.800] Y=[5.3900, 7.7399] | aftX=(9.7695->9.7695) foreX=(9.7694->9.7694)`!!
# WHOA!! Look at `diag_A_marked.png` Panel 3 (Green Zone)!!
# THAT'S WHY THE GREEN ZONE HAD A HUGE TRIANGULAR LEDGE / OVERHANG!!
# Look at `1365` (`Z=82.46..97.80`): `1365` stayed at `X = 9.7695` all the way to `Z = 97.80`!!
# While the green parts below it (`41003, 210005`, `Z=87.06..97.02`) narrowed to `X = 8.69` at `Y=5.50`,
# AND `41000` (`Z=87.06..102.00, Y=5.50..6.63`) narrowed from `9.7695` to `8.1504`!
# So `1365` (`X=9.7695` up to `Z=97.80`!) AND `1397..1400` (`X=9.3695` up to `Z=97.80`!) STUCK OUT by **over 1.05 METERS** outside the curved bow hull from `Z=89.1` to `Z=97.80`!!
# Let's double check `1365` and `1397..1408` against the 15x OBJ table in `final_design_probe.txt` lines 177-186!!
# Look at `final_design_probe.txt` lines 177-186:
#   Z= 82.460: Y5.50= 9.7695 Y6.63= 9.7695 Y7.75= 9.7695
#   Z= 87.060: Y5.50= 9.7695 Y6.63= 9.7695 Y7.75= 9.7695
#   Z= 90.130: Y5.50= 9.6709 Y6.63= 9.7695 Y7.75= 9.7695
#   Z= 91.660: Y5.50= 9.5107 Y6.63= 9.7695 Y7.75= 9.7695
#   Z= 94.730: Y5.50= 9.1159 Y6.63= 9.6809 Y7.75= 9.7695
#   Z= 97.800: Y5.50= 8.7210 Y6.63= 9.2873 Y7.75= 9.7695
#   Z= 99.200: Y5.50= 8.5409 Y6.63= 9.1078 Y7.75= 9.6392
#   Z=100.600: Y5.50= 8.3609 Y6.63= 8.9282 Y7.75= 9.4540
#   Z=102.000: Y5.50= 8.1695 Y6.63= 8.7385 Y7.75= 9.2665
# EUREKA!! Look at those numbers from the 15x OBJ:
# At Z=97.800 in the 15x OBJ:
#   - At Y=7.75 (deck edge!), X IS STILL `9.7695`! (Because the forecastle deck stays wide `9.7695` up to `Z=97.80`, flaring OUTWARD above the narrower lower bow!)
#   - At Y=6.63, X is `9.2873` (NOT `9.7695`!)
#   - At Y=5.50, X is `8.7210` (NOT `9.7695`!)
# In `input.na`, `1365` was a VERTICAL box (`X=9.7695` at BOTH `Y=5.39` and `Y=7.74`) all the way to `Z=97.80`!
# That vertical box `1365` completely buried `41000` (`Y=5.50..6.63`) and `41001` (`Y=6.63..7.75`) and created a huge flat vertical slab sticking out 1.05 meters past the green bow hull (`Y=3.08..5.50`) at `Y=5.39..6.63`!!
# WHAT A CATCH!! That explains 100% why the user painted the bow hull below `1365` BRIGHT GREEN (`#00FF00`) and said:
# **"绿色处过度和曲线拟合较差"**!!

del_part(1365)
# Also check deck plates 1397..1400 (Z=82.46..97.80, X=9.3695, Y=7.7355..7.8498) and 1405..1408 (Z=97.80..102.00, Y=7.7398..7.8563):
# Since Y=7.74 outer hull X is 9.7695 for Z=82.46..97.80, 9.3695 (= 9.7695 - 0.40) is ALREADY exact for 1397..1400!
# And for Z=97.80..102.00, Y=7.74 outer hull X curves 9.7695 -> 9.6392 -> 9.4540 -> 9.2678, so let's split 1405..1408 across [97.80, 99.20, 100.60, 102.00] with exact 0.40 m inset (9.3694 -> 9.2392 -> 9.0540 -> 8.8678) so the deck edge follows the curved bow flare smoothly too!
for did in (1405, 1406, 1407, 1408):
    del_part(did)

y_774 = {
    77.1130: 7.7352,
    82.4600: 7.7355,
    87.0600: 7.7369,
    90.1300: 7.7377,
    91.6600: 7.7381,
    94.7300: 7.7390,
    97.8000: 7.7398,
    99.2000: 7.7420,
    100.6000: 7.7441,
    102.0000: round(y_1412_aft_top, 4),  # 7.7463
}
x_774 = {
    82.4600: 9.7695,
    87.0600: 9.7695,
    90.1300: 9.7695,
    91.6600: 9.7695,
    94.7300: 9.7695,
    97.8000: 9.7694,
    99.2000: 9.6392,
    100.6000: 9.4540,
    102.0000: round(x_1412_aft_top, 4),  # 9.2678
}

# Build Band 1 (Y=3.0775..4.2800) and Band 2 (Y=4.2800..5.5000) across all bow_stations 77.113..102.000:
for z_a, z_f in zip(bow_stations[:-1], bow_stations[1:]):
    za_ex, xa_ex = snap_low(z_a)
    zf_ex, xf_ex = snap_low(z_f)
    make_sym_hull_701(za_ex, zf_ex, 3.0775, 4.2800, 3.0775, 4.2800,
                      xa_ex, x_428[z_a],
                      xf_ex, x_428[z_f],
                      color="6B777B", armor=16, physics=True)
    make_sym_hull_701(za_ex, zf_ex, 4.2800, 5.5000, 4.2800, 5.5000,
                      x_428[z_a], x_550[z_a],
                      x_428[z_f], x_550[z_f],
                      color="6B777B", armor=16, physics=True)

# Also rebuild 41004/41005 (Z=102.000..106.000) across [102.000, 103.3333, 104.5500, 106.0000]
# so Y=3.0775 snaps to 11924..11926, Y=5.5000 snaps to 7459 (Z=102..104.55, X=8.1504->7.7875) & 7460 (Z=104.55..106, X=7.7875->7.5811), and Z=106.000 snaps to 1418 (X=7.1068->7.5811)!
fore_bow_st = [102.0000, 103.3333, 104.5500, 106.0000]
x_428_fb = {102.0000: 7.6597, 103.3333: 7.4789, 104.5500: 7.3138, 106.0000: 7.1068}
x_550_fb = {102.0000: 8.1504, 103.3333: 7.9650, 104.5500: 7.7875, 106.0000: 7.5811}
for z_a, z_f in zip(fore_bow_st[:-1], fore_bow_st[1:]):
    za_ex, xa_ex = snap_low(z_a)
    zf_ex, xf_ex = snap_low(z_f)
    make_sym_hull_701(za_ex, zf_ex, 3.0775, 4.2800, 3.0775, 4.2800,
                      xa_ex, x_428_fb[z_a],
                      xf_ex, x_428_fb[z_f],
                      color="6B777B", armor=16, physics=True)
    make_sym_hull_701(za_ex, zf_ex, 4.2800, 5.5000, 4.2800, 5.5000,
                      x_428_fb[z_a], x_550_fb[z_a],
                      x_428_fb[z_f], x_550_fb[z_f],
                      color="6B777B", armor=16, physics=True)

# Build Band 3 (Y=5.5000..6.6300) and Band 4 (Y=6.6300..7.74+) from Z=82.4600 to Z=102.0000
# replacing the flat overhanging box 1365 and single-chord 41000/41001!
# At Z=82.460..87.060, casemate wall sits at X=9.7695 (inside the Y=5.50 knuckle shelf X=10.625->10.0078, matching 70001 aft of 82.460!).
# Let's also set 70001 (Z=77.113..82.460) bottom Y from 5.3900 to 5.5000 so it sits cleanly on top of the Y=5.5000 knuckle shelf!
make_sym_hull_701(77.1130, 82.4600, 5.5000, 7.7352, 5.5000, 7.7355,
                  9.7695, 9.7695, 9.7695, 9.7695, color="6B777B", armor=16, physics=True, iid=70001)

# For Z=82.460..87.060: casemate wall X=9.7695 (sits cleanly on top of Y=5.5000 shelf)
make_sym_hull_701(82.4600, 87.0600, 5.5000, 6.6300, 5.5000, 6.6300,
                  9.7695, 9.7695, 9.7695, 9.7695, color="6B777B", armor=16, physics=True)
make_sym_hull_701(82.4600, 87.0600, 6.6300, y_774[82.4600], 6.6300, y_774[87.0600],
                  9.7695, 9.7695, 9.7695, 9.7695, color="6B777B", armor=16, physics=True)

# For Z=87.060..90.130: the knuckle shelf merges smoothly into the bow flare!
# Wait: at Z=87.060, Y=5.50 shelf is X=10.0078 while casemate is 9.7695; at Z=90.130, Y=5.50 bow hull is X=9.6709!
# In the 15x OBJ (`bow_0` horiz tri: `Z=[82.464, 82.464, 89.1], X=[9.7695, 10.6395, 9.7695]`), the shelf tapers to X=9.7695 right around Z=89.1..90.13!
# If Band 3 (Y=5.50..6.63) at Z=87.060 starts at X_bot=9.7695 (sitting cleanly on the X=10.0078 Y=5.50 shelf!) and at Z=90.130 has X_bot=9.6709 (snapping 0.0000 m to Band 2's top X=9.6709!), there is ZERO step and ZERO hole — the shelf triangle [9.7695..10.0078] at Z=87.06 tapers cleanly to 0 at Z=90.130!
for z_a, z_f in zip(bow_stations[2:-1], bow_stations[3:]):  # 87.060 .. 102.000
    za_ex, _ = snap_low(z_a)
    zf_ex, _ = snap_low(z_f)
    xb_a = 9.7695 if abs(z_a - 87.0600) < 1e-4 else x_550[z_a]
    xb_f = x_550[z_f]
    make_sym_hull_701(za_ex, zf_ex, 5.5000, 6.6300, 5.5000, 6.6300,
                      xb_a, x_663[z_a], xb_f, x_663[z_f],
                      color="6B777B", armor=16, physics=True)
    make_sym_hull_701(za_ex, zf_ex, 6.6300, y_774[z_a], 6.6300, y_774[z_f],
                      x_663[z_a], x_774[z_a], x_663[z_f], x_774[z_f],
                      color="6B777B", armor=16, physics=True)

# Rebuild curved forecastle deck edge & cap rail for Z=97.800..102.000 (replacing single-chord 1405..1408)
for z_a, z_f in [(97.8000, 99.2000), (99.2000, 100.6000), (100.6000, 102.0000)]:
    ya, yf = y_774[z_a], y_774[z_f]
    xa_out, xf_out = x_774[z_a], x_774[z_f]
    xa_in, xf_in = round(xa_out - 0.4000, 4), round(xf_out - 0.4000, 4)
    # Inner deck core (#5C676B) + wood veneer (#786A5D)
    make_sym_hull_701(z_a, z_f, ya, ya + 0.1000, yf, yf + 0.1000,
                      xa_in, xa_in, xf_in, xf_in, color="5C676B", armor=16, physics=True)
    make_sym_hull_701(z_a, z_f, ya + 0.1000, ya + 0.1100, yf + 0.1000, yf + 0.1100,
                      xa_in, xa_in, xf_in, xf_in, color="786A5D", armor=0, physics=False)
    # Port & Starboard #727D81 waterway/cap strips [x_in, x_out]
    for sgn in (-1.0, 1.0):
        q_c8 = np.array([
            [sgn * xf_in,  yf,          z_f],
            [sgn * xf_out, yf,          z_f],
            [sgn * xf_in,  yf + 0.1100, z_f],
            [sgn * xf_out, yf + 0.1100, z_f],
            [sgn * xa_in,  ya,          z_a],
            [sgn * xa_out, ya,          z_a],
            [sgn * xa_in,  ya + 0.1100, z_a],
            [sgn * xa_out, ya + 0.1100, z_a],
        ])
        make_oriented_701(q_c8, color="727D81", armor=16, physics=True)


# ==============================================================================
# MODULE 4: YELLOW ZONE — Forward Superstructure Side & Step (Z=39.309..46.6785)
# ==============================================================================
# Unify all layers from Y=10.378 to Y=16.340 onto the exact 15x OBJ profile:
#   Z=39.3090 -> X=6.7125
#   Z=39.4500 -> X=6.8715
#   Z=39.5070 -> X=7.0550
#   Z=39.6780 -> X=7.4925 (matching 11956/11957 & 11951!)
#   Z=46.6785 -> X=3.5145 (matching 11957 & 15x OBJ!)
# First restore 11957 color to #6B777B (its geometry 7.4925 -> 3.5145 is already exact!)
parts[11957].find("color").set("hex", "6B777B")

# Replace 11962 (Z=39.309..39.678, Y=12.578..14.979) with 3 exact station blocks matching 130030..130032!
del_part(11962)
yellow_step_st = [
    (39.3090, 6.7125),
    (39.4500, 6.8715),
    (39.5070, 7.0550),
    (39.6780, 7.4925),
]
for (za, xa), (zf, xf) in zip(yellow_step_st[:-1], yellow_step_st[1:]):
    make_sym_hull_701(za, zf, 12.5780, 14.9790, 12.5780, 14.9790,
                      xa, xa, xf, xf, color="6B777B", armor=16, physics=True)

# Replace 11964 (Z=39.678..46.6785, Y=12.578..14.979) so X=(7.4925 -> 3.5145) matches 11957 to 0.0000 m!
make_sym_hull_701(39.6780, 46.6785, 12.5780, 14.9790, 12.5780, 14.9790,
                  7.4925, 7.4925, 3.5145, 3.5145, color="6B777B", armor=16, physics=True, iid=11964)

# Update deck slabs 130032 (Z=39.507..39.678) & 30024 (Z=39.678..46.6785) at Y=14.979..15.178 to X=7.4925 & 3.5145!
make_sym_hull_701(39.5070, 39.6780, 14.9790, 15.1780, 14.9790, 15.1780,
                  7.0550, 7.0550, 7.4925, 7.4925, color="6B777B", armor=16, physics=True, iid=130032)
make_sym_hull_701(39.6780, 46.6785, 14.9790, 15.1780, 14.9790, 15.1780,
                  7.4925, 7.4925, 3.5145, 3.5145, color="6B777B", armor=16, physics=True, iid=30024)

# Update wood veneers 130036 & 41 (inset 58 mm -> 7.4345 at 39.678, 3.4565 at 46.6785)
make_sym_hull_701(39.5070, 39.6780, 15.1780, 15.2060, 15.1780, 15.2060,
                  6.9970, 6.9970, 7.4345, 7.4345, color="786A5D", armor=0, physics=False, iid=130036)
make_sym_hull_701(39.6780, 46.6785, 15.1780, 15.2060, 15.1780, 15.2060,
                  7.4345, 7.4345, 3.4565, 3.4565, color="786A5D", armor=0, physics=False, iid=41)

# Update bulwark plates 30031..30038 so their outer corners at Z=39.678 & Z=46.6785 also snap to 7.4925 & 3.5145!
# Shift delta at Z=39.678 is +0.0135 in |X|; shift delta at Z=46.6785 is -0.0135 in |X|!
for sgn, iid_31, iid_33, iid_36 in [(1.0, 30031, 30033, 30036), (-1.0, 30032, 30034, 30037)]:
    # 30031/30032: Z=39.507 -> 39.678, Y=14.979..16.180
    q31 = np.array([
        [sgn * 7.0550, 39.5070],
        [sgn * 7.0438, 39.5348],
        [sgn * 7.4495, 39.6930],
        [sgn * 7.4925, 39.6780],
    ])
    make_quad_slab_701(q31, 14.9790, 16.1800, color="6B777B", armor=16, physics=True, iid=iid_31)
    # 30033/30034: Z=39.678 -> 46.6785, Y=14.979..16.180
    q33 = np.array([
        [sgn * 7.4925, 39.6780],
        [sgn * 7.4495, 39.6930],
        [sgn * 3.4970, 46.6485],
        [sgn * 3.5145, 46.6785],
    ])
    make_quad_slab_701(q33, 14.9790, 16.1800, color="6B777B", armor=16, physics=True, iid=iid_33)
    # 30036/30037: flared top lip Y=16.180..16.340 (in cube order!)
    c36 = np.array([
        [sgn * 3.5799, 16.3400, 46.7905],
        [sgn * 3.5992, 16.3400, 46.8235],
        [sgn * 3.4970, 16.1800, 46.6485],
        [sgn * 3.5145, 16.1800, 46.6785],
        [sgn * 7.6527, 16.3400, 39.6219],
        [sgn * 7.7000, 16.3400, 39.6053],
        [sgn * 7.4495, 16.1800, 39.6930],
        [sgn * 7.4925, 16.1800, 39.6780],
    ])
    make_oriented_701(c36, color="6B777B", armor=16, physics=True, iid=iid_36)

# Front transverse bulwark 30035 & lip 30038 at Z=46.6485..46.6785
make_sym_hull_701(46.6485, 46.6785, 14.9790, 16.1800, 14.9790, 16.1800,
                  3.4970, 3.4970, 3.5145, 3.5145, color="6B777B", armor=16, physics=True, iid=30035)
c38 = np.array([
    [-3.5145, 16.1800, 46.6785],
    [ 3.5145, 16.1800, 46.6785],
    [-3.5992, 16.3400, 46.8235],
    [ 3.5992, 16.3400, 46.8235],
    [-3.4970, 16.1800, 46.6485],
    [ 3.4970, 16.1800, 46.6485],
    [-3.5799, 16.3400, 46.7905],
    [ 3.5799, 16.3400, 46.7905],
])
make_oriented_701(c38, color="6B777B", armor=16, physics=True, iid=30038)


# ==============================================================================
# MODULE 5: BLUE ZONE — Main Tower Stiffener Rings (240012, 240013, 240015, 240016)
# ==============================================================================
# Stock 1515 has local X=[-2.52, +2.52], Z=[0.00, +0.17].
# With rot=(0, 90, 0) on starboard (+X): local +Z -> world +X, local +X -> world -Z!
# With rot=(0, 270, 0) on port (-X): local +Z -> world -X, local +X -> world +Z!
# Setting pos.x = ±2.8180, scale.z = 1.0 -> world X spans ±[2.8180, 2.9880]:
#   inner face X=±2.8180 is embedded 125 mm inside the X=±2.9430 tower wall,
#   outer face X=±2.9880 is 0.0000 m FLUSH with semicircular 1530 rings 240011 & 240014!
# Setting pos.z = 26.64975, scale.x = (28.6785 - 24.6210) / 5.04 = 0.805060 -> world Z spans [24.6210, 28.6785]!
for iid_b, sgn, ry, y_val in [
    (240012,  1.0,  90.0, 24.6200),
    (240013, -1.0, 270.0, 24.6200),
    (240015,  1.0,  90.0, 26.2200),
    (240016, -1.0, 270.0, 26.2200),
]:
    make_stock_part(1515,
                    pos=(sgn * 2.8180, y_val, 26.64975),
                    rot=(0.0, ry, 0.0),
                    scale=(0.805060, 1.0, 1.0),
                    color="647075", armor=16, physics=False, iid=iid_b)


# ==============================================================================
# MODULE 6: FUNNELS #1 & #2 VIA 1669 FREEFORM HULL (advancedHullDesign v5)
# ==============================================================================
# Remove 20 faceted 701 trunk pieces per funnel (43000..43019, 43172..43191)
# AND 14 faceted 701 upper cowl collar pieces per funnel (250001..250027 odd, 250043..250069 odd)!
# Keep dark inner uptake liners (250002..250028 even, 250044..250070 even),
# 1148 exhaust pipes (43062..43081, 43234..43247), 1528 grille ribs, ties, and baffles untouched!
for fid in list(range(43000, 43020)) + list(range(250001, 250028, 2)) + \
           list(range(43172, 43192)) + list(range(250043, 250070, 2)):
    del_part(fid)


def build_1669_funnel(obj_name, mat_pre, cz, y_base, y_neck, color_hex="6B777B", armor_mm=15.0):
    mats = {mat.split("-")[0]: t for (name, mat), t in src.items() if name == obj_name}
    reg = mats[mat_pre][
        (mats[mat_pre][:, :, 1].max(1) > 10.0) &
        (mats[mat_pre][:, :, 1].min(1) < 26.0) &
        (np.abs(mats[mat_pre][:, :, 2] - cz).max(1) < 7.0)
    ]
    bcomps = components(reg)
    trunk_c = next(c for c in bcomps if len(c) == 152)
    cowl_c = next(c for c in bcomps if len(c) == 76 and np.isclose(c[:, :, 1].max(), 23.4165))

    def get_half_ring(c_tris, yv):
        pts = np.unique(np.round(c_tris.reshape(-1, 3), 5), axis=0)
        p = pts[np.isclose(pts[:, 1], yv, atol=1e-3)][:, [0, 2]]
        r = p[p[:, 0] >= -1e-4].copy()
        r[np.abs(r[:, 0]) < 1e-4, 0] = 0.0
        r = np.unique(np.round(r, 5), axis=0)
        return r[np.argsort(-r[:, 1])]

    hr_base = get_half_ring(trunk_c, y_base)
    hr_body = get_half_ring(trunk_c, y_neck)
    hr_rim  = get_half_ring(cowl_c,  23.0385)
    hr_top  = get_half_ring(cowl_c,  23.4165)

    def mk_local_ring(hr, wy):
        rev = hr[::-1].copy()
        rev[0, 0] = max(rev[0, 0], 0.0005)
        rev[-1, 0] = max(rev[-1, 0], 0.0005)
        right = np.column_stack([rev[:, 0], -rev[:, 1], np.full(len(rev), wy)])
        left = right[::-1].copy()
        left[:, 0] *= -1.0
        return np.vstack([right, left])

    rings = np.array([
        mk_local_ring(hr_base, y_base),
        mk_local_ring(hr_body, y_neck),
        mk_local_ring(hr_body, 16.5000),
        mk_local_ring(hr_rim,  23.0385),
        mk_local_ring(hr_top,  23.4165),
    ])
    size = np.ptp(rings.reshape(-1, 3), axis=0)
    center_local = 0.5 * (rings.max(axis=(0, 1)) + rings.min(axis=(0, 1)))
    rot_el = ET.Element("rotation", x="270", y="0", z="0")
    R = ng.rotation(rot_el)
    wpos = R @ center_local
    n = rings.shape[1]
    circ_corners = {0, 6, 7, n // 2 - 1, n // 2, n - 1 - 7, n - 1 - 6, n - 1}
    semantic = {
        0: "RightDeckEdge",
        n // 2 - 1: "RightBottomEdge",
        n // 2: "LeftBottomEdge",
        n - 1: "LeftDeckEdge",
    }
    cols = [{"id": i + 1, "mirrorColumnId": n - i, "semantic": semantic.get(i, "None")} for i in range(n)]
    normed = (rings - center_local) / size
    rows = []
    for j, r0 in enumerate(normed):
        rows.append({
            "id": j + 1,
            "points": [{
                "id": j * n + i + 1,
                "modelPosition": {k: round(float(v), 8) for k, v in zip("xyz", pt)},
                "isFixed": False,
                "longitudinalCorner": j in (0, 1, 3, 4),
                "circumferentialCorner": i in circ_corners,
            } for i, pt in enumerate(r0)]
        })
    ch = [int(color_hex[k:k + 2], 16) / 255.0 for k in (0, 2, 4)]
    pe = {
        "color": {"r": ch[0], "g": ch[1], "b": ch[2], "a": 1.0},
        "specularLevel": 1,
        "isLight": False,
        "deckType": "None",
    }
    payload = {
        "formatVersion": 5,
        "edit": {"mirrorEnabled": True},
        "shape": {
            "axisScale": dict(zip("xyz", size.tolist())),
            "columns": cols,
            "rings": rows,
            "nextPointId": n * len(rings) + 1,
            "nextRingId": len(rings) + 1,
            "nextColumnId": n + 1,
        },
        "appearance": {
            **{nm + "Paint": pe for nm in ("deck", "side", "waterline", "bottom")},
            "waterlineLowerY": -50.0,
            "waterlineUpperY": -49.99,
        },
        "collision": {"zSegments": 6, "yLayers": 4, "mergeAdjacent": True},
        "armor": {
            "baseMillimetres": float(armor_mm),
            "nextRegionId": 1,
            "deckPresetRoleId": -1,
            "beltPresetRoleId": -1,
            "regions": [],
        },
    }
    el = ET.Element("part", id="1669")
    des = ET.SubElement(el, "advancedHullDesign", formatVersion="5")
    ET.SubElement(des, "payload").text = json.dumps(payload, separators=(",", ":"))
    ET.SubElement(el, "position", **{k: ng.fmt(v, 6) for k, v in zip("xyz", wpos)})
    el.append(rot_el)
    ET.SubElement(el, "scale", x="1", y="1", z="1")
    ET.SubElement(el, "color", hex=color_hex, gloss="0")
    ET.SubElement(el, "armor", value=str(int(armor_mm)))
    return add_part(el)


f1_1669_id = build_1669_funnel("gsb038_schlieffen_1944_midfront_254", "4d4c5355", 12.30375, 10.2780, 10.4805)
f2_1669_id = build_1669_funnel("gsb038_schlieffen_1944_midback_59",  "5a5d0b6a", -9.7470,  10.2240, 10.4265)

# Align external 1530/1515 stiffener bands on Funnel #1 (43020..43031) and Funnel #2 (43192..43203)
# uniformly flush to the vertical X=±3.0000 1669 trunk (outer band radius 3.0450 m -> 45 mm proud rib!):
# Stock 1530 outer radius is 2.500 m -> scale = 3.0450 / 2.500 = 1.2180!
# Stock 1515 Z=[0, 0.17] -> pos.x = ±2.8750, scale.z = 1.0 -> world X = ±[2.8750, 3.0450] (0.0000 m flush with 1530!)
for cz_f, z_fore_t, z_aft_t, band_groups in [
    (12.30375, 14.9280,  9.6795, [(15.280, 43020, 43021, 43022, 43023),
                                  (19.960, 43024, 43025, 43026, 43027),
                                  (21.520, 43028, 43029, 43030, 43031)]),
    (-9.74700, -7.4415, -12.0525, [(15.280, 43192, 43193, 43194, 43195),
                                   (19.960, 43196, 43197, 43198, 43199),
                                   (21.520, 43200, 43201, 43202, 43203)]),
]:
    sx_1515 = (z_fore_t - z_aft_t) / 5.04
    for y_b, id_fore, id_aft, id_port, id_stbd in band_groups:
        make_stock_part(1530, (0.0, y_b, z_fore_t), (0.0, 0.0, 0.0), (1.2180, 1.0, 1.2180),
                        color="59666B", armor=15, physics=False, iid=id_fore)
        make_stock_part(1530, (0.0, y_b, z_aft_t), (0.0, 180.0, 0.0), (1.2180, 1.0, 1.2180),
                        color="59666B", armor=15, physics=False, iid=id_aft)
        make_stock_part(1515, (-2.8750, y_b, cz_f), (0.0, 270.0, 0.0), (sx_1515, 1.0, 1.0),
                        color="59666B", armor=15, physics=False, iid=id_port)
        make_stock_part(1515, ( 2.8750, y_b, cz_f), (0.0,  90.0, 0.0), (sx_1515, 1.0, 1.0),
                        color="59666B", armor=15, physics=False, iid=id_stbd)


# ==============================================================================
# MODULE 7: PROACTIVE FULL-SHIP SUPERSTRUCTURE REFINEMENTS
# ==============================================================================

# 7A. Cleanly rebuild Bridge Y=19.820..20.006 deck & wood veneer (eliminating 0.013mm degenerate 12522,
# 0.1mm degenerate 62182, asymmetric port/starboard pieces, AND preserving clear port/starboard stairwell
# openings for 318 stairs 62079 & 62087 at X=±[1.26, 1.97], Z=[18.96, 20.88]!).
for old_br in [12500, 12501, 12502, 12503, 12507, 12511, 12512, 12517, 12518, 12522, 12523, 12524,
               62182, 62183, 62184, 62185, 62186, 62187]:
    del_part(old_br)

# Exact symmetric outer Z-stations of Bridge 19.90 deck:
#   Z=18.6525 -> X=0.2500 (non-degenerate rounded stern tip!)
#   Z=18.9780 -> X=0.7890
#   Z=20.8800 -> X=2.0928 (top landing of stairs 62079/62087!)
#   Z=22.5645 -> X=3.2220
#   Z=23.3625 -> X=3.6405
#   Z=24.3420 -> X=3.9555
#   Z=26.1585 -> X=4.1790 (meets Main Tower cylinder 62001 R=3.00 at Z=26.178 & tower walls X=±2.943!)
# Aft of Z=20.8800: center spine X=[-1.2600, +1.2600] runs cleanly between the two stairwells!
make_sym_hull_701(18.6525, 18.9780, 19.8200, 19.9780, 19.8200, 19.9780,
                  0.2500, 0.2500, 0.7890, 0.7890, color="707B7F", armor=15, physics=True)
make_sym_hull_701(18.9780, 20.8800, 19.8200, 19.9780, 19.8200, 19.9780,
                  0.7890, 0.7890, 1.2600, 1.2600, color="707B7F", armor=15, physics=True)
# Forward of Z=20.8800 (ahead of stairwells): full symmetric width up to Z=22.5645, then port/stbd wings around 62001/tower core!
make_sym_hull_701(20.8800, 22.5645, 19.8200, 19.9780, 19.8200, 19.9780,
                  2.0928, 2.0928, 3.2220, 3.2220, color="707B7F", armor=15, physics=True)
for sgn in (-1.0, 1.0):
    for (za, xa_in, xa_out), (zf, xf_in, xf_out) in [
        ((22.5645, 1.6000, 3.2220), (23.3625, 2.1000, 3.6405)),
        ((23.3625, 2.1000, 3.6405), (24.3420, 2.6500, 3.9555)),
        ((24.3420, 2.6500, 3.9555), (26.1585, 2.8500, 4.1790)),
    ]:
        q_w = np.array([
            [sgn * xa_in,  za],
            [sgn * xa_out, za],
            [sgn * xf_out, zf],
            [sgn * xf_in,  zf],
        ])
        make_quad_slab_701(q_w, 19.8200, 19.9780, color="707B7F", armor=15, physics=True)
        # Matching 28 mm wood veneer (#786A5D, ignorePhysics=true), inset 55 mm from outer edge!
        q_v = np.array([
            [sgn * xa_in,           za],
            [sgn * (xa_out - 0.055), za],
            [sgn * (xf_out - 0.055), zf],
            [sgn * xf_in,           zf],
        ])
        make_quad_slab_701(q_v, 19.9780, 20.0060, color="786A5D", armor=0, physics=False)

# Wood veneer on aft spine & mid landing (leaving stairwell openings [1.26, 2.09] completely open!)
make_sym_hull_701(18.7000, 18.9780, 19.9780, 20.0060, 19.9780, 20.0060,
                  0.2100, 0.2100, 0.7340, 0.7340, color="786A5D", armor=0, physics=False)
make_sym_hull_701(18.9780, 20.8800, 19.9780, 20.0060, 19.9780, 20.0060,
                  0.7340, 0.7340, 1.2200, 1.2200, color="786A5D", armor=0, physics=False)
make_sym_hull_701(20.8800, 22.5645, 19.9780, 20.0060, 19.9780, 20.0060,
                  2.0378, 2.0378, 3.1670, 3.1670, color="786A5D", armor=0, physics=False)

# Add symmetric German 2m railings (1293, ignorePhysics=true) along the outer perimeter of Bridge 19.90 deck!
for sgn in (-1.0, 1.0):
    for (x0, z0), (x1, z1) in [
        ((sgn * 2.07, 20.90), (sgn * 3.20, 22.56)),
        ((sgn * 3.20, 22.56), (sgn * 3.93, 24.34)),
        ((sgn * 3.93, 24.34), (sgn * 4.15, 26.12)),
    ]:
        mx, mz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
        seg_len = math.hypot(x1 - x0, z1 - z0)
        # Stock 1293 spans local Z=[-1.0425, +1.0425] (length 2.085 m), posts face outward along local +X
        yaw = math.degrees(math.atan2(x1 - x0, z1 - z0))
        if sgn < 0:
            yaw = (yaw + 180.0) % 360.0
        make_stock_part(1293, (mx, 20.006, mz), (0.0, yaw % 360.0, 0.0),
                        (1.0, 1.0, seg_len / 2.085), color="707D83", armor=0, physics=False)

# 7B. Cleanly rebuild Funnel #1 (Z=4.38..19.10) and Funnel #2 (Z=-21.42..-3.435) Y=18.149..18.334 platforms!
# Since the 1669 funnels are closed solid hulls passing vertically through Y=18.149..18.334,
# replacing the 82 overlapping/asymmetric/degenerate floor splinters around F1 & F2 with clean, symmetric,
# non-overlapping full-width `701` platform slabs matching the exact outer perimeter (and meeting all 8 `789`
# curved side lobes `64000,64005,64010,64015,64020,64021,64041,64042`, bulwarks `43159..171, 43323..335`,
# and `1293/1294` railings) eliminates 100% of floor overlaps, asymmetries, and micro-slivers while saving ~68 parts!
f1_old_deck = [
    9955, 9956, 9957, 9958, 9960, 9962, 9963,
    62269, 62270, 62271, 62272, 62290, 62291, 62292, 62293,
    64001, 64002, 64003, 64004, 64006, 64007, 64008, 64009,
    64022, 64023, 64024, 64025, 64026, 64027, 64028, 64029,
    64030, 64031, 64032, 64033, 64034, 64035, 64036, 64037,
    64038, 64039, 64040
]
f2_old_deck = [
    10005, 10006, 10007, 10008, 10009, 10010, 10011, 10012, 10013, 10014, 10015, 10016,
    64011, 64012, 64013, 64014, 64016, 64017, 64018, 64019,
    64043, 64044, 64045, 64046, 64047, 64048, 64049, 64050, 64051, 64052,
    64053, 64054, 64055, 64056, 64057, 64058, 64059, 64060, 64061, 64062
]
for did in f1_old_deck + f2_old_deck:
    del_part(did)

# Funnel #1 symmetric Y=18.149..18.334 platform slabs (exact outer contour matching 64020/21 lobes at Z=4.38..8.98,
# side catwalks X=±3.996 at Z=9.3555..14.2065, 64000/05 AA tubs X=±4.125 at Z=14.5005..17.9805, and fore tongue Z=17.9805..19.100):
f1_profile = [
    ( 4.3800, 4.4340),
    ( 9.0198, 4.4340),
    ( 9.3555, 3.9960),
    (14.2065, 3.9960),
    (14.5005, 4.1250),
    (17.9805, 4.1250),
]
for (za, xa), (zf, xf) in zip(f1_profile[:-1], f1_profile[1:]):
    make_sym_hull_701(za, zf, 18.1490, 18.3340, 18.1490, 18.3340,
                      xa, xa, xf, xf, color="707B7F", armor=15, physics=True)
# Fore tongue of F1 platform (Z=17.9805..19.1000, X=2.4500 -> 2.0205)
make_sym_hull_701(17.9805, 19.1000, 18.1490, 18.3340, 18.1490, 18.3340,
                  2.4500, 2.4500, 2.0205, 2.0205, color="707B7F", armor=15, physics=True)

# Funnel #2 symmetric Y=18.149..18.334 platform slabs (exact outer contour matching aft rounded tail Z=-21.4215..-20.3205,
# aft searchlight wings X=±5.520 at Z=-17.3205..-15.420, 64010/15 AA tubs X=±4.155 at Z=-15.0555..-11.5755,
# side catwalks X=±3.996 at Z=-11.2785..-8.5665, 64041/42 lobes X=±4.866 at Z=-8.1909..-3.6015, and fore bow Z=-3.6015..-3.435):
f2_profile = [
    (-21.4215, 0.4215),
    (-21.0990, 0.7785),
    (-20.3205, 1.0995),
    (-17.3205, 5.5200),
    (-15.4200, 5.4315),
    (-15.0555, 4.1550),
    (-11.5755, 4.1550),
    (-11.2785, 3.9960),
    ( -8.5665, 3.9960),
    ( -8.1909, 4.8660),
    ( -3.6015, 4.8660),
    ( -3.4350, 1.2285),
]
for (za, xa), (zf, xf) in zip(f2_profile[:-1], f2_profile[1:]):
    make_sym_hull_701(za, zf, 18.1490, 18.3340, 18.1490, 18.3340,
                      xa, xa, xf, xf, color="707B7F", armor=15, physics=True)

# 7C. Clean up remaining micro-slivers, asymmetric bow piece 10256, & off-center aft mast rails 10107/10109!
# 1) Center 10107 and 10109 on X=0.0
parts[10107].find("position").set("x", "0")
parts[10109].find("position").set("x", "0")

# 2) Fix 0.0mm degenerate edges on symmetric bow bulwark wedges 39 (port) & 10256 (starboard):
# Give their forward bottom tip at Z=132.1615 a clean 0.1000 m inner/outer wall thickness matching their aft end!
for sgn, iid_bw in [(-1.0, 39), (1.0, 10256)]:
    c_bw = np.array([
        [sgn * 3.9953, 7.6600, 132.1615],
        [sgn * 4.0953, 7.6600, 132.1615],
        [sgn * 4.2595, 8.4444, 132.6500],
        [sgn * 4.3595, 8.4444, 132.6501],
        [sgn * 4.1568, 7.6600, 131.3937],
        [sgn * 4.2568, 7.6600, 131.3937],
        [sgn * 4.4065, 8.4076, 131.8501],
        [sgn * 4.5065, 8.4076, 131.8501],
    ])
    make_oriented_701(c_bw, color="6B777B", armor=16, physics=True, iid=iid_bw)

# 3) Merge 3mm aft deckhouse slivers 42049/42051/42058/42060 (Z=-28.1265..-28.1235) into 42046/42050/42055/42059!
for sl_id in (42049, 42051, 42058, 42060):
    del_part(sl_id)
for sgn, id_d, id_w in [(-1.0, 42046, 42055), (1.0, 42050, 42059)]:
    qd = np.array([
        [sgn * 5.0346, -28.3200],
        [sgn * 6.0135, -28.3200],
        [sgn * 6.0135, -28.1235],
        [sgn * 5.0775, -28.1235],
    ])
    make_quad_slab_701(qd, 12.5780, 12.7460, color="707B7F", armor=15, physics=True, iid=id_d)
    make_quad_slab_701(qd, 12.7460, 12.7780, color="786A5D", armor=0, physics=False, iid=id_w)

# 4) Remove 62081..62083 & 62089..62091 (0.1mm slivers under forward director 62000; replaced by clean director pedestal below),
# remove 0.1mm degenerate slivers 62011, 12334, 62133, 62181, 62166, 62142..62144, 62253..62254, 62263..62264, 62276..62277, 62285..62286,
# and fix 62255 / 62278 (0.009mm degenerate tip at Z=34.6875 -> give clean 30 mm tip width so min edge >= 30 mm!).
for junk_sliver in [
    62081, 62082, 62083, 62089, 62090, 62091,
    62011, 12334, 62133, 62181, 62166, 62142, 62143, 62144,
    62253, 62254, 62263, 62264, 62276, 62277, 62285, 62286,
]:
    del_part(junk_sliver)

for sgn, iid_tri in [(-1.0, 62255), (1.0, 62278)]:
    q_tri = np.array([
        [sgn * 4.5112, 31.6800],
        [sgn * 6.0060, 31.6800],
        [sgn * 6.0060, 34.6875],
        [sgn * 5.9500, 34.6875],
    ])
    make_quad_slab_701(q_tri, 10.2400, 10.3810, color="707B7F", armor=0, physics=False, iid=iid_tri)

# 7D. Add Iconic 15x OBJ Upper Director Cupolas, Rangefinder Arms, Radar Frames & Aft SL-8 Dome!
# Using pure native Hull/Decoration primitives (0, 701, 727, 788) so zero weapon/FCR module side-effects occur!

# (1) MAIN TOWER TOP 10.5m RANGEFINDER & FuMO RADAR DIRECTOR (`gf001_10_5m_rangefinders_273` + `gm027_274` + `gm476_275`)
# Sits directly on top of `140001` (Y=30.6825, Z=26.1788, R=1.5645):
# - Armored rotating cupola cylinder: R=1.370 m, Y=[30.6825, 32.9700], Z=26.1950
make_vertical_cyl(0.0, 30.6825, 32.9700, 26.1950, 1.3700, color="6B777B", armor=16, physics=True)
# - Transverse 10.5m armored optical rangefinder tube: X=[-5.525, +5.525], Y=32.01, Z=26.35, R=0.26 m + end hoods R=0.34 m
add_part(ng.make_round_hull(alloc_id(), (-5.525, 32.010, 26.350), 0.250, (5.525, 32.010, 26.350), 0.250,
                            color="6B777B", armor=15, physics=True, decimals=6))
for sgn in (-1.0, 1.0):
    add_part(ng.make_round_hull(alloc_id(), (sgn * 4.850, 32.010, 26.350), 0.330, (sgn * 5.550, 32.010, 26.350), 0.330,
                                color="59666B", armor=15, physics=True, decimals=6))
    # Side observation blisters on cupola (X=±[1.35, 2.14], Y=[31.42, 32.68], Z=[25.55, 26.82])
    q_bl = np.array([
        [sgn * 1.250, 25.550],
        [sgn * 2.140, 25.680],
        [sgn * 2.140, 26.720],
        [sgn * 1.250, 26.850],
    ])
    make_quad_slab_701(q_bl, 31.420, 32.680, color="6B777B", armor=15, physics=True)
# - Forward FuMO 26/27 radar mattress frame (`gm476_275` at Z=28.0..28.95, Y=31.36..33.34, X=[-1.98, +1.98])
make_sym_hull_701(27.500, 28.580, 31.400, 32.300, 31.400, 32.300,
                  0.350, 0.350, 0.350, 0.350, color="59666B", armor=10, physics=True)
make_sym_hull_701(28.580, 28.880, 31.365, 33.345, 31.365, 33.345,
                  1.980, 1.980, 1.980, 1.980, color="4A5459", armor=8, physics=False)
# - Upper command cupola & top dome (`gm027_274`, Y=32.97..36.67, Z=26.15):
make_vertical_cyl(0.0, 32.9700, 35.0800, 26.1500, 1.2400, color="6B777B", armor=15, physics=True)
make_vertical_cyl(0.0, 35.0800, 35.9500, 25.9600, 0.7600, color="6B777B", armor=15, physics=True)
# Smooth hemisphere cap `788` (local R=1.5, Y=[0, 1.5]) -> scale=(0.5067, 0.48, 0.5067) -> R=0.76m, H=0.72m!
make_stock_part(788, (0.0, 35.9500, 25.9600), (0.0, 0.0, 0.0), (0.506667, 0.480000, 0.506667),
                color="6B777B", armor=15, physics=True)
# Upper FuMO radar array on gm027_274 (Z=28.44..28.74, Y=33.48..35.42, X=[-1.98, +1.98])
make_sym_hull_701(27.200, 28.440, 34.180, 34.720, 34.180, 34.720,
                  0.320, 0.320, 0.320, 0.320, color="59666B", armor=8, physics=True)
make_sym_hull_701(28.440, 28.740, 33.480, 35.420, 33.480, 35.420,
                  1.980, 1.980, 1.980, 1.980, color="4A5459", armor=8, physics=False)

# (2) FORWARD CONNING TOWER 7m RANGEFINDER & FuMO RADAR (`gf003_7m_rangefinder_271` + `gm476_272`)
# Sits directly on top of `62000` (Y=18.3690, Z=35.7430, R=1.5150):
make_vertical_cyl(0.0, 18.3690, 20.7630, 35.6800, 1.5150, color="6B777B", armor=16, physics=True)
add_part(ng.make_round_hull(alloc_id(), (-3.728, 19.560, 35.450), 0.230, (3.728, 19.560, 35.450), 0.230,
                            color="6B777B", armor=15, physics=True, decimals=6))
for sgn in (-1.0, 1.0):
    add_part(ng.make_round_hull(alloc_id(), (sgn * 3.050, 19.560, 35.450), 0.290, (sgn * 3.740, 19.560, 35.450), 0.290,
                                color="59666B", armor=15, physics=True, decimals=6))
# Periscope cupola on roof (Y=20.763..21.35, Z=35.66) + Forward FuMO radar frame (`gm476_272`, Z=38.28..38.60, Y=19.32..21.28)
make_vertical_cyl(-0.480, 20.7630, 21.3500, 35.6600, 0.3000, color="59666B", armor=12, physics=True)
make_sym_hull_701(37.100, 38.280, 19.350, 20.250, 19.350, 20.250,
                  0.350, 0.350, 0.350, 0.350, color="59666B", armor=10, physics=True)
make_sym_hull_701(38.280, 38.580, 19.325, 21.280, 19.325, 21.280,
                  1.980, 1.980, 1.980, 1.980, color="4A5459", armor=8, physics=False)

# (3) AFT SUPERSTRUCTURE SL-8 SPHERICAL AA DIRECTOR DOME (`gf005_4m_rangefinder_type_sl_8_64` at Z=-25.317)
# Sits directly on top of `62004` (Y=17.0120, Z=-25.3170, R=1.4600):
# Base collar Y=[17.012, 17.300], R=1.46 -> 1.85 m + smooth 24-gon sphere `727` (local R=1.5, scale=1.4167 -> R=2.125 m, center Y=18.52, top Y=20.24!)
make_vertical_cyl(0.0, 17.0120, 17.3500, -25.3200, 1.4600, 1.8200, color="6B777B", armor=15, physics=True)
make_stock_part(727, (0.0, 18.5350, -25.3200), (0.0, 0.0, 0.0), (1.416667, 1.136000, 1.416667),
                color="6B777B", armor=15, physics=True)
# Transverse 4m rangefinder ears on the SL-8 spherical dome (X=[-2.21, +2.21], Y=19.05, Z=-25.32)
add_part(ng.make_round_hull(alloc_id(), (-2.210, 19.050, -25.320), 0.240, (2.210, 19.050, -25.320), 0.240,
                            color="59666B", armor=12, physics=True, decimals=6))

# (4) AFT SUPERSTRUCTURE 7m RANGEFINDER & FuMO RADAR (`gf003_7m_rangefinder_66` + `gm476_67` at Z=-32.318)
# Sits directly on top of `62005` (Y=15.3510, Z=-32.3175, R=1.4512):
make_vertical_cyl(0.0, 15.3510, 17.7450, -32.3180, 1.5150, color="6B777B", armor=16, physics=True)
add_part(ng.make_round_hull(alloc_id(), (-3.728, 16.540, -32.070), 0.230, (3.728, 16.540, -32.070), 0.230,
                            color="6B777B", armor=15, physics=True, decimals=6))
for sgn in (-1.0, 1.0):
    add_part(ng.make_round_hull(alloc_id(), (sgn * 3.050, 16.540, -32.070), 0.290, (sgn * 3.740, 16.540, -32.070), 0.290,
                                color="59666B", armor=15, physics=True, decimals=6))
make_vertical_cyl(0.480, 17.7450, 18.3500, -32.3000, 0.3000, color="59666B", armor=12, physics=True)
# Aft-facing FuMO radar frame (`gm476_67`, Z=-35.25..-34.95, Y=16.31..18.28)
make_sym_hull_701(-34.950, -33.750, 16.330, 17.230, 16.330, 17.230,
                  0.350, 0.350, 0.350, 0.350, color="59666B", armor=10, physics=True)
make_sym_hull_701(-35.250, -34.950, 16.306, 18.280, 16.306, 18.280,
                  1.980, 1.980, 1.980, 1.980, color="4A5459", armor=8, physics=False)

# 7E. Add Paired Kriegsmarine Watertight Doors (`1051` German Watertight Door I, ignorePhysics="true")
# Stock 1051 local bbox: X=[-0.327, +0.327], Y=[-0.877, +0.911] (bottom at Y_pos - 0.877*sy), Z=[-0.024, +0.055] (+Z faces outward!).
# Verify exact superstructure wall positions from `cm051_*` & `cm029_*` in OBJ:
doors_spec = [
    # Lower superstructure deckhouse sides (deck Y=8.04 -> center Y=8.92, wall X=±7.4925 at Z=45.98 & X=±4.500 at Z=26.18 & X=±3.490 at Z=-14.93 & X=±5.530 at Z=-26.58)
    ( 7.500,  8.920,  45.980,  90.0),
    (-7.500,  8.920,  45.980, 270.0),
    ( 7.500,  8.920,  38.130,  90.0),
    (-7.500,  8.920,  38.130, 270.0),
    ( 4.508,  8.920,  26.180,  90.0),
    (-4.508,  8.920,  26.180, 270.0),
    ( 4.508,  8.920,  23.090,  90.0),
    (-4.508,  8.920,  23.090, 270.0),
    ( 3.500,  8.920, -14.930,  90.0),
    (-3.500,  8.920, -14.930, 270.0),
    ( 5.540,  8.920, -26.580,  90.0),
    (-5.540,  8.920, -26.580, 270.0),
    # Second tier deckhouse (deck Y=10.40 -> center Y=11.28, wall X=±4.508 at Z=30.09)
    ( 4.508, 11.280,  30.090,  90.0),
    (-4.508, 11.280,  30.090, 270.0),
    # Third tier deckhouse (deck Y=12.80 -> center Y=13.68, wall X=±4.508 at Z=27.06)
    ( 4.508, 13.680,  27.060,  90.0),
    (-4.508, 13.680,  27.060, 270.0),
    # Conning tower side doors (deck Y=15.20 -> center Y=16.08, wall X=±3.012 at Z=36.59)
    ( 3.015, 16.080,  36.590,  90.0),
    (-3.015, 16.080,  36.590, 270.0),
    # Upper bridge tower side doors (deck Y=22.40 -> center Y=23.28, wall X=±2.950 at Z=25.06)
    ( 2.950, 23.280,  25.065,  90.0),
    (-2.950, 23.280,  25.065, 270.0),
]
for dx, dy, dz, ry in doors_spec:
    make_stock_part(1051, (dx, dy, dz), (0.0, ry, 0.0), (0.95, 0.95, 1.0),
                    color="5C676B", armor=0, physics=False)


# ==============================================================================
# FINAL COLOR SWEEP: Ensure ZERO remaining 255-channel marker colors anywhere!
# ==============================================================================
marker_restored = []
for iid, el in parts.items():
    if iid in removed or iid in replaced:
        continue
    c_el = el.find("color")
    if c_el is not None:
        hx = c_el.get("hex", "").upper()
        r_c, g_c, b_c = int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)
        if 255 in (r_c, g_c, b_c):
            new_hx = "647075" if hx == "0000FF" else "6B777B"
            c_el.set("hex", new_hx)
            marker_restored.append((iid, hx, new_hx))


# ==============================================================================
# APPLY MUTATIONS TO XML TREE & UPDATE PARTGROUPS SAFELY
# ==============================================================================
for iid in sorted(removed):
    if iid in replaced:
        # replaced takes precedence over removed if both were called
        removed.discard(iid)
for iid in sorted(removed):
    ship.remove(parts[iid])

for iid, new_el in replaced.items():
    idx = list(ship).index(parts[iid])
    ship.remove(parts[iid])
    ship.insert(idx, new_el)

insert_at = next(i for i, ch in enumerate(ship) if ch.tag != "part")
for iid, new_el in created.items():
    ship.insert(insert_at, new_el)
    insert_at += 1

final_part_ids = {int(p.get("instanceId")) for p in ship.findall("part")}
for grp in ship.findall("partGroups/group"):
    ids = [int(x) for x in grp.get("ids", "").split(",") if x.strip()]
    ids = [i for i in ids if i not in removed and i in final_part_ids]
    if grp.get("hotkey") == "0":
        existing_set = set(ids)
        for cid in created:
            if cid not in existing_set:
                ids.append(cid)
                existing_set.add(cid)
    assert ids, f"Group {grp.get('hotkey')} became empty!"
    prim = int(grp.get("primary", "0"))
    if prim not in ids:
        grp.set("primary", str(ids[0]))
    grp.set("ids", ",".join(map(str, ids)))

ET.indent(tree, space="  ")
tree.write(OUT_NA, encoding="utf-8", xml_declaration=True)

summary = {
    "input_parts": len(parts),
    "output_parts": len(final_part_ids),
    "removed_count": len(removed),
    "replaced_count": len(replaced),
    "created_count": len(created),
    "net_delta": len(final_part_ids) - len(parts),
    "f1_1669_iid": f1_1669_id,
    "f2_1669_iid": f2_1669_id,
    "extra_markers_restored": marker_restored,
    "output_sha256": sha256(OUT_NA.read_bytes()).hexdigest(),
}
(OUT_DIR / "build_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(summary, indent=2, ensure_ascii=False))
