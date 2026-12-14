import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from shapely import MultiPoint, Point, Polygon
from shapely.strtree import STRtree

from decks import HERE, OUTPUT, hash_bytes, ng, read, record_mesh

REVIEW = HERE / "Upper_Check.json"
STOCK_PATH = HERE / "upper_stock.npz"
RAIL_TYPES = {"1293", "1294", "1295"}
RAIL_SPANS = {"1293": 2., "1294": 4., "1295": 10.}


def vector(part, tag):
    return np.array([float(part.find(tag).get(a)) for a in "xyz"])


def transform(part, points):
    m = ng.rotation(part.find("rotation")) @ np.diag(vector(part, "scale"))
    return np.asarray(points) @ m.T + vector(part, "position")


def stock(parts, members):
    if not STOCK_PATH.exists():
        sys.path.insert(0, str(HERE.parent / "schlieffen_v17_upper"))
        from extract_stock import GAME, walk
        import UnityPy

        files = UnityPy.load(str(GAME / "globalgamemanagers"), str(GAME / "resources.assets"))
        resources = dict(next(obj.read().m_Container for obj in files.objects if obj.type.name == "ResourceManager"))
        meshes = {}
        for type_id in sorted({parts[i].get("id") for i in members} - {"0", "701"}):
            prefab = resources.get("parts/" + type_id)
            if prefab:
                spans = list(walk(prefab.read(), np.eye(3), np.zeros(3), True))
                if spans:
                    meshes[type_id] = np.concatenate(spans)
        np.savez_compressed(STOCK_PATH, **meshes)
    return np.load(STOCK_PATH)


class SurfaceIndex:
    def __init__(self, native, members, parts, originals):
        shapes, planes, ids = [], [], []
        for i, p in parts.items():
            if i in native:
                triangles, _, hi = native[i]
                if hi[1] < 5.35:
                    continue
            elif i in members and p.get("id") in originals and p.get("id") not in RAIL_TYPES:
                triangles = transform(p, originals[p.get("id")])
            else:
                continue
            normal = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
            if i in native:
                # A negative scale in the save flips the native winding.
                normal *= np.sign(np.prod(vector(p, "scale")))
            use = (normal[:, 1] > .50*np.linalg.norm(normal, axis=1)) & (normal[:, 1] > 1e-8)
            for t, n in zip(triangles[use], normal[use]):
                shape = Polygon(t[:, [0, 2]])
                if shape.is_valid and shape.area > 1e-8:
                    shapes.append(shape)
                    planes.append([n[0] / n[1], n[2] / n[1], t[0] @ n / n[1]])
                    ids.append(i)
        self.index = STRtree(shapes)
        self.planes, self.ids = np.array(planes), np.array(ids)

    def find(self, p, exclude=None):
        x, y, z = p
        hits = self.index.query(Point(x, z), predicate="intersects")
        if exclude is not None:
            hits = hits[self.ids[hits] != exclude]
        residual = y - self.planes[hits] @ [-x, -z, 1]
        valid = (residual >= -.20) & (residual <= 1.0)
        if not valid.any():
            return None, None
        j = int(np.argmin(abs(residual[valid])))
        return float(residual[valid][j]), int(self.ids[hits[valid][j]])


def base_probes(triangles):
    base = triangles.reshape(-1, 3)[:, 1].min()
    bottom = triangles[abs(triangles[:, :, 1] - base).max(axis=1) < 1e-5]
    assert len(bottom)
    pts = np.vstack([bottom.reshape(-1, 3), bottom.mean(axis=1)])
    return np.unique(pts.round(6), axis=0)


def status(hits):
    offsets = [h for h, _ in hits if h is not None]
    if not offsets:
        return "no_surface"
    if all(h is not None and -.03 <= h <= .03 for h, _ in hits):
        return "seated"
    if all(h is None or h > .05 for h, _ in hits):
        return "raised"
    if all(h is not None and h < -.05 for h, _ in hits):
        return "embedded"
    return "partial_or_near"


def rails(parts, ids, assets, surface):
    rows = []
    for i in sorted(ids):
        p = parts[i]
        type_id = p.get("id")
        local = base_probes(assets[type_id])
        world = transform(p, local)
        sample = []
        foot = np.rint(local[:, 2]).astype(int)
        brace = local[:, 0] < -.10
        for z in np.unique(foot):
            for b in (False, True):
                selected = (foot == z) & (brace == b)
                hits = [surface.find(q) for q in world[selected]]
                sample.append({
                    "kind": "brace" if b else "post", "local_z": int(z),
                    "center": world[selected].mean(axis=0).round(5).tolist(),
                    "status": status(hits),
                    "offset_mm": [None if h is None else round(1000*h, 3) for h, _ in hits],
                    "support_ids": sorted({j for _, j in hits if j is not None}),
                    "opposite_brace_status": status(
                        [surface.find(q) for q in transform(p, local[selected]*[-1, 1, 1])]) if b else None,
                })
        rows.append({"instance": i, "prefab": type_id, "position": vector(p, "position").tolist(), "feet": sample})
    return rows


def walls(parts, native, members, surface):
    historical = json.loads((HERE.parent / "schlieffen_v24/upper/report.json").read_text("utf-8"))
    identified = {i for role, ids in historical["roles"].items() if "围板" in role for i in ids} & members
    rows = []
    for i in sorted(members & native.keys()):
        p = parts[i]
        triangles, lo, hi = native[i]
        if p.get("id") != "701" or lo[1] < 5.49:
            continue
        footprint = MultiPoint(triangles.reshape(-1, 3)[:, [0, 2]]).minimum_rotated_rectangle
        if footprint.geom_type != "Polygon":
            continue
        path = np.array(footprint.exterior.coords)
        width, length = np.sort(np.linalg.norm(np.diff(path, axis=0), axis=1))[[0, 3]]
        height = hi[1] - lo[1]
        if not (i in identified or (.30 < height < 1.75 and .025 < width < .39 and length > .35
                                    and length > 1.45*width and height > 1.45*width)):
            continue
        normal = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        down = normal[:, 1]*np.sign(np.prod(vector(p, "scale"))) < -.50*np.linalg.norm(normal, axis=1)
        underside = triangles[down & (triangles[:, :, 1].mean(axis=1) < lo[1] + height*.45)]
        if not len(underside):
            continue
        points = np.vstack([underside.reshape(-1, 3), underside.mean(axis=1),
                            (.5 * (underside+np.roll(underside, 1, axis=1))).reshape(-1, 3)])
        hits = [surface.find(point, exclude=i) for point in np.unique(points.round(6), axis=0)]
        offsets = [round(1000*h, 3) for h, _ in hits if h is not None]
        rows.append({
            "instance": i, "known_enclosure": i in identified, "position": vector(p, "position").tolist(),
            "lower_y_m": float(lo[1]), "height_m": float(height), "thickness_in_plan_m": float(width),
            "status": status(hits), "sample_count": len(hits), "uncovered": len(hits)-len(offsets),
            "offset_mm": [min(offsets), max(offsets)] if offsets else [],
            "support_ids": sorted({k for _, k in hits if k is not None}),
        })
    return rows


def nearby_rail_ends(parts, ids):
    ordered = sorted(ids)
    ends = []
    for i in ordered:
        part = parts[i]
        half = RAIL_SPANS[part.get("id")] * .5
        ends.extend(transform(part, [[0., 0., -half], [0., 0., half]]))
    ends = np.asarray(ends)
    separation = np.linalg.norm(ends[:, None] - ends, axis=2)
    np.fill_diagonal(separation, np.inf)
    for k in range(0, len(ends), 2):
        separation[k, k+1] = separation[k+1, k] = np.inf
    partner = separation.argmin(axis=1)
    return [
        {"ids": [ordered[a//2], ordered[b//2]], "post_center_separation_mm": round(1000*separation[a, b], 3)}
        for a, b in enumerate(partner)
        if a < b and partner[b] == a and separation[a, b] < .2
    ]


def main():
    raw = OUTPUT.read_bytes()
    root, parts = read(raw)
    group = next(g for g in root.findall(".//partGroups/group") if g.get("name") == "上层建筑")
    members = {int(i) for i in group.get("ids").split(",")}
    rail_ids = {i for i in members if parts[i].get("id") in RAIL_TYPES}
    originals = stock(parts, members)
    assert RAIL_TYPES <= set(originals.files)
    native = record_mesh(parts)
    index = SurfaceIndex(native, members, parts, originals)
    ra = rails(parts, rail_ids, originals, index)
    wa = walls(parts, native, members, index)
    report = {
        "sha256": hash_bytes(raw), "source_group": "上层建筑", "rails_count": len(ra),
        "rail_types": dict(Counter(r["prefab"] for r in ra)),
        "rails_with_any_missing_or_raised_post_ids": [
            r["instance"] for r in ra if any(f["kind"] == "post" and f["status"] in
                                           ("no_surface", "raised") for f in r["feet"])],
        "rails_with_suspected_reverse_brace_ids": [
            r["instance"] for r in ra if any(f["kind"] == "brace" and f["status"] in ("no_surface", "raised")
                                           and f["opposite_brace_status"] == "seated" for f in r["feet"])],
        "rail_foot_status_counts": {
            k: dict(Counter(f["status"] for r in ra for f in r["feet"] if f["kind"] == k))
            for k in ("post", "brace")},
        "wall_candidates_count": len(wa), "historically_identified_enclosure_count": sum(w["known_enclosure"] for w in wa),
        "wall_status_counts": dict(Counter(w["status"] for w in wa)),
        "wall_check_candidates": [w for w in wa if w["status"] != "seated"],
        "nearby_rail_end_pairs": nearby_rail_ends(parts, rail_ids),
        "rails": ra, "walls": wa,
    }
    REVIEW.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    with (HERE / "Upper_Supports.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["类别", "实例号", "局部纵向站", "状态", "距离最小毫米", "距离最大毫米", "支承实例"])
        for r in ra:
            for d in r["feet"]:
                offsets = [x for x in d["offset_mm"] if x is not None]
                writer.writerow([d["kind"], r["instance"], d["local_z"], d["status"],
                                 min(offsets, default=""), max(offsets, default=""), d["support_ids"]])
        for w in wa:
            writer.writerow(["wall", w["instance"], "", w["status"], *(
                w["offset_mm"] or ["", ""]), w["support_ids"]])
    print(json.dumps({k: v for k, v in report.items()
                      if k not in ("rails", "walls", "wall_check_candidates", "nearby_rail_end_pairs")},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
