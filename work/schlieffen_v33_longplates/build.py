import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
GREEN = HERE.parent / "schlieffen_v33_green"
PREVIOUS = GREEN / "candidate.na"
sys.path[:0] = [str(GREEN), str(HERE.parent / "schlieffen_v33_refit")]
from build_v21_hull import MARKED, SUPPORT, load, ng, plate
from check_inputs import distance_to_mesh, load_reference
from fit_sections import section_samples
from survey_marks import source
from verify_assembled_stage import actual_exterior_grid, distance_to_segments

ROWS = tuple(range(273771, 273781))
ENDS = (0, 2, 4, 5, 7, 10)
CHANGED = set(ROWS) | {273769, 273770, 273781}
PREVIEW_HASH = "6b78c9a245f9e9d374448a372784ee8d4ac79e53b490ff89e91cd869ee4749fa"
LIVE = Path.home() / "AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/V33_船体返工.na"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def world(parts, iid):
    return ng.mesh(parts[iid])[0]


def edge(traces, a, b):
    traces.append(np.array([a, b]))


def normal(triangle):
    a, b, c = triangle
    n = np.cross(b - a, c - a)
    return n / np.linalg.norm(n)


def seam_angle(parts, lower, upper):
    # The native diagonal runs from front-low to aft-high on starboard.
    low, high = (world(parts, i)[ng.F[[4, 5]]] for i in (lower, upper))
    a, b = normal(low[0]), normal(high[1])
    return float(np.degrees(np.arccos(np.clip(a @ b, -1, 1))))


def obj_audit(parts, ids, references):
    worst = by_region = None
    core = []
    for iid in ids:
        v, faces = ng.mesh(parts[iid])
        for side, ref in references.items():
            grid = actual_exterior_grid(v, faces, side)
            lo, hi = grid.min(axis=0), grid.max(axis=0)
            near = ref[((ref.min(axis=1) <= hi + .4) & (ref.max(axis=1) >= lo - .4)).all(axis=1)]
            for point in grid:
                d = distance_to_mesh(near, point) * 1000
                row = (d, iid, side, *map(float, point))
                worst = row if worst is None or row > worst else worst
                if 82.46 - 1e-6 <= point[2] <= 87.06 + 1e-6 and 3.3 <= point[1] <= 5.39:
                    core.append(d)
                    by_region = row if by_region is None or row > by_region else by_region
    return {"all_max_mm": worst, "transition_max_mm": by_region, "transition_p90_mm": float(np.quantile(core, .9))}


def main():
    assert digest(PREVIOUS) == PREVIEW_HASH
    assert digest(LIVE) == digest(MARKED), "游戏底稿已有新编辑，需重新对齐"
    before, parts = load(PREVIOUS)
    refs = source(load_reference())
    station = 4.28
    aft = world(parts, 273768)[[1, 3]]
    foot = world(parts, ROWS[0])[5]
    upper = world(parts, 273770)[3]
    start_mid = aft[0] + (aft[1] - aft[0]) * ((station - aft[0, 1]) / (aft[1, 1] - aft[0, 1]))
    # Compare the aligned OBJ on both sides. The aft cut uses exactly the
    # existing end profile, while the forward cut takes its fair point from
    # the OBJ section and stays attached to the fixed lower and upper edges.
    mid = np.array([section_samples(refs, 87.06, np.array([station])).mean(), station, 87.06])
    original_rows = [world(parts, iid) for iid in ROWS]
    bottom = np.array([row[5] for row in original_rows] + [original_rows[-1][1]])
    sock = world(parts, 273781)[1]
    finish = original_rows[-1][3]
    alignment = np.vstack((mid, sock, finish))
    side = np.column_stack([np.interp(bottom[:, 2], alignment[:, 2], alignment[:, dim]) for dim in range(3)])
    replacement = {
        273769: plate(aft[0], start_mid, foot, mid),
        273770: plate(start_mid, aft[1], mid, upper),
        273781: plate(mid, upper, sock, world(parts, 273781)[3]),
    }
    for a, b in zip(ENDS, ENDS[1:]):
        replacement[ROWS[a]] = plate(bottom[a], side[a], bottom[b], side[b])
    removed = CHANGED - replacement.keys()

    ship = before.find("ship")
    for index, old in reversed(list(enumerate(ship))):
        iid = int(old.get("instanceId", "-1"))
        if iid not in CHANGED:
            continue
        ship.remove(old)
        if iid not in replacement:
            continue
        new = ng.make_vertex_hull(iid, replacement[iid], color="6B777B", gloss=0, armor=16, decimals=8)
        ship.insert(index, new)
    for group in before.findall(".//partGroups/group"):
        ids = [int(part) for part in group.get("ids").split(",") if part]
        if removed.isdisjoint(ids):
            continue
        assert int(group.get("primary")) not in removed
        group.set("ids", ",".join(str(iid) for iid in ids if iid not in removed))
    target = HERE / "candidate.na"
    before.write(target, encoding="utf-8")

    _, saved = load(target)
    assert saved.keys() == parts.keys() - removed
    for iid in saved.keys() - replacement.keys():
        assert ET.tostring(saved[iid]) == ET.tostring(parts[iid]), iid
    count = 0
    for iid, part in saved.items():
        if part.get("id") != "701":
            continue
        v, f = ng.mesh(part)
        for q in (v, v.astype(np.float32).astype(float)):
            abcd = q[f[:2]]
            outward = np.cross(abcd[:, 1] - abcd[:, 0], abcd[:, 2] - abcd[:, 0])[:, 2]
            assert (outward > 0).all() and q[:4, 2].mean() > q[4:, 2].mean() and ng.volume(q, f) > 0, iid
        count += 1

    lower, seam, aft_curve = [], [], []
    for i in ENDS[:-1]:
        v = world(saved, ROWS[i])
        for a, b in ((1, 5), (0, 4)):
            edge(lower, v[a], v[b])
    for i in (273781, 273782, 273783):
        v = world(saved, i)
        for a, b in ((1, 5), (0, 4)):
            edge(seam, v[a], v[b])
    aft_shape = world(saved, 273768)
    for a, b in ((0, 2), (1, 3)):
        edge(aft_curve, aft_shape[a], aft_shape[b])
    lower, seam, aft_curve = map(np.array, (lower, seam, aft_curve))
    support_errors, mid_errors, join_errors = [], [], []
    for iid in SUPPORT:
        v = world(saved, iid)
        for sign in (1, -1):
            contact_edge = v[np.isclose(v[:, 1], 3.0775, atol=1e-7, rtol=0) & (v[:, 0] * sign > 0)]
            assert contact_edge.shape == (2, 3), iid
            support_errors.extend(distance_to_segments(np.linspace(*contact_edge, 41), lower))
    for i in ENDS[:-1]:
        v = world(saved, ROWS[i])
        for a, b in ((3, 7), (2, 6)):
            mid_errors.extend(distance_to_segments(np.linspace(v[a], v[b], 41), seam))
    for i in (273769, 273770):
        v = world(saved, i)
        join_errors.extend(distance_to_segments(v[4:], aft_curve))
    contact = np.array([max(support_errors), max(mid_errors), max(join_errors)]) * 1000
    assert max(contact) < 1, contact
    angles = [seam_angle(q, 273769, 273770) for q in (parts, saved)]
    report = {
        "sha256": digest(target),
        "marked_input_sha256": digest(MARKED),
        "base_sha256": PREVIEW_HASH,
        "revised": sorted(replacement),
        "removed": sorted(removed),
        "count": len(saved),
        "all_701": count,
        "lower_stations_m": bottom[list(ENDS), 2].tolist(),
        "contact_mm": dict(zip(("support", "longitudinal", "aft"), contact)),
        "joint_normal_deg_before_after": angles,
        "obj_before": obj_audit(parts, CHANGED, refs),
        "obj_after": obj_audit(saved, replacement, refs),
    }
    (HERE / "checks.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
