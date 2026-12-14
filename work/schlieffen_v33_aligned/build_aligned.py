import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LONG = HERE.parent / "schlieffen_v33_longplates"
sys.path.insert(0, str(LONG))
from build import LIVE, MARKED, SUPPORT, digest, normal, obj_audit, world
from build_v21_hull import load, ng, plate
from check_inputs import load_reference
from fit_sections import section_samples
from survey_marks import source
from verify_assembled_stage import distance_to_segments

BASE = LONG / "candidate.na"
BASE_HASH = "abc50da83f586a3ebd1a3b7ea7993fff1cec01dbe75c0ec2cf564226ec59ac24"
OLD_LOW = (273771, 273773, 273775, 273776, 273778)
OLD_UP = (273781, 273782, 273783)
OLD_GREEN = (273769, 273770)
MATCH = np.array([87.06, 89.36, 91.66, 94.73, 97.8, 99.2, 102., 104.55, 106.])


def interpolate(sections, z_values):
    return np.column_stack([np.interp(z_values, sections[:, 2], sections[:, i]) for i in range(3)])


def chain(parts, ids, front, aft):
    return np.array([world(parts, iid)[aft] for iid in ids] + [world(parts, ids[-1])[front]])


def skin_angles(meshes):
    # Compare actual side triangles across all internal edges, on both
    # sides. The native diagonal and the joints between panels all count.
    edges = {}
    for v in meshes:
        for face in ng.F[[4, 5, 6, 7]]:
            triangle = v[face]
            n = normal(triangle)
            q = [tuple(np.round(p, 7)) for p in triangle]
            for a, b in zip(q, q[1:] + q[:1]):
                edges.setdefault(tuple(sorted((a, b))), []).append(n)
    angle = lambda a, b: float(np.degrees(np.arccos(np.clip(a @ b, -1, 1))))
    return [angle(*pair) for pair in edges.values() if len(pair) == 2]


def build_green(parts, reference):
    lower, upper = (world(parts, i) for i in OLD_GREEN)
    aft = np.array([lower[5], lower[7], upper[7]])
    front = np.array([lower[1], lower[3], upper[3]])
    middle = (aft + front) / 2
    y, z = middle[1, 1:]
    source_x = section_samples(reference, z, np.array([y])).mean()
    linear_x = middle[1, 0]

    def four(x):
        station = middle.copy()
        station[1, 0] = x
        return [plate(aft[j], aft[j+1], station[j], station[j+1]) for j in (0, 1)] + [
            plate(station[j], station[j+1], front[j], front[j+1]) for j in (0, 1)
        ]

    # Hold all four outer edges. Blend the sampled interior control toward
    # the end profiles only if that improves the maximum actual fold.
    candidate = min(np.linspace(linear_x, source_x, 17), key=lambda x: max(skin_angles(four(x))))
    return four(candidate), {"z_m": float(z), "obj_x_m": float(source_x), "fit_x_m": float(candidate)}


def check_contacts(saved, lower_ids, upper_ids, green_ids):
    lower_edge = []
    for row, (low_id, up_id) in enumerate(zip(lower_ids, upper_ids)):
        low, up = (world(saved, iid) for iid in (low_id, up_id))
        assert np.allclose(low[[2, 3, 6, 7]], up[[0, 1, 4, 5]], atol=1e-8, rtol=0)
        assert np.allclose(low[:4, 2], MATCH[row+1], atol=1e-8, rtol=0)
        assert np.allclose(low[4:, 2], MATCH[row], atol=1e-8, rtol=0)
        if row:
            assert np.allclose(world(saved, lower_ids[row-1])[:4], low[4:], atol=1e-8, rtol=0)
            assert np.allclose(world(saved, upper_ids[row-1])[:4], up[4:], atol=1e-8, rtol=0)
        lower_edge.extend((low[[0, 4]], low[[1, 5]]))
    lower_edge = np.array(lower_edge)
    gap = 0.
    for iid in SUPPORT:
        v = world(saved, iid)
        for sign in (1, -1):
            end = v[np.isclose(v[:, 1], 3.0775, atol=1e-8, rtol=0) & (v[:, 0] * sign > 0)]
            gap = max(gap, float(distance_to_segments(np.linspace(*end, 51), lower_edge).max())*1000)
    new = [world(saved, iid) for iid in green_ids]
    for low, up in ((new[0], new[1]), (new[2], new[3])):
        assert np.allclose(low[[2, 3, 6, 7]], up[[0, 1, 4, 5]], atol=1e-8, rtol=0)
    for a, b in ((new[0], new[2]), (new[1], new[3])):
        assert np.allclose(a[:4], b[4:], atol=1e-8, rtol=0)
    assert gap <= 1, gap
    return gap


def main():
    assert digest(BASE) == BASE_HASH and digest(LIVE) == digest(MARKED)
    tree, parts = load(BASE)
    ref = source(load_reference())
    bottom = interpolate(chain(parts, OLD_LOW, 1, 5), MATCH)
    common = interpolate(chain(parts, OLD_UP, 1, 5), MATCH)
    top = interpolate(chain(parts, OLD_UP, 3, 7), MATCH)
    green, interior = build_green(parts, ref)
    next_id = max(parts) + 1
    lower_ids = OLD_LOW + tuple(range(next_id, next_id + 3))
    upper_ids = OLD_UP + tuple(range(next_id + 3, next_id + 8))
    green_ids = OLD_GREEN + (next_id + 8, next_id + 9)
    replace = dict(zip(green_ids, green))
    for edge, deck, ids in ((bottom, common, lower_ids), (common, top, upper_ids)):
        replace.update({iid: plate(edge[j], deck[j], edge[j+1], deck[j+1]) for j, iid in enumerate(ids)})
    ship = tree.find("ship")
    new_ids = replace.keys() - parts.keys()
    for iid, verts in replace.items():
        p = ng.make_vertex_hull(iid, verts, color="6B777B", gloss=0, armor=16, decimals=8)
        if iid in parts:
            pos = list(ship).index(parts[iid])
            ship.remove(parts[iid])
            ship.insert(pos, p)
        else:
            ship.append(p)
    for group in tree.findall(".//partGroups/group"):
        ids = set(map(int, filter(None, group.get("ids").split(","))))
        group_new = set()
        for old_row, new_row in ((OLD_LOW, lower_ids), (OLD_UP, upper_ids), (OLD_GREEN, green_ids)):
            existing = ids.intersection(old_row)
            assert not existing or existing == set(old_row), group.get("name")
            if existing:
                group_new.update(set(new_row) - existing)
        if group_new:
            group.set("ids", group.get("ids").rstrip(",") + "," + ",".join(map(str, sorted(group_new))))
    target = HERE / "candidate.na"
    tree.write(target, encoding="utf-8")
    _, saved = load(target)
    assert saved.keys() == parts.keys() | new_ids
    for iid in parts.keys() - replace.keys():
        assert ET.tostring(parts[iid]) == ET.tostring(saved[iid]), iid
    count = 0
    for iid, p in saved.items():
        if p.get("id") != "701":
            continue
        count += 1
        v, f = ng.mesh(p)
        for q in (v, v.astype(np.float32).astype(float)):
            face = q[f[:2]]
            forward = np.cross(face[:, 1] - face[:, 0], face[:, 2] - face[:, 0])[:, 2]
            assert np.all(forward > 0) and q[:4, 2].mean() > q[4:, 2].mean() and ng.volume(q, f) > 0, iid
    gap = check_contacts(saved, lower_ids, upper_ids, green_ids)
    angles = [max(skin_angles([world(q, i) for i in ids])) for q, ids in ((parts, OLD_GREEN), (saved, green_ids))]
    report = {"sha256": digest(target), "base_sha256": BASE_HASH, "count": len(saved), "701": count,
              "stations_m": MATCH.tolist(), "lengths_m": np.diff(MATCH).tolist(), "support_gap_mm": gap,
              "lower": lower_ids, "upper": upper_ids, "green": green_ids, "green_center": interior,
              "green_max_angle_before_after_deg": angles, "obj": obj_audit(saved, replace, ref)}
    (HERE / "checks.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
