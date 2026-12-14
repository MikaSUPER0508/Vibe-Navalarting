import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from shapely import Polygon, make_valid, set_precision
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "schlieffen_v36"))
from decks import record_mesh, polygon_parts
from repair import OBJ, color, hash_bytes, read

INPUT = HERE / "input.na"
GRID = .0001


def source_hull():
    cache = HERE / "source_surfaces.npz"
    if cache.exists():
        return dict(np.load(cache))
    vertices, members = [], defaultdict(list)
    obj, mtl = "", ""
    with OBJ.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if line.startswith("v "):
                vertices.append(tuple(map(float, line.split()[1:4])))
            elif line.startswith("o "):
                obj = line.split()[1]
            elif line.startswith("usemtl "):
                mtl = line.split()[1]
            elif line.startswith("f ") and obj.startswith("gsb038_schlieffen_1944_"):
                indices = [int(x.split("/")[0]) for x in line.split()[1:]]
                indices = [i-1 if i>0 else len(vertices)+i for i in indices]
                members[obj+"__"+mtl].extend((indices[0], a, b) for a, b in zip(indices[1:], indices[2:]))
    points = np.array(vertices)*15.
    source = {key: points[faces] for key, faces in members.items()}
    np.savez_compressed(cache, **source)
    return source


def normals(triangles):
    return np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])


def poly(triangles):
    return make_valid(unary_union([Polygon(q[:, [0, 2]]) for q in triangles]))


def flat_faces(triangles, ymin=5.4, max_pitch=.015):
    n = normals(triangles)
    tilt = np.linalg.norm(n[:, [0, 2]], axis=1)
    return triangles[(n[:, 1] > 2.e-5) & (tilt < n[:, 1]*max_pitch)
                     & (triangles[:, :, 1].min(axis=1) > ymin)]


def source_platforms(groups):
    by_height = defaultdict(list)
    for key, triangles in groups.items():
        result = flat_faces(triangles, ymin=7.70)
        for h, q in zip(result[:, :, 1].mean(axis=1), result):
            by_height[round(float(h), 3)].append(q)
    elevations = []
    for h in sorted(by_height):
        q = np.array(by_height[h])
        if elevations and h-elevations[-1][0] <= .022:
            elevations[-1][1].extend(q)
        else:
            elevations.append((h, list(q)))
    for h, tris in elevations:
        if sum(normals(np.array(tris))[:, 1])*.5 < .23:
            continue
        for q in polygon_parts(poly(np.array(tris))):
            if q.area > .23:
                yield h, q


def platforms(parts, meshes):
    faces = {}
    for i, (triangles, lo, hi) in meshes.items():
        if hi[1] <= 7.65:
            continue
        t = flat_faces(triangles, ymin=7.60)
        if not len(t):
            continue
        sz = np.array([float(parts[i].find("scale").get(a)) for a in "xyz"])
        if np.prod(sz)<0:
            t = flat_faces(triangles[:, [0, 2, 1]], ymin=7.60)
        if not len(t):
            continue
        faces[i] = [(float(h), p) for t1 in t if (p := Polygon(t1[:, [0, 2]])).area > 1e-5
                    for h in [t1[:, 1].mean()]]
    return faces


def examine(source, actual):
    rows = []
    recorded = {}
    for h, q in source:
        lo, z0, hi, z1 = q.bounds
        hit = [(i, y, g) for i, surfaces in actual.items() for y, g in surfaces if abs(y-h) < .45
               and g.bounds[0] < hi and g.bounds[2] > lo and g.bounds[1] < z1 and g.bounds[3] > z0
               and q.intersects(g)]
        heights = defaultdict(float)
        for i, y, g in hit:
            heights[round(y, 2)] += q.intersection(g).area
        surface = unary_union([g for _, y, g in hit if abs(y-h) < .25])
        missing = q.difference(surface.buffer(.028))
        connected = [s for s in polygon_parts(missing) if s.area > .04]
        if not connected:
            continue
        num = len(rows)
        recorded[num] = (q, surface, missing)
        rows.append({
            "source_index": num, "y": h, "area": q.area, "bounds": q.bounds,
            "missing_area": sum(s.area for s in connected),
            "missing": [(s.area, s.bounds, (s.centroid.x, s.centroid.y))
                        for s in sorted(connected, key=lambda s:s.area, reverse=True)[:10]],
            "adjacent_levels": sorted(heights.items(), key=lambda p:p[1], reverse=True)[:6],
            "adjacent_parts": sorted({i for i, _, _ in hit}),
        })
    return rows, recorded


def main():
    raw = INPUT.read_bytes()
    root, p = read(raw)
    m = record_mesh(p)
    data = source_hull()
    f = list(source_platforms(data))
    a = platforms(p, m)
    rows, raw_masks = examine(f, a)
    summary = {"source_sha256": hash_bytes(OBJ.read_bytes()), "input_sha256": hash_bytes(raw),
               "source_planar_regions": len(f), "current_parts_with_upper_faces": len(a), "differences": rows}
    (HERE / "Platform_Survey.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (HERE / "Platform_Survey_WKT.json").write_text(json.dumps({i:[q.wkt for q in gs] for i, gs in raw_masks.items()}), encoding="utf-8")
    for r in sorted(rows, key=lambda row: row["missing_area"], reverse=True):
        print(r["source_index"], r["y"], round(r["area"],2), np.round(r["bounds"],2).tolist(),
              "missing", round(r["missing_area"],2),
              "match", [[y,round(a,2)] for y,a in r["adjacent_levels"][:3]],
              "largest", [(round(a,2),np.round(b,2).tolist()) for a,b,_ in r["missing"][:3]])


if __name__ == "__main__":
    main()
