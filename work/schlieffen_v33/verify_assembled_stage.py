import csv
import json
import xml.etree.ElementTree as ET

import numpy as np

from assemble_stage import BOTTOM
from check_inputs import BOW_IDS, PARTNERS, STAGE, distance_to_mesh, load_reference, ng
from check_remaining_constraints import lower_edges
from fit_sections import LOWER_LIP, TOP_LIP, ray_x_batch, source_surfaces
from upper_neighbors import UPPER_IDS

ALLOWED = BOW_IDS | set(PARTNERS) | {1237, 11911, 11912, 11913, 11914, 11921, 270041}


def actual_exterior_grid(vertices, faces, sign):
    indices = [4, 5] if sign == 1 else [6, 7]
    outer = vertices[faces[indices]] * [sign, 1, 1]
    normal_x = np.cross(outer[:, 1] - outer[:, 0], outer[:, 2] - outer[:, 0])[:, 0]
    if normal_x[0] * normal_x[1] <= 0:
        raise ValueError(f"Folded native exterior triangles: {outer.tolist()}")
    # A 9×9 parametric grid on each native triangle includes both faces of
    # the saved diagonal even on very slender panels around a source knuckle.
    u, v = [mesh.ravel() for mesh in np.meshgrid(np.linspace(0, 1, 9), np.linspace(0, 1, 9))]
    bary = np.c_[(1-u)*(1-v), u, (1-u)*v]
    return np.concatenate([bary @ triangle for triangle in outer])


def reference_error(triangles, points, region):
    low, high = points.min(axis=0), points.max(axis=0)
    bounded = ((triangles.min(axis=1) <= high + 0.25) &
               (triangles.max(axis=1) >= low - 0.25)).all(axis=1)
    actual = triangles[bounded]
    if region == "lower":
        return max(distance_to_mesh(actual, point) for point in points) * 1000
    yz = points[:, 1:].copy()
    yz[np.isclose(yz[:, 0], LOWER_LIP, rtol=0, atol=1e-8), 0] += 1e-7
    if region == "upper":
        # The inboard vertical wall meets the horizontal shelf on its
        # inner edge. The outward ray exactly on the shelf would hit its
        # separate, outboard hard edge.
        inner_fold = np.isclose(yz[:, 0], TOP_LIP, rtol=0, atol=1e-8) & (yz[:, 1] <= 89.10 + 1e-8)
        yz[inner_fold, 0] += 1e-7
    source = ray_x_batch(actual, yz)
    if not np.isfinite(source).all():
        raise ValueError("Missing reference ray after assembled save readback")
    return float(np.max(np.abs(points[:, 0] - source))) * 1000


def verify_geometry(parts, ref, regions):
    path = STAGE / "assembled_deviation_readback.csv"
    maxima = {}
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["instance_id", "region", "samples_per_side", "max_mm", "check"])
        for region in ("soft", "upper", "lower"):
            results = []
            for iid in regions[region]:
                v, f = ng.mesh(parts[iid])
                measured = [reference_error(ref[sign], actual_exterior_grid(v, f, sign), region)
                            for sign in (1, -1)]
                error = max(measured)
                results.append((error, iid))
                writer.writerow([iid, region, 162, f"{error:.6f}", error <= 2])
            maxima[region] = max(results)
            print(region, "worst", max(results), "above tolerance", sum(error > 2 for error, _ in results))
            assert max(results)[0] <= 2, region
    return maxima


def distance_to_segments(points, segments):
    edge = segments[:, 1] - segments[:, 0]
    offset = points[:, None] - segments[:, 0]
    parameter = ((offset * edge).sum(axis=2) / (edge * edge).sum(axis=1)).clip(0, 1)
    return np.linalg.norm(offset - parameter[:, :, None] * edge, axis=2).min(axis=1)


def lip_upper_edges(parts):
    for iid in (270043, 270045, 270047):
        p, _ = ng.mesh(parts[iid])
        y = np.isclose(p[:, 1], 5.5, rtol=0, atol=1e-8)
        for side in (-1, 1):
            yield p[y & (side * p[:, 0] > 0)]


def upper_seam(parts, region):
    fixed = np.array(list(lip_upper_edges(parts)))
    source_nodes = []
    for iid in region["upper"]:
        v, _ = ng.mesh(parts[iid])
        source_nodes.extend(v[np.isclose(v[:, 1], 5.5, rtol=0, atol=1e-8)])
    source_nodes = np.unique(np.round(source_nodes, 8), axis=0)
    source_nodes = source_nodes[source_nodes[:, 2] >= 90.130 - 1e-7]
    delta = distance_to_segments(source_nodes, fixed)
    print("approved upper neighbours max 3D edge delta mm", delta.max()*1000)
    print("approved upper neighbours interior edge subdivisions", np.count_nonzero(
        np.min(np.linalg.norm(source_nodes[:, None] - fixed.reshape(-1, 3), axis=2), axis=1) > 0.001))


def transition_seam(parts, region, source):
    lower = []
    for iid in region["upper"]:
        vertices, _ = ng.mesh(parts[iid])
        take = np.isclose(vertices[:, 1], 5.5) & (vertices[:, 0] > 0)
        lower.extend(vertices[take])
    lower = np.unique(np.round(lower, 8), axis=0)
    lower = lower[(lower[:, 2] >= 89.100 - 1e-7) & (lower[:, 2] <= 90.130 + 1e-7)]
    old, _ = ng.mesh(parts[270041])
    fixed = old[np.isclose(old[:, 1], 5.5) & (old[:, 0] > 0)]
    fixed = fixed[np.argsort(fixed[:, 2])]
    step = distance_to_segments(lower, fixed[None, :, :]) * 1000
    old_x = np.interp(lower[:, 2], fixed[:, 2], fixed[:, 0])
    results = np.zeros(len(lower))
    for i, (point, x) in enumerate(zip(lower, old_x)):
        results[i] = distance_to_mesh(source, [x, point[1], point[2]]) * 1000
    with (STAGE / "transition_seam_270041.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["z_m", "y_m", "candidate_x_m", "fixed_x_m",
                         "candidate_to_fixed_mm", "fixed_to_obj_mm"])
        writer.writerows([z, y, x, frozen, d, obj] for (x, y, z), frozen, d, obj in
                         zip(lower, old_x, step, results))
    print("locked #270041 contact: assembled separation", step.max(), "mm",
          "nearest source", results.max(), "mm")


def float32_readback(parts):
    degenerate, wrong_forward = [], []
    for iid, part in parts.items():
        if part.get("id") != "701":
            continue
        v, f = ng.mesh(part)
        v = v.astype(np.float32).astype(float)
        if ng.volume(v, f) <= 0 or len(np.unique(v, axis=0)) != 8:
            degenerate.append(iid)
        front = v[f[:2]]
        if (v[:4, 2].mean() <= v[4:, 2].mean() or
            (np.cross(front[:, 1]-front[:, 0], front[:, 2]-front[:, 0])[:, 2] <= 0).any()):
            wrong_forward.append(iid)
    print("float32-coordinate check: degenerate", degenerate[:40], "count", len(degenerate),
          "front normal", wrong_forward[:40], "count", len(wrong_forward))
    assert not degenerate and not wrong_forward


def border_points(parts, ids, axis, bound, side):
    result = []
    for iid in ids:
        v, _ = ng.mesh(parts[iid])
        is_bound = np.isclose(v[:, axis], bound, rtol=0, atol=1e-8)
        result.extend(v[is_bound & (side * v[:, 0] > 0)])
    return np.unique(np.round(result, 8), axis=0)


def end_and_bottom_checks(parts, regions, ref):
    shell = [*regions["soft"], *regions["lower"], *regions["upper"]]
    maximum = {"ends_mm": 0.0, "lower_mm": 0.0, "ridge_mm": 0.0}
    for side in (1, -1):
        for z, lim_y in ((36.63, 5.39), (97.8, 5.5)):
            active = shell if z > 40 else regions["soft"]
            required = border_points(parts, active, 2, z, side)
            required = required[required[:, 1] <= lim_y + 1e-7]
            anchor = border_points(parts, regions["ends"], 2, z, side)
            gap = np.linalg.norm(required[:, None] - anchor, axis=2).min(axis=1)
            maximum["ends_mm"] = max(maximum["ends_mm"], gap.max()*1000)
        frozen = np.array([edge for _, sign, edge in lower_edges(parts.values()) if sign == side])
        active = border_points(parts, regions["lower"], 1, BOTTOM, side)
        maximum["lower_mm"] = max(maximum["lower_mm"], distance_to_segments(active, frozen).max()*1000)
        upper = border_points(parts, regions["soft"], 1, TOP_LIP, side)
        hard = upper[(upper[:, 2] >= 64.960 - 1e-8) & (upper[:, 2] <= 89.100 + 1e-8)]
        hard = hard[np.argsort(hard[:, 2])]
        samples = np.unique(np.concatenate([np.linspace(a, b, 9) for a, b in zip(hard, hard[1:])]), axis=0)
        outer = ray_x_batch(ref[side], samples[:, 1:])
        error = abs(outer - side * samples[:, 0])
        maximum["ridge_mm"] = max(maximum["ridge_mm"], error.max()*1000)
    print("boundary maxima", maximum)
    assert maximum["ends_mm"] <= 1 and maximum["lower_mm"] <= 1 and maximum["ridge_mm"] <= 0.5
    return maximum


def verify_upper_contacts(parts, before, regions):
    results = {}
    for old in UPPER_IDS:
        ids = regions["upper_contacts"][str(old)]
        original, original_faces = ng.mesh(before[old])
        a, b = original[:, 2].min(), original[:, 2].max()
        error = 0
        for side in (-1, 1):
            cap = border_points(parts, regions["upper"], 1, 5.5, side)
            cap = cap[(cap[:, 2] >= a-1e-7) & (cap[:, 2] <= b+1e-7)]
            achieved = border_points(parts, ids, 1, 5.5, side)
            assert cap.shape == achieved.shape, (old, cap.shape, achieved.shape)
            d = np.linalg.norm(cap - achieved, axis=1) * 1000
            error = max(error, d.max())
            assert np.array_equal(cap, achieved), f"{old} lower contact has an unpaired node"
            far = border_points(parts, ids, 1, 6.63, side)
            correct = original[(original[:, 0]*side > 0) & np.isclose(original[:, 1], 6.63)]
            assert {tuple(p.round(8)) for p in correct} == {tuple(p) for p in far}
        source = original[original_faces[[6, 7]]]
        updated = [ng.mesh(parts[iid]) for iid in ids]
        field = np.concatenate([v[f[[4, 5]]] for v, f in updated])
        y, z = np.meshgrid(np.linspace(5.8, 6.63, 41), np.linspace(a, b, 41))
        q = np.c_[y.ravel(), z.ravel()]
        change = float(np.abs(ray_x_batch(source, q) - ray_x_batch(field, q)).max() * 1000)
        assert change < 1e-4
        results[old] = {"contact_mm": error, "nodes_per_side": len(cap), "preserved_mm": change}
        print("upper contact", old, results[old])
    return results


def main():
    ref = source_surfaces(load_reference())
    base = ET.parse(STAGE / "input_v31.na").findall("./ship/part")
    before = {int(p.get("instanceId")): p for p in base}
    read = ET.parse(STAGE / "assembled_stage_working.na").findall("./ship/part")
    parts = {int(p.get("instanceId")): p for p in read}
    assert len(parts) == len(read)
    for iid in before.keys() - ALLOWED:
        assert ET.tostring(parts[iid]) == ET.tostring(before[iid]), iid
    regions = json.loads((STAGE / "assembly_layout.json").read_text(encoding="utf-8"))
    max_error = verify_geometry(parts, ref, regions)
    contacts = verify_upper_contacts(parts, before, regions)
    borders = end_and_bottom_checks(parts, regions, ref)
    float32_readback(parts)
    print("parts outside the authorized changes match", len(before.keys() - ALLOWED))
    (STAGE / "assembled_readback.json").write_text(
        json.dumps({"parts": len(parts), "max_error_mm": max_error, "upper_contacts": contacts,
                    "borders": borders}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
