"""Rebuild 03_forward on V25 baseline:
1. Fix Pic 6: align #11962/#11964 with parapet #30031-#30035 (zero dark seam) and reseat/rebuild hinge shafts #30165/#30175 cleanly onto deck Y=12.578..14.979.
2. Fix Pic 2 & V25 audit: replace polygonal/fan 701 semicircular platforms (Y=10.38 L/R lobes, Y=24.78 front lobe, Y=27.78 front lobe) with single smooth Type-0 cylinders (base + wood finish).
3. Fix Pic 3: rebuild port/starboard 3-bay shield boxes (#30111-#30134, #30137-#30160) with exact mitered shared edges, unified divider walls, zero clipping notches, zero bottom gaps.
4. Fix 0.08mm degenerate edges on folding gangway noses (#130041/#130050).
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import numpy as np

HERE = Path(__file__).resolve().parent
BASE_DIR = HERE.parent
ROOT = BASE_DIR.parents[1]
sys.path[:0] = [
    str(Path.home() / ".codex/skills/navalart-native-shipwright/scripts"),
    str(ROOT / "work/工作07_5000"),
]
from native_geometry import F, make_round_hull, make_vertex_hull, mesh, volume
from orientation import forward_score, orient

V25_PATH = BASE_DIR / "Schlieffen_V25.na"
OUT_PATH = HERE / "branch.na"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_701(ident, verts, color="6B777B", gloss=5, armor=0, physics=True, deck_type=None):
    v = np.asarray(verts, dtype=float)
    v = v[orient(v)]
    p = make_vertex_hull(ident, v, color=color, gloss=gloss, armor=armor, physics=physics, decimals=7)
    if deck_type:
        p.find("color").set("deckType", deck_type)
    return p


def make_cyl_0(ident, cx, cz, y0, y1, rx, rz=None, color="6B777B", gloss=5, armor=0, physics=True, deck_type=None):
    if rz is None:
        rz = rx
    p = make_round_hull(ident, [cx, y0, cz], rx, [cx, y1, cz], rx, color=color, gloss=gloss, armor=armor, physics=physics, decimals=7)
    if abs(rz - rx) > 1e-6:
        # native_geometry make_round_hull aligns local Z along cylinder axis (Y), local X along X, local Y along Z
        # Adjust height/width on hull element: check scale/hull
        hull = p.find("hull")
        if hull is not None:
            hull.set("height", f"{2.0 * rz:.7f}".rstrip("0").rstrip("."))
    if deck_type:
        p.find("color").set("deckType", deck_type)
    return p


def extrude_quad_xz(quad_xz, y0, y1):
    # quad_xz: 4 points in (x, z) order around perimeter
    q = np.asarray(quad_xz, dtype=float)
    lo = np.c_[q[:, 0], np.full(4, y0), q[:, 1]]
    hi = np.c_[q[:, 0], np.full(4, y1), q[:, 1]]
    return np.array([lo[0], lo[1], hi[0], hi[1], lo[3], lo[2], hi[3], hi[2]])


def miter_offsets(pts_xz, thickness, inward_sign=1.0):
    """Given an open polyline of 2D points (x,z), compute offset polyline at distance thickness."""
    p = np.asarray(pts_xz, dtype=float)
    tangents = np.diff(p, axis=0)
    tangents = tangents / np.linalg.norm(tangents, axis=1)[:, None]
    # Left normal (-dz, dx)
    normals = np.c_[-tangents[:, 1], tangents[:, 0]] * inward_sign
    moves = [normals[0]]
    for a, b in zip(normals, normals[1:]):
        denom = 1.0 + float(a @ b)
        moves.append((a + b) / denom)
    moves.append(normals[-1])
    return p + np.array(moves) * thickness


def main():
    tree = ET.parse(V25_PATH)
    ship = tree.find("ship")
    parts = {int(p.get("instanceId")): p for p in ship.findall("part")}
    upper_group = next(g for g in ship.findall("partGroups/group") if g.get("hotkey") == "0")
    deck_group = next(g for g in ship.findall("partGroups/group") if g.get("hotkey") == "4")

    removed = set()
    added = {}
    changed = {}
    next_id = 230001

    def alloc():
        nonlocal next_id
        while next_id in parts or next_id in added:
            next_id += 1
        i = next_id
        next_id += 1
        return i

    def replace_part(iid, new_el):
        changed[iid] = new_el

    def add_part(new_el, is_wood_finish=False):
        iid = int(new_el.get("instanceId"))
        added[iid] = (new_el, is_wood_finish)
        return iid

    # =========================================================================
    # 1. FIX PIC 6: Substructure #11962 & #11964 alignment + hinge shafts #30165/#30175
    # =========================================================================
    # Make #11964 outer wall vertical at X=±7.479 (matching #30033/#30034 bottom X=±7.479 exactly, removing 27mm tilt & jagged black line)
    v11964 = np.array([
        [-3.528, 12.578, 46.6785], [3.528, 12.578, 46.6785],
        [-3.528, 14.979, 46.6785], [3.528, 14.979, 46.6785],
        [-7.479, 12.578, 39.678],  [7.479, 12.578, 39.678],
        [-7.479, 14.979, 39.678],  [7.479, 14.979, 39.678],
    ])
    old64 = parts[11964]
    replace_part(11964, make_701(11964, v11964, color=old64.find("color").get("hex"), gloss=float(old64.find("color").get("gloss")), armor=float(old64.find("armor").get("value")), physics=True))

    # Extend #11962 front edge from (7.0995, 39.63) cleanly to meet #11964 at (7.479, 39.678) — closes the 48mm vertical black gap!
    v11962 = np.array([
        [-7.479, 12.578, 39.678],  [7.479, 12.578, 39.678],
        [-7.479, 14.979, 39.678],  [7.479, 14.979, 39.678],
        [-6.7125, 12.578, 39.309], [6.7125, 12.578, 39.309],
        [-6.7125, 14.979, 39.309], [6.7125, 14.979, 39.309],
    ])
    old62 = parts[11962]
    replace_part(11962, make_701(11962, v11962, color=old62.find("color").get("hex"), gloss=float(old62.find("color").get("gloss")), armor=float(old62.find("armor").get("value")), physics=True))

    # Reseat vertical hinge/support shafts #30165 (stbd) & #30175 (port) cleanly onto lower deck Y=12.578 up to gangway underside Y=14.979
    # Place flush at X=±7.1055, Z=39.0855 (centered under the gangway beam/front hinge) with clean collar
    for iid, side in ((30165, 1), (30175, -1)):
        old_s = parts[iid]
        cx = side * 7.1055
        cz = 39.0855
        cyl = make_cyl_0(iid, cx, cz, 12.568, 14.985, 0.115, 0.115, color=old_s.find("color").get("hex"), gloss=float(old_s.find("color").get("gloss")), armor=0, physics=True)
        replace_part(iid, cyl)
        # Add neat bottom base collar & top hinge knuckle under gangway
        add_part(make_cyl_0(alloc(), cx, cz, 12.568, 12.71, 0.165, 0.165, color="6B777B", gloss=5, armor=0, physics=True))
        add_part(make_cyl_0(alloc(), cx, cz, 14.84, 14.985, 0.165, 0.165, color="6B777B", gloss=5, armor=0, physics=True))

    # Fix 0.08mm degenerate tip edge on folding gangway noses #130041 (port) & #130050 (stbd)
    # Give clean 40mm blunt nose width instead of 0.08mm pinched edge
    for iid, side in ((130041, -1), (130050, 1)):
        v_old, _ = mesh(parts[iid])
        # Aft face at Z=39.45 (x in 6.8955..7.317), front face at Z=39.507 (widen to 7.065..7.145 = 80mm clean edge)
        xa0, xa1 = sorted([side * 6.8955, side * 7.317])
        xf0, xf1 = sorted([side * 7.0655, side * 7.1455])
        vn = np.array([
            [xf0, 14.979, 39.507], [xf1, 14.979, 39.507],
            [xf0, 15.159, 39.507], [xf1, 15.159, 39.507],
            [xa0, 14.979, 39.450], [xa1, 14.979, 39.450],
            [xa0, 15.159, 39.450], [xa1, 15.159, 39.450],
        ])
        replace_part(iid, make_701(iid, vn, color="6B777B", gloss=5, armor=0, physics=True))

    # =========================================================================
    # 2. FIX PIC 2 & CIRCULAR PLATFORMS: Replace polygonal/fan 701 lobes with single smooth Type-0 cylinders!
    # =========================================================================
    # 2a. Y=10.22..10.406 Left & Right semicircular gun lobes (36 fragmented 701 -> 4 smooth Type-0 cylinders!)
    r_lobe_old = [12467, 12471, 12475, 12479, 12481, 12483, 12485, 12487, 62122, 62123, 62124, 62128, 62129, 62132]
    l_lobe_old = list(range(130007, 130029))
    # Fit exact circle from existing right lobe outer rim points
    r_pts = np.concatenate([mesh(parts[i])[0] for i in r_lobe_old[:8] if i in parts])
    # In V25: X goes out to 9.066, Z spans 44.491..48.978 -> center Z = 46.735, radius = (48.978-44.491)/2 = 2.2435, center X = 9.066 - 2.2435 = 6.8225
    cz_10 = 0.5 * (float(r_pts[:, 2].min()) + float(r_pts[:, 2].max()))
    rad_10 = 0.5 * (float(r_pts[:, 2].max()) - float(r_pts[:, 2].min()))
    cx_10 = float(r_pts[:, 0].max()) - rad_10
    for i in r_lobe_old + l_lobe_old:
        if i in parts:
            removed.add(i)
    for side in (-1, 1):
        # Steel structural cylinder base (physics ON)
        add_part(make_cyl_0(alloc(), side * cx_10, cz_10, 10.220, 10.378, rad_10, rad_10, color="707B7F", gloss=5, armor=0, physics=True))
        # Thin wood finish cylinder (ignorePhysics="true", inset 55mm so rim shows cleanly)
        add_part(make_cyl_0(alloc(), side * cx_10, cz_10, 10.378, 10.406, rad_10 - 0.055, rad_10 - 0.055, color="786A5D", gloss=5, armor=0, physics=False, deck_type="Wooden"), is_wood_finish=True)

    # 2b. Y=24.573..24.806 Bridge front semicircular protrusion (Pic 2 exact target! 9 fragmented 701 -> 2 smooth Type-0 cylinders!)
    lobe24_old = [12248, 12249, 12496, 12497, 12498, 12499, 62230, 62231, 62233]
    pts24 = np.concatenate([mesh(parts[i])[0] for i in lobe24_old if i in parts])
    # Measure exact chord at Z=32.02 (half-width X=1.608) and tip at Z=32.996 (sagitta h = 0.976)
    # Circle passing through (±1.608, 32.02) and (0, 32.996): R = (w^2 + h^2)/(2h) = (1.608^2 + 0.976^2)/(2*0.976) = 1.8126, cz = 32.996 - R = 31.1834
    w24 = 1.608
    z_chord24 = 32.020
    z_tip24 = float(pts24[:, 2].max())
    h24 = z_tip24 - z_chord24
    r24 = (w24 * w24 + h24 * h24) / (2.0 * h24)
    cz24 = z_tip24 - r24
    for i in lobe24_old:
        if i in parts:
            removed.add(i)
    add_part(make_cyl_0(alloc(), 0.0, cz24, 24.573, 24.778, r24, r24, color="6B777B", gloss=5, armor=0, physics=True))
    add_part(make_cyl_0(alloc(), 0.0, cz24, 24.778, 24.806, r24 - 0.055, r24 - 0.055, color="786A5D", gloss=5, armor=0, physics=False, deck_type="Wooden"), is_wood_finish=True)

    # 2c. Y=27.579..27.806 Upper bridge front small semicircular protrusion (4 fragmented 701 -> 2 smooth Type-0 cylinders!)
    lobe27_old = [12347, 12348, 12349, 62249]
    pts27 = np.concatenate([mesh(parts[i])[0] for i in lobe27_old if i in parts])
    w27 = 0.831
    z_chord27 = 29.810
    z_tip27 = float(pts27[:, 2].max())
    h27 = z_tip27 - z_chord27
    r27 = (w27 * w27 + h27 * h27) / (2.0 * h27)
    cz27 = z_tip27 - r27
    for i in lobe27_old:
        if i in parts:
            removed.add(i)
    add_part(make_cyl_0(alloc(), 0.0, cz27, 27.579, 27.778, r27, r27, color="6B777B", gloss=5, armor=0, physics=True))
    add_part(make_cyl_0(alloc(), 0.0, cz27, 27.778, 27.806, r27 - 0.055, r27 - 0.055, color="786A5D", gloss=5, armor=0, physics=False, deck_type="Wooden"), is_wood_finish=True)

    # =========================================================================
    # 3. FIX PIC 3: Rebuild port/starboard 3-bay shield boxes (#30111-#30134 & #30137-#30160)
    #    with exact mitered corners, unified shared divider walls, zero notches, zero bottom gaps
    # =========================================================================
    old_boxes = list(range(30111, 30135)) + list(range(30137, 30161))
    for i in old_boxes:
        if i in parts:
            removed.add(i)

    box_seams = []
    t_wall = 0.020
    for side in (1, -1):
        # Coordinates in starboard (+1) then mirrored cleanly for port (-1)
        x_in = 5.438
        x_out = 6.646
        z_a = 33.080
        z_a1 = 33.150
        z_a2 = 33.321
        z_m0 = 34.678
        z_m1 = 36.678
        z_f2 = 38.036
        z_f1 = 38.206
        z_f = 38.278

        y_deck = 15.178  # sits flush on steel deck (wood top is 15.206 so zero bottom gap!)
        y_low_floor = 15.366
        y_mid_floor = 15.598
        y_low_top = 16.566
        y_mid_top = 16.798

        def sx(x):
            return side * x

        def box_rect(x0, x1, z0, z1, y0, y1):
            xa, xb = sorted([sx(x0), sx(x1)])
            q = [(xa, z1), (xb, z1), (xb, z0), (xa, z0)]
            iid = alloc()
            add_part(make_701(iid, extrude_quad_xz(q, y0, y1), color="6B777B", gloss=5, armor=0, physics=True))
            return iid

        # 3a. Floor plinths (exact continuous footprint, zero step gaps between bays)
        # Aft bay (chamfered inner-aft corner: (x_in+0.241, z_a) -> (x_in+0.070, z_a1) -> (x_in, z_a2))
        # Use 3 clean shared-Z strips for aft chamfered plinth, 1 block for mid plinth, 3 for fore chamfered plinth
        for (xa0, za0), (xa1, za1) in [
            ((5.679, z_a), (5.508, z_a1)),
            ((5.508, z_a1), (x_in, z_a2)),
            ((x_in, z_a2), (x_in, z_m0)),
        ]:
            p0, p1 = sorted([sx(xa0), sx(x_out)])
            q0, q1 = sorted([sx(xa1), sx(x_out)])
            # trapezoid: aft=(p0..p1, za0), fwd=(q0..q1, za1)
            if side > 0:
                quad = [(q0, za1), (q1, za1), (p1, za0), (p0, za0)]
            else:
                quad = [(q0, za1), (q1, za1), (p1, za0), (p0, za0)]
            add_part(make_701(alloc(), extrude_quad_xz(quad, y_deck, y_low_floor), color="6B777B", gloss=5, armor=0, physics=True))

        # Mid bay plinth (higher floor 15.598)
        box_rect(x_in, x_out, z_m0, z_m1, y_deck, y_mid_floor)

        # Fore bay plinth (mirror of aft chamfer)
        for (xa0, za0), (xa1, za1) in [
            ((x_in, z_m1), (x_in, z_f2)),
            ((x_in, z_f2), (5.508, z_f1)),
            ((5.508, z_f1), (5.679, z_f)),
        ]:
            p0, p1 = sorted([sx(xa0), sx(x_out)])
            q0, q1 = sorted([sx(xa1), sx(x_out)])
            quad = [(q0, za1), (q1, za1), (p1, za0), (p0, za0)]
            add_part(make_701(alloc(), extrude_quad_xz(quad, y_deck, y_low_floor), color="6B777B", gloss=5, armor=0, physics=True))

        # 3b. Unified full-length outboard walls (one continuous outer wall per height step, sharing exact Z=z_m0, z_m1!)
        # Actually, to avoid any divider overshoot, place outer walls inside [z_a+t_wall, z_m0-t_wall/2], etc., OR miter the entire outer perimeter cleanly!
        # Let's build exact mitered perimeter for Aft bay, Mid bay, Fore bay with SHARED exact divider planes at Z=z_m0 and Z=z_m1 (zero overlap, zero notch!)
        z_m0_lo = z_m0 - 0.5 * t_wall
        z_m0_hi = z_m0 + 0.5 * t_wall
        z_m1_lo = z_m1 - 0.5 * t_wall
        z_m1_hi = z_m1 + 0.5 * t_wall

        # Shared transverse divider walls between bays (flush from x_in to x_out, full height y_low_floor..y_mid_top so ZERO step notch!)
        box_rect(x_in, x_out, z_m0_lo, z_m0_hi, y_low_floor, y_mid_top)
        box_rect(x_in, x_out, z_m1_lo, z_m1_hi, y_low_floor, y_mid_top)

        # Mid bay outer wall (flush between z_m0_hi and z_m1_lo) + inner doorway jambs (doorway Z=34.752..35.352)
        box_rect(x_out - t_wall, x_out, z_m0_hi, z_m1_lo, y_mid_floor, y_mid_top)
        box_rect(x_in, x_in + t_wall, z_m0_hi, 34.752, y_mid_floor, y_mid_top)
        box_rect(x_in, x_in + t_wall, 35.352, z_m1_lo, y_mid_floor, y_mid_top)

        # Aft bay mitered U-wall: from (x_out, z_m0_lo) -> (x_out, z_a) -> (5.679, z_a) -> (5.508, z_a1) -> (x_in, z_a2) -> (x_in, 34.017)
        # Plus small inner jamb from Z=34.617..z_m0_lo (doorway Z=34.017..34.617)
        aft_outer = np.array([
            [x_out, z_m0_lo],
            [x_out, z_a],
            [5.679, z_a],
            [5.508, z_a1],
            [x_in, z_a2],
            [x_in, 34.017],
        ])
        # Compute inward mitered inner polyline (inward is toward interior of box, i.e., left of CCW or right of CW)
        # Check orientation: first segment goes (x_out, z_m0_lo)->(x_out, z_a) i.e. (0, -1). Interior is -X (left normal is (+1, 0), so inward_sign = -1!)
        aft_inner = miter_offsets(aft_outer, t_wall, inward_sign=-1.0)
        # Lock start & end Z to exact planes (z_m0_lo and 34.017)
        aft_inner[0, 1] = z_m0_lo
        aft_inner[-1, 1] = 34.017
        for k in range(len(aft_outer) - 1):
            o0, o1 = aft_outer[k], aft_outer[k + 1]
            i0, i1 = aft_inner[k], aft_inner[k + 1]
            quad = [(sx(o0[0]), o0[1]), (sx(o1[0]), o1[1]), (sx(i1[0]), i1[1]), (sx(i0[0]), i0[1])]
            add_part(make_701(alloc(), extrude_quad_xz(quad, y_low_floor, y_low_top), color="6B777B", gloss=5, armor=0, physics=True))
        box_rect(x_in, x_in + t_wall, 34.617, z_m0_lo, y_low_floor, y_low_top)

        # Fore bay mitered U-wall: exact mirror of aft bay across Z=35.678
        # From (x_out, z_m1_hi) -> (x_out, z_f) -> (5.679, z_f) -> (5.508, z_f1) -> (x_in, z_f2) -> (x_in, 37.341)
        # First segment goes (0, +1); interior is -X (left normal is (-1, 0), so inward_sign = +1!)
        fore_outer = np.array([
            [x_out, z_m1_hi],
            [x_out, z_f],
            [5.679, z_f],
            [5.508, z_f1],
            [x_in, z_f2],
            [x_in, 37.341],
        ])
        fore_inner = miter_offsets(fore_outer, t_wall, inward_sign=1.0)
        fore_inner[0, 1] = z_m1_hi
        fore_inner[-1, 1] = 37.341
        for k in range(len(fore_outer) - 1):
            o0, o1 = fore_outer[k], fore_outer[k + 1]
            i0, i1 = fore_inner[k], fore_inner[k + 1]
            quad = [(sx(o0[0]), o0[1]), (sx(o1[0]), o1[1]), (sx(i1[0]), i1[1]), (sx(i0[0]), i0[1])]
            add_part(make_701(alloc(), extrude_quad_xz(quad, y_low_floor, y_low_top), color="6B777B", gloss=5, armor=0, physics=True))
        box_rect(x_in, x_in + t_wall, z_m1_hi, 36.741, y_low_floor, y_low_top)

    # Apply edits to XML tree
    for iid in sorted(removed):
        ship.remove(parts[iid])
    for iid, new_el in changed.items():
        old_el = parts[iid]
        idx = list(ship).index(old_el)
        ship.remove(old_el)
        ship.insert(idx, new_el)
    insert_at = list(ship).index(ship.find("partGroups"))
    added_upper, added_wood = [], []
    for iid, (new_el, is_wood) in added.items():
        ship.insert(insert_at, new_el)
        insert_at += 1
        if is_wood:
            added_wood.append(iid)
        else:
            added_upper.append(iid)

    for g in ship.findall("partGroups/group"):
        ids = [int(x) for x in g.get("ids").split(",") if x and int(x) not in removed]
        if g.get("hotkey") == "0":
            ids.extend(added_upper)
        elif g.get("hotkey") == "4":
            ids.extend(added_wood)
        g.set("ids", ",".join(map(str, ids)))

    ET.indent(tree, space="  ")
    tree.write(OUT_PATH, encoding="utf-8", xml_declaration=True)

    # Readback audit
    t_out = ET.parse(OUT_PATH)
    final = {int(p.get("instanceId")): p for p in t_out.find("ship").findall("part")}
    touched = list(changed.keys()) + list(added.keys())
    min_edge = 999.0
    min_vol = 999.0
    min_front = 999.0
    for iid in touched:
        p = final[iid]
        v, f = mesh(p)
        vol = float(volume(v, f))
        assert vol > 1e-6, (iid, vol)
        min_vol = min(min_vol, vol)
        if p.get("id") == "701":
            n, d = forward_score(v)
            assert n > 0 and d > 0, (iid, n, d)
            min_front = min(min_front, d)
            dmat = np.linalg.norm(v[:, None] - v[None, :], axis=2)
            np.fill_diagonal(dmat, 999.0)
            min_edge = min(min_edge, float(dmat.min()))
    assert min_edge > 0.005, f"Degenerate edge found: {min_edge}"

    report = {
        "input_sha256": digest(V25_PATH),
        "branch_sha256": digest(OUT_PATH),
        "parts_before": len(parts),
        "parts_after": len(final),
        "removed_count": len(removed),
        "added_count": len(added),
        "changed_count": len(changed),
        "net_change": len(added) - len(removed),
        "min_touched_701_edge_m": min_edge,
        "min_touched_volume_m3": min_vol,
        "min_touched_abcd_front_m": min_front,
        "circular_lobes_converted_to_type0": {
            "Y10.38_LR": {"cx": cx_10, "cz": cz_10, "r": rad_10, "replaced_701": len(r_lobe_old) + len(l_lobe_old), "new_type0": 4},
            "Y24.78_front": {"cx": 0.0, "cz": cz24, "r": r24, "replaced_701": len(lobe24_old), "new_type0": 2},
            "Y27.78_front": {"cx": 0.0, "cz": cz27, "r": r27, "replaced_701": len(lobe27_old), "new_type0": 2},
        },
        "hinge_shafts_reseated": [30165, 30175],
        "substructure_flush_aligned": [11962, 11964],
    }
    (HERE / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
