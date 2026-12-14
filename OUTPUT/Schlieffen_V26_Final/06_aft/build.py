"""Rebuild 06_aft on V25 baseline:
1. Fix Pic 4: remove 40 handmade stair treads/stringers (#42085..#42124) + 8 tilted 60-deg railings (#68000..#68003, #68010..#68013) -> install 4 native stock 3m staircases (part id 318) cleanly landing on deck/mid/upper platforms!
2. Fix aft guard overhang: widen underlying aft platform steel slabs (#42041, #42043, #42077, #42079, #42081) by ~21mm to flush-match the outer edge of aft guard walls (#42013..#42040) -> 0.000mm overhang!
3. Fix Pic 5: rebuild aft ventilation structure between Turrets 3 & 4 (replacing V25 #160001..#160081):
   - ALL structural parts have physics ENABLED (no erroneous ignorePhysics="true"!).
   - Close the missing central aft roof (Z=-70.2675..-64.3005, Y=8.688..8.7885) so the upper platform is continuous & complete.
   - Replace 40 fragmented 701 wing pieces with 2 rectangular spans + 2 smooth Type-0 semicircular wing cylinders (R=2.30m, center (±4.509, -68.320)).
   - Add complete deck supports/columns, OBJ top/side vent housings, perimeter stock railings (1293/1294), and 2 stock vertical ladders (794).
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
BASE_DIR = HERE.parent
ROOT = BASE_DIR.parents[1]
PRIOR_AFT = BASE_DIR.parent / "Schlieffen_V24_Repairs" / "06_aft"
sys.path[:0] = [
    str(Path.home() / ".codex/skills/navalart-native-shipwright/scripts"),
    str(ROOT / "work/工作07_5000"),
    str(PRIOR_AFT),
]
from native_geometry import F, fmt, make_round_hull, make_vertex_hull, mesh, volume
from orientation import forward_score, orient

V25_PATH = BASE_DIR / "Schlieffen_V25.na"
OUT_PATH = HERE / "branch.na"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_701(ident, verts, color="6B777B", gloss=5, armor=0, physics=True):
    v = np.asarray(verts, dtype=float)
    v = v[orient(v)]
    return make_vertex_hull(ident, v, color=color, gloss=gloss, armor=armor, physics=physics, decimals=7)


def make_cyl_0(ident, cx, cz, y0, y1, rx, color="6B777B", gloss=5, armor=0, physics=True):
    return make_round_hull(ident, [cx, y0, cz], rx, [cx, y1, cz], rx, color=color, gloss=gloss, armor=armor, physics=physics, decimals=7)


def make_stock(ident, kind, pos, rot, scale, color="6B777B", gloss="0", armor="0", ignore_physics=False):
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
    next_id = 260001

    def alloc():
        nonlocal next_id
        while next_id in parts or next_id in added:
            next_id += 1
        i = next_id
        next_id += 1
        return i

    def add_box(x0, x1, y0, y1, z0, z1, color="6B777B", physics=True):
        xa, xb = sorted([x0, x1])
        za, zb = sorted([z0, z1])
        q = [(xa, zb), (xb, zb), (xb, za), (xa, za)]
        iid = alloc()
        added[iid] = make_701(iid, extrude_quad_xz(q, y0, y1), color=color, gloss=5, armor=0, physics=physics)
        return iid

    def add_prism(lo_pts, hi_pts, color="6B777B", physics=True):
        lo, hi = np.asarray(lo_pts, dtype=float), np.asarray(hi_pts, dtype=float)
        v = [lo[0], lo[1], hi[0], hi[1], lo[3], lo[2], hi[3], hi[2]]
        iid = alloc()
        added[iid] = make_701(iid, v, color=color, gloss=5, armor=0, physics=physics)
        return iid

    # =========================================================================
    # 1. FIX PIC 4: REPLACE HANDMADE AFT STAIRS (#42085..#42124) & TILTED RAILINGS
    #    (#68000..#68003, #68010..#68013) WITH 4 NATIVE STOCK 3M STAIRCASES (ID 318)
    # =========================================================================
    old_stairs = list(range(42085, 42125)) + [68000, 68001, 68002, 68003, 68010, 68011, 68012, 68013]
    for i in old_stairs:
        if i in parts:
            removed.add(i)

    # Stock 318 (3m staircase): rises along local -Z (span ~1.86m), height 3.0m (with railing top 4.013m), width 0.684m
    # With rot=(0, 180, 0), it rises along +Z!
    # Lower flight: X=±4.502, Y=7.98 -> 10.381 (dy=2.401 -> sy=0.8003), Z=-33.88 -> -32.315 (dz=1.565 -> sz=0.8414)
    # Upper flight: X=±5.578, Y=10.381 -> 12.778 (dy=2.397 -> sy=0.7990), Z=-29.874 -> -28.311 (dz=1.563 -> sz=0.8403)
    for side in (-1, 1):
        added[alloc()] = make_stock(
            next_id - 1 if False else 0, 318,
            pos=(side * 4.502, 7.980, -33.880),
            rot=(0.0, 180.0, 0.0),
            scale=(0.95, 0.8003, 0.8414),
            color="6B777B", gloss="0", armor="0", ignore_physics=False,
        )
        added[alloc()] = make_stock(
            0, 318,
            pos=(side * 5.578, 10.381, -29.874),
            rot=(0.0, 180.0, 0.0),
            scale=(0.95, 0.7990, 0.8403),
            color="6B777B", gloss="0", armor="0", ignore_physics=False,
        )
    # Fix instanceIds on the 4 newly added 318 parts
    for iid, el in added.items():
        el.set("instanceId", str(iid))

    # =========================================================================
    # 2. FIX AFT GUARD WALL OVERHANG: Expand underlying steel slabs #42041, #42043,
    #    #42077, #42079, #42081 so their outer perimeter sits flush with guard outer edges (#42013..#42040)!
    # =========================================================================
    # Guard wall outer coordinates from V25 06_aft/build.py:
    # Aft section: Z=-34.455 (X=±3.744) -> Z=-32.3205 (X=±3.744) -> Z=-28.1265 (X=±5.097)
    # Fwd section: Z=-27.534 (X=±5.289) -> Z=-25.320 (X=±6.003) -> Z=-22.3185 (X=±6.003) -> Z=-20.319 (X=±4.500)
    slab_specs = {
        42041: [(-3.744, -32.3205), (3.744, -32.3205), (3.744, -34.455), (-3.744, -34.455)],
        42043: [(-5.097, -28.1265), (5.097, -28.1265), (3.744, -32.3205), (-3.744, -32.3205)],
        42077: [(-6.003, -25.320), (6.003, -25.320), (5.289, -27.534), (-5.289, -27.534)],
        42079: [(-6.003, -22.3185), (6.003, -22.3185), (6.003, -25.320), (-6.003, -25.320)],
        42081: [(-4.500, -20.319), (4.500, -20.319), (6.003, -22.3185), (-6.003, -22.3185)],
    }
    for sid, quad in slab_specs.items():
        old_s = parts[sid]
        changed[sid] = make_701(
            sid, extrude_quad_xz(quad, 12.578, 12.746),
            color=old_s.find("color").get("hex"), gloss=float(old_s.find("color").get("gloss")),
            armor=float(old_s.find("armor").get("value")), physics=True,
        )

    # =========================================================================
    # 3. FIX PIC 5: REBUILD COMPLETE AFT VENTILATION STRUCTURE (3/4 TURRETS)
    #    - Remove ALL 81 V25 ghost parts (160001..160081, all had ignorePhysics=true)
    #    - Enable physics on ALL structural parts
    #    - Close aft roof completely + smooth Type-0 D-shaped wing cylinders + full supports,
    #      OBJ top/side vent housings, perimeter railings (1293/1294), and vertical ladders (794)
    # =========================================================================
    for iid in range(160001, 160082):
        if iid in parts:
            removed.add(iid)

    da, db, dc = -69.318, -64.3005, -59.301
    # 3a. Main ventilation chamber (all physics=True!)
    add_box(-1.5075, 1.5075, 5.500, 5.7045, da, dc)  # floor seated on main deck Y=5.5
    for a, b in ((-1.5075, -1.407), (1.407, 1.5075)):
        add_box(a, b, 5.7045, 6.7515, db, dc)        # fore side wall below louvres
        add_box(a, b, 5.7045, 7.236, da, db)         # aft lower side wall
        add_prism(
            [[a, 7.236, db], [b, 7.236, db], [b, 7.236, da], [a, 7.236, da]],
            [[a, 8.688, db], [b, 8.688, db], [b, 8.688, -70.2675], [a, 8.688, -70.2675]],
        )  # aft flared upper side wall
    add_box(-1.407, 1.407, 5.7045, 6.7515, -59.4015, dc)    # fore end
    add_box(-1.407, 1.407, 5.7045, 8.688, -64.416, db)      # central bulkhead
    add_box(-1.407, 1.407, 5.7045, 7.236, da, -69.219)      # aft lower end
    add_prism(
        [[-1.407, 7.236, -69.219], [1.407, 7.236, -69.219], [1.407, 7.236, da], [-1.407, 7.236, da]],
        [[-1.407, 8.688, -70.1655], [1.407, 8.688, -70.1655], [1.407, 8.688, -70.2675], [-1.407, 8.688, -70.2675]],
    )  # aft sloped upper end

    # 3b. CLOSED CENTRAL AFT ROOF (Fixes the gaping open hole in Pic 5!)
    # Connects smoothly to fore vent_top_ledge (Z=-64.3005) and aft wall (-70.2675.. -70.620) and both side wings (X=±1.5075)
    add_box(-1.5075, 1.5075, 8.688, 8.7885, -70.620, db)

    # 3c. Fore louvre stack (closed chamber roof + 4 open blades + top ledge + 4 side stringers)
    add_box(-1.407, 1.407, 6.650, 6.7515, db, dc)
    def add_lip(lo_y, hi_y):
        add_prism(
            [[-1.692, lo_y, -59.115], [1.692, lo_y, -59.115], [1.692, lo_y, db], [-1.692, lo_y, db]],
            [[-1.5075, hi_y, dc], [1.5075, hi_y, dc], [1.5075, hi_y, db], [-1.5075, hi_y, db]],
        )
    for lo_y, hi_y in ((6.940, 7.141), (7.351, 7.552), (7.763, 7.964), (8.175, 8.376)):
        add_lip(lo_y, hi_y)
    add_lip(8.5875, 8.7885)  # top ledge flush with central roof at Y=8.7885!

    # 4 vertical side stringers connecting the louvres to main deck
    for side in (-1, 1):
        add_box(side * 1.5075, side * 1.585, 5.500, 8.688, -64.08, -63.96)
        add_box(side * 1.5075, side * 1.585, 5.500, 8.688, -61.85, -61.73)

    # 3d. D-SHAPED SMOOTH WING PLATFORMS (Replaces 40 fragmented 701 pieces with 6 clean parts!)
    # Exact OBJ outline: straight span X=±1.5075 -> ±4.509, Z=-70.620..-66.0195 (width 4.6005m)
    # Semicircular outboard cap: center (±4.509, -68.31975), radius R = 2.30025m (reaches X=±6.809)
    cz_wing = -68.31975
    r_wing = 2.30025
    for side in (-1, 1):
        # Straight deck section (top slab Y=8.688..8.7885 + rolled skirt lip Y=8.5875..8.688)
        add_box(side * 1.5075, side * 4.509, 8.688, 8.7885, -70.620, -66.0195)
        add_box(side * 1.5075, side * 4.509, 8.5875, 8.688, -66.080, -66.0195)
        add_box(side * 1.5075, side * 4.509, 8.5875, 8.688, -70.620, -70.560)
        # Smooth single Type-0 semicircular end cylinder (Y=8.688..8.7885, R=2.30025m) + lower rim cylinder
        iid_c = alloc()
        added[iid_c] = make_cyl_0(iid_c, side * 4.509, cz_wing, 8.688, 8.7885, r_wing, color="6B777B", gloss=5, armor=0, physics=True)
        iid_r = alloc()
        added[iid_r] = make_cyl_0(iid_r, side * 4.509, cz_wing, 8.5875, 8.688, r_wing - 0.01, color="6B777B", gloss=5, armor=0, physics=True)

        # Complete wing deck support pillars & diagonal braces seated firmly on main deck Y=5.5
        # Main vertical pillar under center of wing lobe + aft/fore diagonal knee brackets to central chamber wall
        iid_p = alloc()
        added[iid_p] = make_cyl_0(iid_p, side * 4.85, cz_wing, 5.500, 8.600, 0.16, color="6B777B", gloss=5, armor=0, physics=True)
        # Two diagonal box struts bracing wing underside back into central aft chamber wall (X=±1.5075)
        for z_br in (-69.65, -66.98):
            add_prism(
                [[side * 1.48, 6.20, z_br + 0.10], [side * 1.78, 6.20, z_br + 0.10],
                 [side * 1.78, 6.20, z_br - 0.10], [side * 1.48, 6.20, z_br - 0.10]],
                [[side * 4.40, 8.688, z_br + 0.10], [side * 4.70, 8.688, z_br + 0.10],
                 [side * 4.70, 8.688, z_br - 0.10], [side * 4.40, 8.688, z_br - 0.10]],
            )

    # 3e. OBJ-derived upper platform & side deck ventilation boxes + vertical ladders + perimeter railings
    # Top centerline circular hatch/housing (OBJ gm535_221: X∈[-0.8, 0.8], Z∈[-61.53, -59.93], Y=8.79..9.59)
    iid_h = alloc()
    added[iid_h] = make_cyl_0(iid_h, 0.0, -60.73, 8.788, 9.58, 0.78, color="6B777B", gloss=5, armor=0, physics=True)
    # Top platform paired vent trunks (OBJ gm700_234/235, 237/238, 241/244)
    for (x0, x1, z0, z1) in (
        (0.37, 1.47, -70.24, -69.46), (-1.47, -0.37, -70.24, -69.46),
        (0.25, 1.35, -64.72, -63.94), (-1.35, -0.25, -64.72, -63.94),
        (1.79, 2.89, -70.54, -69.76), (-2.89, -1.79, -70.54, -69.76),
    ):
        add_box(x0, x1, 8.788, 9.380, z0, z1)
    # Main deck flanking intake boxes (OBJ gm012_163/164 & gm536_223/225/226)
    for side in (-1, 1):
        add_box(side * 1.56, side * 3.03, 5.500, 7.250, -64.17, -62.46)
        add_box(side * 1.88, side * 3.49, 5.500, 6.860, -69.26, -67.66)
    add_box(-0.80, 0.80, 5.500, 6.880, -59.03, -57.44)

    # Stock 3m vertical ladders (794) on port & starboard fore chamber side reaching Y=8.79 platform
    for side, yaw in ((1, 90.0), (-1, 270.0)):
        lid = alloc()
        added[lid] = make_stock(
            lid, 794,
            pos=(side * 1.56, 5.500, -65.25),
            rot=(0.0, yaw, 0.0),
            scale=(1.0, 3.29 / 3.015, 1.0),
            color="5E6B6F", gloss="0", armor="0", ignore_physics=False,
        )

    # Stock perimeter railings (1294 4m / 1293 2m) along fore/aft edges of upper high platform (Y=8.7885)
    # Fore straight edge of wings (Z=-66.05) & aft straight edge (Z=-70.58)
    for z_rail, yaw in ((-66.05, 90.0), (-70.58, 270.0)):
        for side in (-1, 1):
            rid = alloc()
            added[rid] = make_stock(
                rid, 1293,
                pos=(side * 3.05, 8.7885, z_rail),
                rot=(0.0, yaw, 0.0),
                scale=(1.0, 0.85, 1.45),
                color="34383B", gloss="0", armor="0", ignore_physics=False,
            )
    # Fore chamber top edge railing (Z=-59.35)
    rid = alloc()
    added[rid] = make_stock(rid, 1293, pos=(0.0, 8.7885, -59.35), rot=(0.0, 90.0, 0.0), scale=(1.0, 0.85, 1.45), color="34383B", gloss="0", armor="0", ignore_physics=False)

    # 3f. Two transverse round ducts & 6 seats (all physics=True, matching V25 OBJ positions)
    # Read exact duct geometry from V25 #160068..#160081 so positions match OBJ to 1e-7m, just fixing ignorePhysics!
    for iid in range(160068, 160082):
        if iid in parts:
            el = deepcopy(parts[iid])
            nid = alloc()
            el.set("instanceId", str(nid))
            el.attrib.pop("ignorePhysics", None)  # restore physics ON!
            added[nid] = el

    # Apply edits to XML
    for iid in sorted(removed):
        ship.remove(parts[iid])
    for iid, new_el in changed.items():
        old_el = parts[iid]
        idx = list(ship).index(old_el)
        ship.remove(old_el)
        ship.insert(idx, new_el)
    insert_at = list(ship).index(ship.find("partGroups"))
    for iid, new_el in added.items():
        ship.insert(insert_at, new_el)
        insert_at += 1

    for g in ship.findall("partGroups/group"):
        ids = [int(x) for x in g.get("ids").split(",") if x and int(x) not in removed]
        if g.get("hotkey") == "0":
            ids.extend(added.keys())
        g.set("ids", ",".join(map(str, ids)))

    ET.indent(tree, space="  ")
    tree.write(OUT_PATH, encoding="utf-8", xml_declaration=True)

    # Readback audit
    t_out = ET.parse(OUT_PATH)
    final = {int(p.get("instanceId")): p for p in t_out.find("ship").findall("part")}

    # 1. Verify ZERO overhang of aft guard walls (42013..42040) over underlying deck slabs!
    aft_deck_polys = []
    for iid, p in final.items():
        if p.get("id") == "701" and not (42013 <= iid <= 42040):
            v, f = mesh(p)
            if v[:, 2].min() < -19 and v[:, 2].max() > -36 and 12.4 < v[:, 1].max() < 12.85:
                for tri in v[f]:
                    if abs(tri[:, 1].max() - 12.746) < 0.05 or abs(tri[:, 1].max() - 12.778) < 0.05:
                        poly = Polygon(tri[:, [0, 2]])
                        if poly.is_valid and poly.area > 1e-6:
                            aft_deck_polys.append(poly)
    aft_deck = unary_union(aft_deck_polys).buffer(1e-5)
    max_guard_overhang = 0.0
    for gid in range(42013, 42041, 2):
        gv, _ = mesh(final[gid])
        bot = gv[np.isclose(gv[:, 1], 12.578, atol=0.01)][:, [0, 2]]
        for pt in bot:
            max_guard_overhang = max(max_guard_overhang, float(Point(pt).distance(aft_deck)))
    assert max_guard_overhang < 0.001, f"Aft guard still overhangs: {max_guard_overhang}"

    # 2. Verify all newly added 701/0 parts have positive volume, ABCD forward, and physics ON!
    phys_disabled = 0
    for iid in list(changed.keys()) + list(added.keys()):
        p = final[iid]
        if p.get("ignorePhysics") == "true":
            phys_disabled += 1
        if p.get("id") in ("0", "701"):
            v, f = mesh(p)
            assert volume(v, f) > 1e-6, iid
            if p.get("id") == "701":
                n, d = forward_score(v)
                assert n > 0 and d > 0, (iid, n, d)
    assert phys_disabled == 0, f"Found {phys_disabled} structural parts with ignorePhysics=true!"

    report = {
        "input_sha256": digest(V25_PATH),
        "branch_sha256": digest(OUT_PATH),
        "parts_before": len(parts),
        "parts_after": len(final),
        "removed_count": len(removed),
        "added_count": len(added),
        "changed_count": len(changed),
        "net_change": len(added) - len(removed),
        "max_aft_guard_overhang_m": max_guard_overhang,
        "structural_parts_with_ignorePhysics_true": phys_disabled,
        "aft_stairs_replaced": {"removed_handmade_and_tilted_railings": len(old_stairs), "added_stock_318": 4},
        "aft_vent_complete": "Closed central roof, smooth Type-0 semicircular wings, pillars/braces, OBJ housings, stock 794 ladders & 1293 railings, all physics enabled",
    }
    (HERE / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
