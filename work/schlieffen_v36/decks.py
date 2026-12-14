import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

import numpy as np
from shapely import LineString, Polygon, make_valid, set_precision
from shapely.ops import polygonize, unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "schlieffen_v33_red_seams"))
from repair import BLOCK, GROUP, ID, check_forward, color, hash_bytes, ng, read

INPUT = HERE / "input.na"
PRIOR = HERE.parent / "schlieffen_v35/Schlieffen_V35.na"
OUTPUT = HERE / "Schlieffen_V36.na"
THICKNESS = .01
GRID = .00005


def record_mesh(parts):
    geometry = {}
    for i, p in parts.items():
        result = ng.mesh(p)
        if result is not None:
            v, f = result
            geometry[i] = (v[f], v.min(axis=0), v.max(axis=0))
    return geometry


def polygon_parts(geometry):
    if geometry.geom_type == "Polygon":
        if not geometry.is_empty:
            yield geometry
    elif hasattr(geometry, "geoms"):
        for child in geometry.geoms:
            yield from polygon_parts(child)


def top_footprint(mesh):
    triangles, _, hi = mesh
    faces = triangles[np.abs(triangles[:, :, 1] - hi[1]).max(axis=1) <= .0021]
    polys = [Polygon(t[:, [0, 2]]) for t in faces]
    return set_precision(unary_union([p for p in polys if p.is_valid]), GRID)


def cut(triangles, y):
    ydelta = triangles[:, :, 1] - y
    crossing = triangles[(ydelta.min(axis=1) < 0.) & (ydelta.max(axis=1) > 0.)]
    lines = []
    for tri in crossing:
        hits = []
        for a, b in zip(tri, np.roll(tri, -1, axis=0)):
            if (a[1] > y) != (b[1] > y):
                u = (y - a[1]) / (b[1] - a[1])
                hits.append((a + u * (b-a))[[0, 2]])
        if len(hits) == 2:
            edge = set_precision(LineString(hits), GRID)
            if edge.length:
                lines.append(edge)
    return unary_union(list(polygonize(unary_union(lines))))


def clear_floor(meshes, ids, base):
    whole = unary_union([top_footprint(meshes[i]) for i in ids])
    # Heal end-plane rounding at shared stations and retain the
    # measured perimeter.
    whole = set_precision(whole.buffer(.0001, join_style="mitre").buffer(-.0001, join_style="mitre"), GRID)
    whole = whole.simplify(.00035, preserve_topology=True)
    assert len(list(polygon_parts(whole))) == 1
    _, z0, _, z1 = whole.bounds
    walls = []
    for t, lo, hi in meshes.values():
        if (lo[2] >= z1 or hi[2] <= z0 or lo[0] > -1.4 or hi[0] < 1.4
                or lo[1] > base+.003 or hi[1] < base + .30):
            continue
        # Trim building volume present at both slab faces. A flaring
        # wall can overlap the floor slightly at the bottom.
        bottom = cut(t, max(base+.000013, lo[1]+.000013))
        top = cut(t, base+THICKNESS-.000013)
        if not bottom.is_empty and not top.is_empty:
            walls.append(bottom.intersection(top))
    solid = unary_union(walls).buffer(.00012, join_style="mitre").buffer(-.00012, join_style="mitre")
    visible = make_valid(whole.difference(solid)).simplify(.00030, preserve_topology=True)
    return whole, set_precision(visible, 0.)


def sections_at(poly, z):
    x0, _, x1, _ = poly.bounds
    hit = poly.intersection(LineString([(x0-1, z), (x1+1, z)]))
    lines = [hit] if hit.geom_type == "LineString" else list(getattr(hit, "geoms", []))
    return np.array(sorted((line.bounds[0], line.bounds[2]) for line in lines if line.length > 1e-9))


def section_prism(z0, z1, x0, x1, y):
    def rectangle(z, x):
        left, right = x
        if right-left < .00015:
            # Leave a finite ABCD face at a tip by extending the inside
            # edge into the adjoining structure by a fraction of a millimetre.
            if abs(left) < abs(right):
                left = right-.00015
            else:
                right = left+.00015
        return [[left, y, z], [right, y, z], [left, y+THICKNESS, z], [right, y+THICKNESS, z]]
    return np.array(rectangle(z1, x1) + rectangle(z0, x0))


def construct(geometry, y):
    floors = []
    for poly in polygon_parts(geometry):
        if poly.area < .00001:
            continue
        stations = sorted({round(v[1], 7) for path in (poly.exterior, *poly.interiors) for v in path.coords})
        for z0, z1 in zip(stations, stations[1:]):
            span = z1-z0
            if span < .00006:
                continue
            l = sections_at(poly, z0 + span*.25)
            r = sections_at(poly, z0 + span*.75)
            assert l.shape == r.shape, (z0, z1, l, r)
            for aft, fore in zip(1.5*l-.5*r, 1.5*r-.5*l, strict=True):
                floors.append(section_prism(z0, z1, aft, fore, y))
    return floors


def write(raw, parts, prior, palettes, uploads):
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    marks = set().union(*palettes.values())
    changed_colors = {i: color(prior[i]) for i in marks}
    add = []
    assigned = defaultdict(list)
    number = max(parts) + 1
    for key, groups, paint, _, _, floors in uploads:
        for v in floors:
            p = ng.make_vertex_hull(number, v, color=paint, gloss=0, armor=0, physics=False, decimals=8)
            p.text = "\n      "
            for child in p:
                child.tail = "\n    " if child is p[-1] else "\n      "
            add.append(b"    " + ET.tostring(p, encoding="utf-8").replace(b"\n", newline))
            assigned[key].append(number)
            for group in groups:
                assigned[group].append(number)
            number += 1

    def recolor(match):
        i = int(ID.search(match[0])[1])
        raw_block = match[0]
        if i in changed_colors:
            paint = color(parts[i]).encode()
            return raw_block.replace(b'hex="' + paint + b'"', b'hex="' + changed_colors[i].encode() + b'"', 1)
        return raw_block

    base = BLOCK.sub(recolor, raw)
    grouped = base.find(b"    <partGroups")
    assert grouped != -1
    base = base[:grouped] + newline.join(add) + newline + base[grouped:]

    def add_groups(match):
        hotkey = re.search(rb'\bhotkey="(\d+)"', match[1])
        if hotkey and (items := assigned.get(hotkey[1].decode())):
            return match[1] + match[2] + b"," + b",".join(str(i).encode() for i in items) + match[3]
        return match[0]

    return GROUP.sub(add_groups, base), assigned, changed_colors


def check(raw, saved, catalogs, uploads, assigned, recolored):
    original, final = ({int(ID.search(m[0])[1]): m[0] for m in BLOCK.finditer(data)}
                       for data in (raw, saved))
    root, parts = read(saved)
    assert all(original[i] == final[i] for i in original.keys() - recolored.keys())
    assert len(parts) == len(original) + sum(len(assigned[k]) for k, *_ in uploads)
    bins = {g.get("hotkey"): set(map(int, g.get("ids").split(","))) for g in root.findall(".//partGroups/group")}
    audited = 0
    for i, p in parts.items():
        if p.get("id") == "701":
            check_forward(i, *ng.mesh(p))
            audited += 1

    checked = {}
    for key, groups, paint, whole, planned, _ in uploads:
        ids = assigned[key]
        parts_here = [parts[i] for i in ids]
        heights = [ng.mesh(p)[0][:, 1] for p in parts_here]
        assert all(set(ids) <= bins[group] for group in groups)
        assert all(p.get("ignorePhysics") == "true" and color(p) == paint for p in parts_here)
        assert max(abs(np.ptp(v) - THICKNESS) for v in heights) < 1e-7
        assert max(v.max() for v in heights) - min(v.max() for v in heights) < 1e-7
        shapes = [top_footprint(m) for m in record_mesh({i: parts[i] for i in ids}).values()]
        actual = unary_union(shapes)
        excess = actual.difference(whole.buffer(.001)).area
        uncovered = planned.difference(actual.buffer(.001)).area
        assert excess < 1e-7 and uncovered < 1e-7, (key, excess, uncovered)
        assert sum(poly.area for poly in shapes) - actual.area < 1e-7
        checked[key] = {
            "parts": len(ids), "instances": ids, "hex": paint,
            "top_y_m": float(heights[0].max()), "thickness_m": float(np.ptp(heights[0])),
            "outer_contour_plan_error_mm": 1000 * planned.hausdorff_distance(actual),
            "planned_area_m2": planned.area, "actual_area_m2": actual.area,
        }
        assert checked[key]["outer_contour_plan_error_mm"] < 1
    return {
        "input_sha256": hash_bytes(raw), "sha256": hash_bytes(saved), "parts": len(parts),
        "source_marks": {name: sorted(ids) for name, ids in catalogs.items()},
        "decks": checked, "audited_701": audited,
    }


def main():
    raw = INPUT.read_bytes()
    _, parts = read(raw)
    _, prior = read(PRIOR.read_bytes())
    red = {i for i, p in parts.items() if color(p) == "FF0000"}
    green = {i for i, p in parts.items() if color(p) == "00FF00"}
    assert len(red) == 33 and green == {11951, 11952, 230005, 230007}
    meshes = record_mesh(parts)
    fore = {i for i in red if meshes[i][1][2] > 0.}
    plan = [
        ("casemate_forward", ("4",), "4B4B4B", fore, 5.5),
        ("casemate_aft", ("4",), "4B4B4B", red-fore, 3.0775),
        ("superstructure_floor", ("4", "0"), "727D81", green, 10.378),
    ]
    uploads = []
    for key, groups, paint, ids, y in plan:
        whole, visible = clear_floor(meshes, ids, y)
        floors = construct(visible, y)
        assert floors, key
        uploads.append((key, groups, paint, whole, visible, floors))
    marks = {"red": red, "green": green}
    candidate, assigned, recolored = write(raw, parts, prior, marks, uploads)
    OUTPUT.write_bytes(candidate)
    result = check(raw, OUTPUT.read_bytes(), marks, uploads, assigned, recolored)
    (HERE / "Deck_Verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
