import json
from collections import defaultdict

import numpy as np
from shapely import Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree

from survey import HERE, flat_faces, normals, polygon_parts, read, record_mesh
from repair import color


def survey_mesh(parts):
    native = record_mesh(parts)
    cached = np.load(HERE.parent / "schlieffen_v36/upper_stock.npz")
    originals = {name: cached[name] for name in cached.files}
    for i, p in parts.items():
        kind = p.get("id")
        if i in native or kind not in ("789", "318", "797", "44", "1109") or kind not in originals:
            continue
        from repair import ng
        vec = lambda tag: np.array([float(p.find(tag).get(k)) for k in "xyz"])
        q = (originals[kind]*vec("scale")) @ ng.rotation(p.find("rotation")).T + vec("position")
        native[i] = q, q.min(axis=(0, 1)), q.max(axis=(0, 1))
    return native


def mesh_faces(parts, native):
    by_part = defaultdict(list)
    for i, (triangles, lo, hi) in native.items():
        p = parts[i]
        if np.prod([float(p.find("scale").get(k)) for k in "xyz"])<0:
            triangles = triangles[:, [0, 2, 1]]
        for t in flat_faces(triangles, ymin=2.9):
            q = Polygon(t[:, [0, 2]])
            if q.area > 1e-7:
                by_part[i].append((round(float(t[:, 1].mean()), 6), q))
    return by_part


def seatings(parts, native, decks):
    geometry, data = [], []
    for i, faces in mesh_faces(parts, native).items():
        for y, p in faces:
            geometry.append(p)
            data.append((i, y))
    tree = STRtree(geometry)
    rows = []
    for i in sorted(decks):
        if i not in native:
            continue
        t, lo, hi = native[i]
        thickness = hi[1]-lo[1]
        if thickness > .51 or thickness < .0005 or lo[1] < 3.05:
            continue
        polys = [Polygon(tri[:, [0, 2]]) for tri in t if max(abs(tri[:, 1]-lo[1])) < .0002]
        footprint = unary_union([p for p in polys if p.is_valid])
        if footprint.area < .035:
            continue
        layers = defaultdict(list)
        for idx in tree.query(footprint, predicate="intersects"):
            j, y = data[idx]
            if j == i or y < lo[1]-.35 or y > lo[1]+.035:
                continue
            layers[y].append((j, geometry[idx]))
        fixed = [(j, p) for y, faces in layers.items() if abs(y-lo[1]) < .0011 or lo[1]<y<=hi[1] for j,p in faces]
        floating = footprint.difference(unary_union([p for _,p in fixed]).buffer(.0004))
        if floating.area < .025:
            continue
        gaps = []
        for y, faces in sorted(layers.items(), reverse=True):
            if y >= lo[1]-.0011:continue
            supported = floating.intersection(unary_union([q for _,q in faces])).area
            if supported < .02:continue
            gaps.append({"base": y, "gap": float(lo[1]-y), "area": supported,
                         "ids": sorted({j for j, q in faces if floating.intersects(q)})})
        rows.append({
            "id": i, "base": float(lo[1]), "color": color(parts[i]), "bounds": footprint.bounds,
            "area": footprint.area, "without_direct_support_area": floating.area,
            "lower_levels": gaps,
        })
    return rows


def main():
    root, parts = read((HERE / "input_final_marked.na").read_bytes())
    groups = {g.get("hotkey"): set(map(int, g.get("ids").split(","))) for g in root.findall(".//partGroups/group")}
    native = survey_mesh(parts)
    possible = groups["4"] | {i for i in groups["0"] if parts[i].find("color").get("deckType") == "Wooden"}
    rows = seatings(parts, native, possible)
    (HERE/"Input_Floor_Seats.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    for r in sorted(rows, key=lambda r: r["without_direct_support_area"], reverse=True):
        if r["without_direct_support_area"] < .12:continue
        print(r["id"],r["color"],round(r["base"],4),round(r["area"],3),round(r["without_direct_support_area"],3),
              np.round(r["bounds"],2), [(round(x["gap"],4),round(x["area"],3), x["ids"][:6]) for x in r["lower_levels"][:3]])


if __name__ == "__main__":
    main()
