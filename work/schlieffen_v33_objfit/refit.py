import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ALIGNED = HERE.parent / "schlieffen_v33_aligned"
sys.path.insert(0, str(ALIGNED))
from build_aligned import check_contacts, skin_angles
from build import LIVE, MARKED, digest, world
from build_v21_hull import load, ng
from check_inputs import distance_to_mesh, load_reference
from fit_sections import ray_x_batch
from survey_marks import source
from verify_assembled_stage import actual_exterior_grid, distance_to_segments

BASE = ALIGNED / "candidate.na"
BASE_HASH = "00f933f80860c83846e1e46a8beb69b99b64ee721fcd77653f9db2d33c2d5614"
AXIS = np.array([-1, 1, 1])


def controls_of(parts, arrangement):
    controls = [world(parts, arrangement["green"][0])[3]]
    controls.extend(world(parts, iid)[7] for iid in arrangement["lower"])
    return np.array(controls)


def mesh_family(parts, ids, controls):
    maps = {}
    for iid in ids:
        vertices = world(parts, iid)
        labels = np.full(8, -1)
        for vertex, point in enumerate(vertices):
            equal = np.linalg.norm(point * ([1, 1, 1] if point[0] > 0 else AXIS) - controls, axis=1) < 1e-7
            if equal.any():
                labels[vertex] = np.flatnonzero(equal)[0]
        maps[iid] = (vertices, labels)
    return maps


def apply_widths(family, widths):
    new = {}
    for iid, (old, labels) in family.items():
        v = old.copy()
        use = labels >= 0
        v[use, 0] = np.sign(v[use, 0]) * widths[labels[use]]
        new[iid] = v
    return new


def design(family, ref, x):
    u, v = [mesh.ravel() for mesh in np.meshgrid(np.linspace(0, 1, 9), np.linspace(0, 1, 9))]
    bary = np.c_[(1-u)*(1-v), u, (1-u)*v]
    mats, targets = [], []
    for v, labels in family.values():
        selector = np.zeros((8, len(x)))
        mutable = labels >= 0
        selector[np.flatnonzero(mutable), labels[mutable]] = 1
        for side, source_side in ref.items():
            faces = ng.F[[4, 5] if side == 1 else [6, 7]]
            for face in faces:
                points = bary @ (v[face] * [side, 1, 1])
                basis = bary @ selector[face]
                hits = ray_x_batch(source_side, points[:, 1:])
                ok = np.isfinite(hits) & (basis.sum(axis=1) > .10)
                mats.append(basis[ok])
                targets.append(hits[ok] - points[ok, 0])
    return np.vstack(mats), np.concatenate(targets)


def score(meshes, ref, green):
    errors = []
    peak = (0., None, None, None)
    green_errors = []
    for iid, vertices in meshes.items():
        for side, source_side in ref.items():
            points = actual_exterior_grid(vertices, ng.F, side)
            low, high = points.min(axis=0), points.max(axis=0)
            mask = ((source_side.min(axis=1) <= high + .30) & (source_side.max(axis=1) >= low - .30)).all(axis=1)
            dist = np.array([distance_to_mesh(source_side[mask], p)*1000 for p in points])
            k = int(np.argmax(dist))
            if dist[k] > peak[0]:
                peak = (float(dist[k]), iid, side, points[k].tolist())
            errors.extend(dist)
            if iid in green:
                green_errors.extend(dist)
    return {"rms_mm": float(np.sqrt(np.mean(np.square(errors)))), "peak": peak,
            "green_rms_mm": float(np.sqrt(np.mean(np.square(green_errors)))),
            "green_angle_deg": max(skin_angles([meshes[i] for i in green]))}


def forward_audit(parts):
    total = 0
    for iid, p in parts.items():
        if p.get("id") != "701":
            continue
        total += 1
        v, f = ng.mesh(p)
        for q in (v, v.astype(np.float32).astype(float)):
            abcd = q[f[:2]]
            normals = np.cross(abcd[:,1]-abcd[:,0], abcd[:,2]-abcd[:,0])
            assert np.all(normals[:,2] > 0) and q[:4,2].mean() > q[4:,2].mean() and ng.volume(q,f) > 0, iid
    return total


def main():
    assert digest(BASE) == BASE_HASH and digest(LIVE) == digest(MARKED)
    tree, parts = load(BASE)
    arrangement = json.loads((ALIGNED / "checks.json").read_text(encoding="utf-8"))
    low, up, green = (arrangement[key] for key in ("lower", "upper", "green"))
    controls = controls_of(parts, arrangement)
    family = mesh_family(parts, low + up + green, controls)
    assert all((labels >= 0).any() for _, labels in family.values())
    ref = source(load_reference())
    x = controls[:,0]
    design_matrix, rhs = design(family, ref, x)
    target_node = np.mean([ray_x_batch(t, controls[:,1:]) for t in ref.values()], axis=0)
    displacement = np.linalg.lstsq(np.vstack((design_matrix, 4*np.eye(len(x)))),
                                   np.r_[rhs, 4*(target_node-x)], rcond=None)[0]
    # Test the actual native faces because a ray fit can improve horizontal
    # width while worsening three-dimensional error at the fixed ledges.
    initial = score(apply_widths(family, x), ref, green)
    choices = []
    for blend in (.25, .5, .75, 1.):
        trial = x + blend*displacement
        options = [trial[0], target_node[0], x[0], (trial[0]+x[0])/2]
        trial[0] = min(options, key=lambda w: max(skin_angles(
            [apply_widths({i:family[i] for i in green}, np.r_[w,trial[1:]])[i] for i in green]
        )))
        mesh = apply_widths(family, trial)
        measured = score(mesh, ref, green)
        choices.append((measured["rms_mm"], measured, mesh))
    eligible = [option for option in choices if option[1]["green_angle_deg"] <= initial["green_angle_deg"]+1e-7]
    best = min(eligible or choices, key=lambda row: row[0])
    assert best[0] < initial["rms_mm"], (best[1], initial)
    fitted = best[2]

    ship = tree.find("ship")
    for iid, vertices in fitted.items():
        initial_part = parts[iid]
        new = ng.make_vertex_hull(iid, vertices, color="6B777B", gloss=0, armor=16, decimals=8)
        slot = list(ship).index(initial_part)
        ship.remove(initial_part)
        ship.insert(slot, new)
    target = HERE / "candidate.na"
    tree.write(target, encoding="utf-8")
    _, saved = load(target)
    _, live = load(MARKED)
    assert saved.keys() == parts.keys()
    for iid in saved.keys() - fitted.keys():
        assert ET.tostring(parts[iid]) == ET.tostring(saved[iid]), iid
    for iid in (1227, 1417, 1418, 1419, 1420, 270039, 270040):
        assert ET.tostring(live[iid]) == ET.tostring(saved[iid]), iid
    gap = check_contacts(saved, low, up, green)
    count = forward_audit(saved)
    obj = score({iid: world(saved, iid) for iid in fitted}, ref, green)

    # This entire edge belongs to a fixed neighbor. Its measured distance
    # to OBJ gives a lower bound on any refitted panel within the 1 mm snap.
    v = world(saved, 273784)
    boundary = v[[1, 5]]
    z = 91.66
    contact = boundary[0] + np.diff(boundary,axis=0)[0]*((z-boundary[0,2])/(boundary[1,2]-boundary[0,2]))
    locked_distance = distance_to_mesh(ref[1], contact)*1000
    lock_gap = float(distance_to_segments(contact[None,:], np.array([world(saved,i)[[1,3]] for i in up]))[0])*1000
    assert lock_gap <=1, lock_gap
    red_point = world(saved, 1418)[5 + 2]
    assert np.isclose(red_point[1],5.50) and np.isclose(red_point[2],106)
    red_distance = distance_to_mesh(ref[1], red_point)*1000
    result = {
        "base_sha256": BASE_HASH, "sha256": digest(target), "changed_ids": sorted(fitted),
        "all_701": count, "count": len(saved), "support_gap_mm": gap, "before": initial, "after": obj,
        "fixed_neighbor": {"instance_id": 273784, "point_m": contact.tolist(),
                           "obj_mm": locked_distance, "allowing_1_mm_seam_minimum_obj_mm": locked_distance-1},
        "fixed_red_106": {"point_m": red_point.tolist(), "obj_mm": red_distance},
    }
    (HERE / "checks.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
