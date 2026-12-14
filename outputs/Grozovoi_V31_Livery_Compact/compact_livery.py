"""Compact the V27/V28 paint-only prisms in a later Grozovoi save."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

sys.path.insert(0, str(Path.home() / ".codex/skills/navalart-native-shipwright/scripts"))
from native_geometry import F, convex_error, make_vertex_hull, mesh, volume


TOL = 0.000008
OPPOSITE = ([0, 1, 2, 3], [0, 2, 4, 6], [0, 1, 4, 5])


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def hull(points):
    """Sorted 2-D convex boundary, preserving representative source corners."""
    order = sorted(range(len(points)), key=lambda i: tuple(points[i]))
    sections = []
    for walk in (order, order[::-1]):
        chain = []
        for i in walk:
            while len(chain) >= 2:
                segment = points[chain[-1]] - points[chain[-2]]
                if cross(segment, points[i] - points[chain[-1]]) > TOL * np.linalg.norm(segment):
                    break
                chain.pop()
            chain.append(i)
        sections.extend(chain[:-1])
    return list(dict.fromkeys(sections))


def area(polygon):
    if len(polygon) < 3:
        return 0.0
    p = polygon - polygon[0]
    q = np.roll(p, -1, axis=0)
    return abs(float(np.sum(p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0]))) / 2


def intersection(polygon, clip):
    for a, b in zip(clip, np.roll(clip, -1, axis=0)):
        if len(polygon) < 3:
            return np.empty((0, 2))
        delta = b - a
        distances = delta[0] * (polygon[:, 1] - a[1]) - delta[1] * (polygon[:, 0] - a[0])
        result = []
        for i, end in enumerate(polygon):
            j = i - 1
            if (distances[i] >= 0) != (distances[j] >= 0):
                fraction = distances[j] / (distances[j] - distances[i])
                result.append(polygon[j] + fraction * (end - polygon[j]))
            if distances[i] >= 0:
                result.append(end)
        polygon = np.array(result)
    return polygon


def max_distance_to_edges(points, polygon):
    starts = polygon
    edges = np.roll(polygon, -1, axis=0) - starts
    offset = points[:, None] - starts
    squared_length = np.sum(edges * edges, axis=1)
    signed = edges[:, 0] * offset[..., 1] - edges[:, 1] * offset[..., 0]
    inside = np.all(signed >= -1e-14, axis=1)
    fractions = np.clip(np.einsum("...j,...j->...", offset, edges) / squared_length, 0, 1)
    distances = np.linalg.norm(offset - fractions[..., None] * edges, axis=-1).min(1)
    return np.where(inside, 0, distances)


@dataclass
class Patch:
    ids: tuple
    boundary: np.ndarray
    prism: np.ndarray
    normal: np.ndarray
    thickness: np.ndarray
    axes: tuple

    @property
    def bounds(self):
        return self.boundary.min(0), self.boundary.max(0)


def describe(ids, v, thickness):
    for face, bit in zip(OPPOSITE, (4, 1, 2)):
        a = np.asarray(face)
        b = a ^ bit
        deltas = v[b] - v[a]
        d = deltas.mean(0)
        if abs(np.linalg.norm(d) - thickness) > TOL or np.max(np.linalg.norm(deltas - d, axis=1)) > TOL:
            continue
        if d[np.argmax(abs(d))] < 0:
            a, d = b, -d
        q = v[a]
        options = np.array([np.cross(q[j] - q[i], q[k] - q[i]) for i, j, k in combinations(range(4), 3)])
        lengths = np.linalg.norm(options, axis=1)
        norm = float(lengths.max())
        if norm < 1e-9:
            continue
        normal = options[lengths.argmax()] / norm
        if normal @ d < 0:
            normal = -normal
        if np.max(abs((q - q[0]) @ normal)) > TOL or normal @ d < thickness * 0.1:
            continue
        axes = tuple(i for i in range(3) if i != np.argmax(abs(normal)))
        corners = hull(q[:, axes])
        if len(corners) >= 3:
            return Patch(ids, q[corners], v, normal, d, axes)
    return None


def forward(vertices):
    normals = np.cross(vertices[F[:2, 1]] - vertices[F[:2, 0]],
                       vertices[F[:2, 2]] - vertices[F[:2, 0]])
    return float(normals[:, 2].sum()), float(vertices[:4, 2].mean() - vertices[4:, 2].mean())


def prism(boundary, thickness):
    rings = (boundary, boundary[::-1])
    for ring in rings:
        if len(ring) == 3:
            ring = ring[[0, 1, 2, 2]]
        for offset in range(4):
            a = np.roll(ring, offset, axis=0)
            b = a + thickness
            v = np.array((a[0], b[0], a[1], b[1], a[3], b[3], a[2], b[2]))
            if min(forward(v)) > 1e-10 and volume(v, F) > 1e-10 and convex_error(v, F) <= TOL:
                return v
    return None


def pair(a, b):
    if np.linalg.norm(a.thickness - b.thickness) > TOL:
        return None
    if np.max(np.abs((b.boundary - a.boundary[0]) @ a.normal)) > TOL:
        return None
    if np.max(np.abs((a.boundary - b.boundary[0]) @ b.normal)) > TOL:
        return None
    qa = a.boundary[:, a.axes]
    projected_b = b.boundary - ((b.boundary - a.boundary[0]) @ a.normal)[:, None] * a.normal
    qb = projected_b[:, a.axes]
    qb = qb[hull(qb)]
    if len(qb) < 3:
        return None
    old = np.vstack((a.boundary, projected_b))
    outline = old[hull(old[:, a.axes])]
    if not 3 <= len(outline) <= 4:
        return None
    contour = outline[:, a.axes]
    uncovered = area(contour) - area(qa) - area(qb) + area(intersection(qa, qb))
    perimeter = np.linalg.norm(np.roll(contour, -1, axis=0) - contour, axis=1).sum()
    if abs(uncovered) > TOL * perimeter:
        return None
    edges = np.roll(contour, -1, axis=0) - contour
    fractions = np.linspace(0, 1, 65)
    samples = np.vstack(((contour[:, None] + fractions[None, :, None] * edges[:, None]).reshape(-1, 2),
                         contour.mean(0)))
    if np.maximum(max_distance_to_edges(qa, contour).max(),
                  max_distance_to_edges(qb, contour).max()) > TOL * 2:
        return None
    if np.minimum(max_distance_to_edges(samples, qa), max_distance_to_edges(samples, qb)).max() > TOL * 2:
        return None
    v = prism(outline, a.thickness)
    if v is None:
        return None
    return Patch(tuple(sorted(a.ids + b.ids)), outline, v, a.normal, a.thickness, a.axes)


def compact(patches):
    while True:
        used = set()
        next_pass = []
        bounds = np.asarray([p.bounds for p in patches])
        for i, a in enumerate(patches):
            if i in used:
                continue
            lo, hi = bounds[i]
            possible = np.all(bounds[:, 0] <= hi + TOL, axis=1) & np.all(bounds[:, 1] >= lo - TOL, axis=1)
            for j in np.flatnonzero(possible):
                if j <= i or j in used:
                    continue
                merged = pair(a, patches[j])
                if merged is not None:
                    used.add(j)
                    next_pass.append(merged)
                    break
            else:
                next_pass.append(a)
        if len(next_pass) == len(patches):
            return next_pass
        patches = next_pass


def best_compaction(patches):
    def by_area(p):
        return area(p.boundary[:, p.axes])

    orders = [patches, patches[::-1], sorted(patches, key=by_area), sorted(patches, key=by_area, reverse=True)]
    for axis in (1, 2):
        orders.append(sorted(patches, key=lambda p: p.boundary[:, axis].min()))
    return min((compact(order) for order in orders), key=len)


def inventory(out_root):
    read = lambda version: json.loads((out_root / f"Grozovoi_V{version}/Build.json").read_text("utf-8"))
    hull_ids = read(27)["paint"]["skin"]
    upper_ids = [row["id"] for row in read(28)["upper_paint"]["color_panels"]]
    return {"hull": hull_ids, "upper": upper_ids}


def parts_in(tree):
    return {int(e.attrib["instanceId"]): e for e in tree.getroot().findall("ship/part")}


def group_refs(tree):
    return [(g, [int(i) for i in g.get("ids", "").split(",") if i])
            for g in tree.getroot().findall(".//partGroups/group")]


def fingerprint(part):
    return (tuple(sorted((k, v) for k, v in part.attrib.items() if k not in ("instanceId", "ignorePhysics"))),
            part.find("vertexData").get("sym"),
            tuple(ET.tostring(c, encoding="unicode").strip() for c in part
                  if c.tag not in {"vertexData", "position", "rotation", "scale"}))


def bytes_sha(path):
    return sha256(path.read_bytes()).hexdigest()


def estimate_panel_mass(panel):
    points = panel.find("vertexData")
    vertices = np.asarray([[float(points.attrib[corner + axis]) for axis in "xyz"]
                           for corner in ("a", "b", "c", "d", "i", "ii", "iii", "iv")])
    scale = panel.find("scale")
    scaled_volume = max(0.01, np.ptp(vertices, axis=0).prod()) * abs(
        np.prod([float(scale.attrib[axis]) for axis in "xyz"])
    )
    density = np.clip(float(panel.find("armor").attrib["value"]) * 0.008, 0.1, 100)
    return float(scaled_volume * density)


def run(base, target):
    tree = ET.parse(base)
    ship = tree.getroot().find("ship")
    parts = parts_in(tree)
    source_parts = parts_in(ET.parse(base))
    groups = group_refs(tree)
    original = {i: ET.tostring(e) for i, e in parts.items()}
    original_meshes = {}
    paint = inventory(Path(__file__).resolve().parents[1])
    buckets = defaultdict(list)
    by_kind = {}
    primary = {int(g.get("primary")) for g, _ in groups}
    physical = []
    for label, count in (("hull", 0.0096), ("upper", 0.00615)):
        for i in paint[label]:
            p = parts[i]
            assert p.get("id") == "701" and p.find("color").get("hex") in ("0E2744", "596C80")
            assert set(p.attrib) <= {"id", "instanceId", "ignorePhysics"}
            by_kind[i] = label
            if p.get("ignorePhysics") != "true":
                p.set("ignorePhysics", "true")
                physical.append(i)
            v, _ = mesh(p)
            original_meshes[i] = v
            record = describe((i,), v, count)
            if record is None or i in primary or p.find("vertexData").get("sym") != "None":
                continue
            bucket = (label, tuple(j for j, (_, members) in enumerate(groups) if i in members), fingerprint(p))
            buckets[bucket].append(record)
    changes = {}
    removed = set()
    for bucket in buckets.values():
        for p in best_compaction(bucket):
            if len(p.ids) == 1:
                continue
            lead = p.ids[0]
            old = parts[lead]
            color = old.find("color")
            candidate = make_vertex_hull(lead, p.prism, color.attrib["hex"], float(color.get("gloss", "0")),
                                         float(old.find("armor").attrib["value"]), physics=False, decimals=9)
            candidate.tail = old.tail
            for child in candidate:
                child.tail = old.find(child.tag).tail
            candidate.text = old.text
            candidate.find("color").attrib.update(color.attrib)
            candidate.find("armor").attrib.update(old.find("armor").attrib)
            old.attrib["ignorePhysics"] = "true"
            for tag in ("vertexData", "position", "rotation", "scale"):
                old.find(tag).attrib.update(candidate.find(tag).attrib)
            changes[lead] = p
            removed.update(p.ids[1:])
    for i in removed:
        ship.remove(parts[i])
    for group, members in groups:
        keep = [str(i) for i in members if i not in removed]
        if len(keep) != len(members):
            group.set("ids", ",".join(keep))
    tree.write(target, encoding="utf-8", xml_declaration=True)

    final_tree = ET.parse(target)
    final = parts_in(final_tree)
    assert set(final) == set(parts) - removed
    assert all(i in final for _, members in group_refs(final_tree) for i in members)
    assert [members for _, members in group_refs(final_tree)] == [
        [i for i in members if i not in removed] for _, members in groups
    ]
    assert all(ET.tostring(final[i]) == original[i] for i in final if i not in changes and i not in physical)
    assert all(final[i].get("ignorePhysics") == "true" for i in by_kind if i in final)
    mins = [float("inf"), float("inf")]
    for p in final.values():
        if p.get("id") == "701":
            normal, offset = forward(mesh(p)[0])
            mins = [min(normal, mins[0]), min(offset, mins[1])]
    assert min(mins) > 0
    max_escape = 0.0
    max_corner_displacement = 0.0
    for lead, record in changes.items():
        new, _ = mesh(final[lead])
        assert np.max(np.linalg.norm(new - record.prism, axis=1)) < 1e-7
        assert volume(new, F) > 1e-10
        for i in record.ids:
            distance = convex_error(np.r_[new, original_meshes[i]], F)
            max_escape = max(max_escape, distance)
        before = np.vstack([original_meshes[i] for i in record.ids])
        max_corner_displacement = max(max_corner_displacement, float(
            np.linalg.norm(new[:, None] - before[None], axis=-1).min(axis=1).max()))
    assert max_escape < .001 and max_corner_displacement < .001
    result = {
        "input": str(base), "input_sha256": bytes_sha(base), "candidate_sha256": bytes_sha(target),
        "total_before": len(parts), "total_after": len(final),
        "paint_before": dict(Counter(by_kind.values())),
        "paint_after": dict(Counter(kind for i, kind in by_kind.items() if i in final)),
        "physics_flags_changed": physical, "all_paint_panels_ignore_physics": True,
        "native_701_checked": sum(p.get("id") == "701" for p in final.values()),
        "min_abcd_normal_z_unnormalized": mins[0], "min_abcd_mean_z_margin_m": mins[1],
        "max_original_vertex_outside_new_planes_m": max_escape,
        "max_new_corner_to_original_corner_m": max_corner_displacement,
        "estimated_paint_panel_mass_t": {
            "before": sum(estimate_panel_mass(source_parts[i]) for i in by_kind),
            "after": sum(estimate_panel_mass(final[i]) for i in by_kind if i in final),
        },
        "merged_into": {i: list(p.ids) for i, p in changes.items()},
    }
    target.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "merged_into"}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    assert args.input.resolve() != args.output.resolve()
    run(args.input, args.output)
