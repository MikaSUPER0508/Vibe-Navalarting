"""Rebuild the deck seams and the solid bulwarks of Schlieffen's main bridge."""
import numpy as np
from shapely import from_wkt, set_precision
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from geometry import HERE, components, deck_polygons, document, ng
from study import FORWARD, FORWARD_ALLOY


# Source OBJ sections at the straight wall and the top of the outward flare.
# Each row is an outer X/Z corner followed by its corresponding inner corner.
WALL_LINE = np.array([
    [[0.0000, 19.7940], [0.0000, 19.8150]],
    [[1.2165, 19.8375], [1.2150, 19.8570]],
    [[2.5575, 20.0010], [2.5545, 20.0205]],
    [[3.6600, 20.2215], [3.6525, 20.2410]],
    [[3.9390, 20.3685], [3.9240, 20.3835]],
    [[4.0920, 20.6445], [4.0725, 20.6505]],
    [[4.6965, 23.3505], [4.6800, 23.3685]],
    [[4.7775, 23.3655], [4.7715, 23.3850]],
    [[5.0025, 23.4585], [4.9860, 23.4735]],
    [[5.0955, 23.6835], [5.0730, 23.6835]],
    [[5.0025, 23.9070], [4.9860, 23.8920]],
    [[4.7775, 24.0000], [4.7580, 23.9865]],
    [[4.6830, 26.9325], [4.6635, 26.9295]],
    [[4.6065, 27.2130], [4.5885, 27.2025]],
    [[4.4085, 27.4275], [4.3965, 27.4125]],
    [[0.8310, 29.8095], [0.8370, 29.7810]],
])
FLARE_LINE = np.array([
    [[0.0000, 19.5780], [0.0000, 19.5975]],
    [[1.2705, 19.6230], [1.2690, 19.6425]],
    [[2.6685, 19.7925], [2.6655, 19.8135]],
    [[3.8190, 20.0235], [3.8115, 20.0430]],
    [[4.1085, 20.1765], [4.0935, 20.1930]],
    [[4.2690, 20.4645], [4.2495, 20.4720]],
    [[4.8735, 23.1720], [4.8570, 23.1900]],
    [[4.9635, 23.2110], [4.9575, 23.2320]],
    [[5.2185, 23.3745], [5.2020, 23.3910]],
    [[5.3160, 23.6835], [5.2935, 23.6835]],
    [[5.2185, 24.0045], [5.2020, 23.9880]],
    [[4.9770, 24.2040], [4.9560, 24.1905]],
    [[4.8870, 27.0240], [4.8660, 27.0210]],
    [[4.8060, 27.3180], [4.7880, 27.3075]],
    [[4.6005, 27.5415], [4.5870, 27.5250]],
    [[0.9450, 29.9745], [0.9510, 29.9460]],
])


def shape_at(triangles, y, bounds, tolerance=.003):
    shape = deck_polygons(triangles, y, tolerance).intersection(bounds)
    return set_precision(shape, .00001)


def footprint(b, ids, y):
    return set_precision(deck_polygons(np.concatenate([b.geo[i] for i in ids]),
                                       y, .0001), .00001)


def wall_hex(b, base, top, y0, y1, template, role):
    ordered = [[x,y,z] for i in (1,0) for row,y in ((base,y0),(top,y1))
               for x,z in row[i]]
    return b.hex(np.array(ordered), template=template, role=role)


def write_slab(b, report, key, shape, y0, y1, template, wood=False):
    shape = set_precision(shape, .00001)
    role = key + ("_wood" if wood else "_steel")
    # Separate the structural and cosmetic layers geometrically.  Both are
    # emitted from the same footprint before the veneer is inset anywhere.
    ids = b.slab(shape, y0, y1, role=role, template=template)
    report["slabs"][role] = {
        "ids": ids,
        "upper_y": y1,
        "plan": shape.wkt,
        "area_m2": shape.area,
        "wood": wood,
    }
    return ids


def lower_bridge_wall(b):
    # At 21.1785 m the OBJ has two short walls beside the stairs, two
    # longer forward sloping walls, and a transverse wall. The two
    # raised lookout platforms occupy the openings between those walls.
    short = np.array([[[2.2965,21.1695],[2.2860,21.1890]],
                      [[3.2385,22.5540],[3.2220,22.5645]]])
    long = np.array([[[3.9750,24.3375],[3.9555,24.3420]],
                     [[4.1340,25.2465],[4.1145,25.2480]],
                     [[4.2000,26.1780],[4.1790,26.1585]]])
    walls = []
    for side in (-1,1):
        flip = [side,1]
        walls.extend((short*flip, long[:2]*flip, long[1:]*flip))
    walls.append(np.stack([long[-1]*[-1,1],long[-1]]))
    ids, plans = [], []
    for plan in walls:
        ids.append(wall_hex(b, plan, plan, 19.779, 21.1785, 62031,
                            "bridge_lower_OBJ_bulwark"))
        plans.append(Polygon(plan[[0,0,1,1],[0,1,1,0]]))
    return ids, unary_union(plans)


def stairs_and_wings(b, report, source):
    lower = next(c for c in components(source)
                 if abs(c[:,:,1].min() - 19.779) < .0001
                 and abs(c[:,:,1].max() - 21.1785) < .0001)
    deck = shape_at(lower, 19.9785, box(-4.3,18.6,4.3,26.2))
    keepouts = [box(1.26,18.6,2.32,20.88), box(-2.32,18.6,-1.26,20.88)]
    walls, wall_plan = lower_bridge_wall(b)
    deck = deck.difference(unary_union(keepouts))
    core = set_precision(deck.difference(wall_plan), .0001)
    # The source has a few 19 mm zigzags where wall faces meet the deck.
    # Dissolve the narrow wedges already occupied by the joined wall bases.
    core = core.simplify(.001, preserve_topology=True)
    write_slab(b, report, "bridge_19", core, 19.779, 19.978, 270074)
    veneer = core.buffer(-.045, join_style="mitre").simplify(.001, preserve_topology=True)
    write_slab(b, report, "bridge_19", veneer, 19.978, 20.006, 270089, wood=True)
    b.remove(range(270072,270096))
    report["lower_walls"] = walls
    report["stairs_keepout_xz"] = [p.bounds for p in keepouts]

    for side, bounds in [("port",box(-5,22,-3.1,24.4)),
                         ("starboard",box(3.1,22,5,24.4))]:
        wing = shape_at(source, 20.729, bounds)
        write_slab(b, report, f"bridge_20_{side}", wing, 20.588, 20.729, 10063)
        wood = wing.buffer(-.058, join_style="mitre")
        write_slab(b, report, f"bridge_20_{side}", wood, 20.729, 20.757, 62200, wood=True)
    b.remove([*range(10059,10067),62188,62189,62191,62193,62197,62198,62200,62202])


def midlevels(b, report, source):
    # Keep the matched Type 0 round wing bodies and lower disks. Fit a
    # single intervening steel footprint to them, then cut the veneer
    # against the same disks so it cannot travel through their faces.
    disks = footprint(b, [240003,240004], 22.378)
    deck22 = shape_at(source, 22.3785, box(-7,20.6,7,32.2))
    steel22 = deck22.difference(disks)
    write_slab(b, report, "bridge_22", steel22, 22.179, 22.378, 12020)
    wood22 = deck22.union(disks).buffer(-.055, join_style="mitre")
    wood22 = wood22.difference(disks).buffer(0).simplify(.0004, preserve_topology=True)
    write_slab(b, report, "bridge_22", wood22, 22.378, 22.406, 62213, wood=True)
    b.remove([12020,12021,12030,62008,62009,62010,240001,62203,62204,240002,62213])
    report["retained_wing_disks"] = [240003,240004]

    front24 = shape_at(source, 24.7785, box(-3.3,28.6785,3.3,33.01))
    z_joint = front24.bounds[1]
    joint_x = max(abs(x) for x,z in front24.exterior.coords if abs(z-z_joint) < 1e-6)
    v = ng.mesh(b.parts[12243])[0].copy()
    edge = v[:,2] >= (v[:,2].max() - 1e-6)
    v[edge,2] = z_joint
    v[edge,0] = np.sign(v[edge,0]) * joint_x
    b.hex(v, iid=12243, role="bridge_24_aft_joint")
    write_slab(b, report, "bridge_24_fore", front24, 24.573, 24.778, 12245)
    b.remove([*range(12244,12248),230009,62218])
    report["mid_fore_joint"] = [12243, z_joint, joint_x]


def upper_bulwark(b, report):
    # The forward ends of the open wall track meet the existing 0 nose
    # cylinder. At the aft center the two wall halves share the OBJ point.
    outer_walls, flares, seams = [], [], []
    straight_floor_y, straight_top_y, lip_y = 27.579, 28.989, 29.1945
    for side in (-1,1):
        right = WALL_LINE * [side,1]
        lip = FLARE_LINE * [side,1]
        last = None
        for index in range(len(right)-1):
            base, top = right[index:index+2], lip[index:index+2]
            straight = wall_hex(b, base, base, straight_floor_y, straight_top_y,
                                62031, "bridge_27_OBJ_bulwark")
            flare = wall_hex(b, base, top, straight_top_y, lip_y,
                             62032, "bridge_27_OBJ_flare")
            outer_walls.append(straight)
            flares.append(flare)
            seam = [[x,straight_top_y,z] for x,z in base.reshape((-1,2))]
            seams.append([straight,flare,seam])
            if last:
                base_seam = [[x,y,z] for x,z in base[0]
                             for y in (straight_floor_y,straight_top_y)]
                cap_seam = [[x,straight_top_y,z] for x,z in base[0]]
                cap_seam += [[x,lip_y,z] for x,z in top[0]]
                seams.extend([[last[0],straight,base_seam],[last[1],flare,cap_seam]])
            last = straight, flare

    right = WALL_LINE[:,1]
    interior = Polygon(np.vstack((right, right[:0:-1]*[-1,1])))
    write_slab(b, report, "bridge_27", interior, straight_floor_y, 27.778, 12336)
    write_slab(b, report, "bridge_27", interior, 27.778, 27.806, 62235, wood=True)
    b.remove([*range(62015,62061),*range(12335,12347),*range(62234,62246)])
    report["main_walls"] = outer_walls
    report["main_flares"] = flares
    report["main_corner_seams"] = seams
    report["ring_interior"] = interior.wkt


def apply(b):
    report = {"slabs": {}}
    source = b.src[FORWARD,FORWARD_ALLOY]
    stairs_and_wings(b, report, source)
    midlevels(b, report, source)
    upper_bulwark(b, report)
    b.record["bridge"] = report


def verify(path, record):
    """Measure the joined surfaces in world coordinates after XML readback."""
    _,_,parts,_ = document(path)

    def verts(ident):
        return ng.mesh(parts[ident])[0]

    report = record["bridge"]
    max_corner_m = 0.0
    for a,b,points in report["main_corner_seams"]:
        pts = np.asarray(points)
        va,vb = verts(a),verts(b)
        ca = va[np.linalg.norm(va[None] - pts[:,None],axis=2).argmin(axis=1)]
        cb = vb[np.linalg.norm(vb[None] - pts[:,None],axis=2).argmin(axis=1)]
        max_corner_m = max(max_corner_m,float(np.linalg.norm(ca-cb,axis=1).max()))
    assert max_corner_m <= .001, max_corner_m

    measurements = {}
    for key,item in report["slabs"].items():
        faces = np.concatenate([verts(ident)[ng.F] for ident in item["ids"]])
        actual = deck_polygons(faces, item["upper_y"], .00002)
        target = from_wkt(item["plan"])
        # Close only join rounding smaller than two XML coordinate units.
        # Unsealed internal boundaries distort polygon Hausdorff distance.
        outline = actual.buffer(.00002, join_style="mitre").buffer(-.00002, join_style="mitre")
        assert outline.hausdorff_distance(target) <= .001, key
        assert target.difference(actual.buffer(.001)).is_empty, key
        assert actual.difference(target.buffer(.001)).is_empty, key
        measurements[key] = {
            "m2": actual.area,
            "outline_error_m": outline.hausdorff_distance(target),
            "overlap_m2": max(0, sum(deck_polygons(verts(ident)[ng.F],item["upper_y"],
                                                      .00002).area for ident in item["ids"])
                                - actual.area),
        }
        if item["wood"]:
            assert all(parts[ident].get("ignorePhysics") == "true" for ident in item["ids"])
    interior = from_wkt(report["ring_interior"])
    wood27 = report["slabs"]["bridge_27_wood"]
    veneer = deck_polygons(np.concatenate([verts(ident)[ng.F] for ident in wood27["ids"]]),27.806,.00002)
    outside = veneer.difference(interior.buffer(.001)).area
    assert outside < 1e-8
    steel19 = report["slabs"]["bridge_19_steel"]
    floor19 = deck_polygons(np.concatenate([verts(ident)[ng.F] for ident in steel19["ids"]]),19.978,.00002)
    assert not any(floor19.intersection(box(*bounds).buffer(-.001)).area > .000001
                   for bounds in report["stairs_keepout_xz"])
    return {"bulwark_shared_corners_max_m": max_corner_m,
            "wood_outside_upper_ring_m2": outside, "slabs": measurements}


if __name__ == "__main__":
    import json
    from builder import Builder

    builder = Builder()
    apply(builder)
    trial = HERE/"bridge_trial.na"
    builder.tree.write(trial, encoding="utf-8", xml_declaration=True)
    (HERE/"bridge_verification.json").write_text(
        json.dumps(verify(trial, builder.record), indent=2), "utf-8")
