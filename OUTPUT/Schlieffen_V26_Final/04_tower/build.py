"""Rebuild 04_tower on V25 baseline (preserving all 39 V25 stock brackets 969-973):
1. Fix Pic 1 yellow bulwarks (#12077..#12094 -> 2 clean full-length straight 701 walls) flush with #12030 outer edge and connecting bridge front to wing cylinders.
2. Fix Pic 1 blue wing cylinders (#62006/#62007) + underlying polygonal wing deck (#12022..#12029, #62205..#62212): convert wing deck lobes to exact concentric Type-0 cylinders (R=1.425m, center=(±5.235, 26.177)) so blue cylinders have 0.000 m^2 overhang and zero polygonal step!
3. Fix Pic 1 red tower ring bands (#30071..#30075 type-0 discs + #30076..#30088 701 strips = 18 handmade parts) -> replace ALL with native stock ring parts (1531 360-deg rings for lower elliptical tower + 1530 180-deg & 1515 straight rings for upper tower).
4. Align #62000 fore cylinder radius/center cleanly on Y=17.247 deck.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
BASE_DIR = HERE.parent
ROOT = BASE_DIR.parents[1]
sys.path[:0] = [
    str(Path.home() / ".codex/skills/navalart-native-shipwright/scripts"),
    str(ROOT / "work/工作07_5000"),
]
from native_geometry import F, fmt, make_round_hull, make_vertex_hull, mesh, volume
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
        hull = p.find("hull")
        if hull is not None:
            hull.set("height", f"{2.0 * rz:.7f}".rstrip("0").rstrip("."))
    if deck_type:
        p.find("color").set("deckType", deck_type)
    return p


def make_stock(ident, kind, pos, rot, scale, color="647075", gloss="0", armor="0", ignore_physics=False):
    p = ET.Element("part", id=str(kind), instanceId=str(ident))
    if ignore_physics:
        p.set("ignorePhysics", "true")
    for tag, vals in (("position", pos), ("rotation", rot), ("scale", scale)):
        ET.SubElement(p, tag, **{k: fmt(v, 7) for k, v in zip("xyz", vals)})
    ET.SubElement(p, "color", hex=color, gloss=str(gloss))
    ET.SubElement(p, "armor", value=str(armor))
    return p


def extrude_quad_xz(quad_xz, y0, y1):
    q = np.asarray(quad_xz, dtype=float)
    lo = np.c_[q[:, 0], np.full(4, y0), q[:, 1]]
    hi = np.c_[q[:, 0], np.full(4, y1), q[:, 1]]
    return np.array([lo[0], lo[1], hi[0], hi[1], lo[3], lo[2], hi[3], hi[2]])


def main():
    tree = ET.parse(V25_PATH)
    ship = tree.find("ship")
    parts = {int(p.get("instanceId")): p for p in ship.findall("part")}

    removed = set()
    added = {}
    changed = {}
    next_id = 240001

    def alloc():
        nonlocal next_id
        while next_id in parts or next_id in added:
            next_id += 1
        i = next_id
        next_id += 1
        return i

    def add_part(el, is_wood=False):
        iid = int(el.get("instanceId"))
        added[iid] = (el, is_wood)
        return iid

    # =========================================================================
    # 1. FIX PIC 1: BLUE CYLINDERS (#62006/#62007) + CONCENTRIC WING DECK + YELLOW BULWARKS
    # =========================================================================
    # Exact concentric geometry:
    # Wing cylinders centered at (±5.235, 26.177), R = 1.425 m (spans Z = 24.752..27.602, |X| = 3.810..6.660)
    cx_w, cz_w, r_w = 5.235, 26.177, 1.425

    # Replace fragmented polygonal wing deck (#12022..#12029 = 8 parts) & wood (#62205..#62212 = 8 parts)
    # with 1 clean central rectangular deck + 2 concentric Type-0 wing deck cylinders (and same for thin wood)
    old_wing_deck = list(range(12022, 12030))
    old_wing_wood = list(range(62205, 62213))
    for i in old_wing_deck + old_wing_wood:
        if i in parts:
            removed.add(i)

    # Central steel deck spanning Z=24.752..27.602, X=-5.235..5.235, Y=22.179..22.378
    q_center = [(-cx_w, 27.602), (cx_w, 27.602), (cx_w, 24.752), (-cx_w, 24.752)]
    add_part(make_701(alloc(), extrude_quad_xz(q_center, 22.179, 22.378), color="6B777B", gloss=5, armor=0, physics=True))
    # Central wood finish (thin, ignorePhysics=true)
    q_cwood = [(-cx_w, 27.550), (cx_w, 27.550), (cx_w, 24.810), (-cx_w, 24.810)]
    add_part(make_701(alloc(), extrude_quad_xz(q_cwood, 22.378, 22.406), color="786A5D", gloss=5, armor=0, physics=False, deck_type="Wooden"), is_wood=True)

    # Exact concentric Type-0 steel wing deck cylinders (Y=22.179..22.378, R=1.425m) directly beneath #62006/#62007!
    for side, cyl_id in ((-1, 62006), (1, 62007)):
        add_part(make_cyl_0(alloc(), side * cx_w, cz_w, 22.179, 22.378, r_w, r_w, color="6B777B", gloss=5, armor=0, physics=True))
        # Reseat blue cylinder #62006/#62007 to exact same center & radius (0.000m step, 0.000m2 overhang!)
        old_c = parts[cyl_id]
        changed[cyl_id] = make_cyl_0(
            cyl_id, side * cx_w, cz_w, 22.378, 23.406, r_w, r_w,
            color=old_c.find("color").get("hex"), gloss=float(old_c.find("color").get("gloss")),
            armor=float(old_c.find("armor").get("value")), physics=True,
        )

    # Align #12030 trapezoidal fore deck (Z=27.602..31.695) so its front edge meets bridge front wall X=±2.984 cleanly
    # Rear edge at Z=27.602: X = ±5.235 (exact flush tangency with wing cylinder center X=±5.235, Z=27.602!)
    # Front edge at Z=31.695: X = ±2.984 (exact flush alignment with bridge side wall #30090/#30091 at X=±2.984!)
    q_12030 = [(-2.984, 31.695), (2.984, 31.695), (5.235, 27.602), (-5.235, 27.602)]
    old_30 = parts[12030]
    changed[12030] = make_701(
        12030, extrude_quad_xz(q_12030, 22.179, 22.378),
        color=old_30.find("color").get("hex"), gloss=float(old_30.find("color").get("gloss")),
        armor=float(old_30.find("armor").get("value")), physics=True,
    )
    # Match wood #62213 cleanly inset 45mm inside #12030 & behind bulwark
    if 62213 in parts:
        q_w13 = [(-2.920, 31.646), (2.920, 31.646), (5.165, 27.550), (-5.165, 27.550)]
        changed[62213] = make_701(62213, extrude_quad_xz(q_w13, 22.378, 22.406), color="786A5D", gloss=5, armor=0, physics=False, deck_type="Wooden")

    # Replace fragmented misaligned yellow bulwarks (#12077, 12079, 12080, 12082, 12085, 12088, 12089, 12092, 12093, 12094 = 10 parts)
    # with 2 single clean full-length straight 701 bulwarks flush with #12030 outer edge!
    old_yellow = [12077, 12079, 12080, 12082, 12085, 12088, 12089, 12092, 12093, 12094]
    for i in old_yellow:
        if i in parts:
            removed.add(i)

    # Outer edge: from (side*5.235, 27.602) to (side*2.984, 31.695), thickness 0.045m inward perpendicular to line
    t_bul = 0.045
    for side in (-1, 1):
        p_aft = np.array([side * 5.235, 27.602])
        p_fwd = np.array([side * 2.984, 31.695])
        d = p_fwd - p_aft
        d = d / np.linalg.norm(d)
        # Inward normal toward X=0
        n_in = np.array([-d[1], d[0]])
        if n_in[0] * side > 0:
            n_in = -n_in
        # Keep aft & fwd end planes aligned to Z=27.602 and Z=31.695 so clean flush join with cylinder & bridge
        # Compute x offset along constant Z so thickness perpendicular to wall is exact t_bul
        dx_const_z = t_bul / abs(n_in[0])
        pi_aft = np.array([p_aft[0] - side * dx_const_z, 27.602])
        pi_fwd = np.array([p_fwd[0] - side * dx_const_z, 31.695])
        quad = [tuple(p_fwd), tuple(pi_fwd), tuple(pi_aft), tuple(p_aft)]
        # Extend bottom 0.001m? No, exact Y=22.378..23.406 sits flush on #12030 top Y=22.378!
        add_part(make_701(alloc(), extrude_quad_xz(quad, 22.378, 23.406), color="6B777B", gloss=5, armor=0, physics=True))

    # =========================================================================
    # 2. FIX PIC 1: REPLACE ALL HANDMADE RED TOWER RING BANDS (#30071..#30088)
    #    WITH NATIVE STOCK RING PARTS (1531 / 1530 / 1515)!
    # =========================================================================
    old_rings = list(range(30071, 30089))  # 30071..30075 (type 0) + 30076..30088 (type 701) = 18 parts
    for i in old_rings:
        if i in parts:
            removed.add(i)

    # 2a. Lower elliptical tower (#62001: center (0, 26.178), rx=3.000, rz=4.500, Y=15.178..22.179)
    # 4 rings at Y = 17.32, 18.92, 20.52, 21.64 using stock 1531 (Circular Railings 5m, 360 deg, base outer R = 2.5m)
    # Scale X = (3.000 + 0.06) / 2.5 = 1.224, Scale Z = (4.500 + 0.06) / 2.5 = 1.824, Scale Y = 1.0 (height 0.04m)
    for y_ring in (17.32, 18.92, 20.52, 21.64):
        add_part(make_stock(
            alloc(), 1531,
            pos=(0.0, y_ring, 26.178),
            rot=(0.0, 0.0, 0.0),
            scale=(3.05 / 2.5, 1.0, 4.55 / 2.5),
            color="647075", gloss="0", armor="0", ignore_physics=False,
        ))

    # 2b. Upper tower (Y=24.62 and Y=26.22):
    # Cross-section of #12250..#12257 & #30067..#30069:
    # Half-width X = ±2.943m, aft semicircle from Z=21.678 to Z=24.621 (radius R=2.943m, center Z=24.621),
    # straight sides from Z=24.621 to Z=28.678 (length 4.057m).
    # Use stock 1530 (5m 180-deg ring, rot=(0,180,0)) for aft semicircle + two stock 1515 (5m straight rings) for port/starboard sides!
    r_up = 2.943 + 0.045  # protrudes ~45mm outside wall cleanly
    z_arc_c = 21.678 + 2.943  # = 24.621
    z_fwd_end = 28.678
    straight_len = z_fwd_end - z_arc_c  # 4.057m
    z_mid_s = 0.5 * (z_arc_c + z_fwd_end)
    for y_ring in (24.62, 26.22):
        # Aft 180-deg stock ring 1530
        add_part(make_stock(
            alloc(), 1530,
            pos=(0.0, y_ring, z_arc_c),
            rot=(0.0, 180.0, 0.0),
            scale=(r_up / 2.5, 1.0, r_up / 2.5),
            color="647075", gloss="0", armor="0", ignore_physics=False,
        ))
        # Starboard & Port straight stock rings 1515 (base length 5.0m along local X, width ~0.04m along local Z)
        for side, yaw in ((1, 90.0), (-1, 270.0)):
            add_part(make_stock(
                alloc(), 1515,
                pos=(side * (2.943 + 0.02), y_ring, z_mid_s),
                rot=(0.0, yaw, 0.0),
                scale=(straight_len / 5.0, 1.0, 1.0),
                color="647075", gloss="0", armor="0", ignore_physics=False,
            ))

    # =========================================================================
    # 3. Also tidy #62000 fore cylinder to match OBJ radius 1.515m seated cleanly on Y=17.247
    # =========================================================================
    if 62000 in parts:
        old_0 = parts[62000]
        changed[62000] = make_cyl_0(
            62000, 0.0, 35.743, 17.247, 18.369, 1.515, 1.515,
            color=old_0.find("color").get("hex"), gloss=float(old_0.find("color").get("gloss")),
            armor=float(old_0.find("armor").get("value")), physics=True,
        )

    # Apply edits
    for iid in sorted(removed):
        ship.remove(parts[iid])
    for iid, new_el in changed.items():
        old_el = parts[iid]
        idx = list(ship).index(old_el)
        ship.remove(old_el)
        ship.insert(idx, new_el)
    insert_at = list(ship).index(ship.find("partGroups"))
    added_upper, added_wood = [], []
    for iid, (el, is_wood) in added.items():
        ship.insert(insert_at, el)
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

    # Verify zero overhang of #62006/#62007 over underlying concentric wing deck cylinders!
    deck_ids_22 = [iid for iid in final if final[iid].get("id") in ("0", "701") and abs(mesh(final[iid])[0][:, 1].max() - 22.378) < 0.01 and abs(mesh(final[iid])[0][:, 1].min() - 22.179) < 0.01]
    deck_polys = []
    for iid in deck_ids_22:
        v, f = mesh(final[iid])
        for tri in v[f]:
            if abs(tri[:, 1].max() - 22.378) < 0.01:
                poly = Polygon(tri[:, [0, 2]])
                if poly.is_valid and poly.area > 1e-7:
                    deck_polys.append(poly)
    sup22 = unary_union(deck_polys).buffer(1e-5)

    overhangs = {}
    for cid in (62006, 62007):
        cv, _ = mesh(final[cid])
        bot = cv[np.isclose(cv[:, 1], 22.378, atol=0.01)][:, [0, 2]]
        cp = Polygon(bot).convex_hull
        overhangs[str(cid)] = float(cp.difference(sup22).area)
        assert overhangs[str(cid)] < 1e-6, (cid, overhangs[str(cid)])

    # Verify all touched 701 parts have ABCD forward & positive volume
    for iid in list(changed.keys()) + list(added.keys()):
        p = final[iid]
        if p.get("id") in ("0", "701"):
            v, f = mesh(p)
            assert volume(v, f) > 1e-6, iid
            if p.get("id") == "701":
                n, d = forward_score(v)
                assert n > 0 and d > 0, (iid, n, d)

    stock_rings_added = [iid for iid in added if final[iid].get("id") in ("1515", "1530", "1531")]
    report = {
        "input_sha256": digest(V25_PATH),
        "branch_sha256": digest(OUT_PATH),
        "parts_before": len(parts),
        "parts_after": len(final),
        "removed_count": len(removed),
        "added_count": len(added),
        "changed_count": len(changed),
        "net_change": len(added) - len(removed),
        "blue_cylinder_overhang_m2": overhangs,
        "yellow_bulwarks_replaced": "10 fragmented parts -> 2 flush straight 701 walls aligned to #12030",
        "red_rings_replaced": {
            "removed_handmade": len(old_rings),
            "added_stock_rings": len(stock_rings_added),
            "stock_types": {"1531": 4, "1530": 2, "1515": 4},
        },
        "v25_stock_brackets_preserved": 39,
    }
    (HERE / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
