import csv
import sys
import xml.etree.ElementTree as ET

import numpy as np

from check_inputs import STAGE, load_reference, ng
from fit_sections import LOWER_LIP, TOP_LIP, cubic, fit_profile, ray_x_batch, section_samples, source_surfaces
from survey_source import STATIONS

SOFT_FIRST_Z, SOFT_LAST_Z = 91.660, 97.800
MIN_BANDS = 8


def native_corners(z_a, z_b, lo_y, hi_y, widths):
    (a_low, a_high), (b_low, b_high) = widths
    return [(-b_low, lo_y, z_b), (b_low, lo_y, z_b),
            (-b_high, hi_y, z_b), (b_high, hi_y, z_b),
            (-a_low, lo_y, z_a), (a_low, lo_y, z_a),
            (-a_high, hi_y, z_a), (a_high, hi_y, z_a)]


def shared_y_nodes(y, curve):
    indices = np.linspace(0, len(y) - 1, MIN_BANDS + 1).round().astype(int)
    while True:
        panels = np.array([np.interp(y, y[indices], section[indices]) for section in curve])
        worst = np.abs(panels - curve).max(axis=0)
        if worst.max() <= 0.00065:
            return indices
        indices = np.sort(np.r_[indices, int(np.argmax(worst))])


def fitting_curves(surfaces, z, y, stable):
    profiles = [section_samples(surfaces, zz, y).mean(axis=0) for zz in z]
    fittings = [fit_profile(y, values) for values in profiles]
    if not stable:
        return [fitted for _, fitted, _ in fittings]
    common = np.unique(np.concatenate([nodes for nodes, _, _ in fittings]))
    smooth = []
    for raw, (_, _, slope) in zip(profiles, fittings):
        curve = cubic(y[common], raw[common], y, slope)
        # Round raw soft-surface facet transitions with the same filter at all Z.
        # Odd reflection pins both physical lip edges exactly.
        for radius in range(9, 0, -1):
            padded = np.pad(curve, radius, mode="reflect", reflect_type="odd")
            candidate = np.convolve(padded, np.ones(2 * radius + 1) / (2 * radius + 1), mode="valid")
            if np.max(np.abs(candidate - raw)) <= 0.0009:
                curve = candidate
                break
        smooth.append(curve)
    return smooth


def diagonal(vertices, reference):
    v = np.asarray(vertices)
    y = v[0, 1] + (v[2, 1] - v[0, 1]) * np.array([0.25, 0.5, 0.75])
    z = v[4, 2] + (v[0, 2] - v[4, 2]) * np.array([0.25, 0.5, 0.75])
    qy, qz = np.meshgrid(y, z)
    q = np.c_[qy.ravel(), qz.ravel()]
    source = ray_x_batch(reference, q)
    rotated = v[[3, 2, 1, 0, 7, 6, 5, 4]]
    native = [
        v[ng.F[[4, 5]]],
        rotated[ng.F[[6, 7]]],
    ]
    errors = [np.max(np.abs(ray_x_batch(triangles, q) - source)) for triangles in native]
    return rotated if errors[1] + 1e-9 < errors[0] else v


def build(surfaces, z, prefix):
    y = np.linspace(LOWER_LIP, TOP_LIP, 1201)
    stable = prefix == "full_soft_shell"
    curves = fitting_curves(surfaces, z, y, stable)
    selected = shared_y_nodes(y, np.array(curves))
    nodes = y[selected]
    widths = np.array(curves)[:, selected]
    root = ET.Element("root")
    ship = ET.SubElement(root, "ship", description="Schlieffen V33 local soft-shell proof")
    parts = {}
    iid = 1
    for iz, (z_a, z_b) in enumerate(zip(z, z[1:])):
        raw = surfaces[1]
        sub = raw[(raw[:, :, 2].min(axis=1) <= z_b) & (raw[:, :, 2].max(axis=1) >= z_a)]
        for iy, (lo_y, hi_y) in enumerate(zip(nodes, nodes[1:])):
            corners = native_corners(z_a, z_b, lo_y, hi_y, widths[iz:iz + 2, iy:iy + 2])
            if stable:
                corners = diagonal(corners, sub)
            part = ng.make_vertex_hull(iid, corners, color="6B777B", armor=16, decimals=9)
            ship.append(part)
            parts[iid] = (iz, iy)
            iid += 1
    working = STAGE / f"{prefix}_working.na"
    ET.ElementTree(root).write(working, encoding="utf-8")
    return working, z, nodes, parts


def verify(path, z, y, layout, surfaces, prefix):
    readback = ET.parse(path).findall("./ship/part")
    assert len(readback) == len(layout)
    edges = {}
    matches = []
    angles = []
    worst = 0.0
    rows = []
    failed_spans = set()
    for part in readback:
        iid = int(part.get("instanceId"))
        iz, iy = layout[iid]
        vertices, faces = ng.mesh(part)
        assert ng.volume(vertices, faces) > 0
        assert vertices[:4, 2].mean() > vertices[4:, 2].mean()
        triangulated = vertices[faces]
        native_err = []
        sample_y, sample_z = np.meshgrid(np.linspace(y[iy], y[iy + 1], 9),
                                         np.linspace(z[iz], z[iz + 1], 9))
        q = np.c_[sample_y.ravel(), sample_z.ravel()]
        q_reference = q.copy()
        q_reference[np.isclose(q[:, 0], LOWER_LIP, atol=1e-9, rtol=0), 0] += 1e-7
        standard = vertices[0, 0] < 0
        exterior = ((1, [4, 5]), (-1, [6, 7])) if standard else ((1, [6, 7]), (-1, [4, 5]))
        for side, indices in exterior:
            outer = triangulated[indices] * [side, 1, 1]
            obj = surfaces[side]
            lo, hi = obj[:, :, 1:].min(axis=1), obj[:, :, 1:].max(axis=1)
            visible = ((lo <= q_reference.max(axis=0) + 1e-9) &
                       (hi >= q_reference.min(axis=0) - 1e-9)).all(axis=1)
            native_sample = ray_x_batch(outer, q)
            source_sample = ray_x_batch(obj[visible], q_reference)
            if not np.isfinite(native_sample).all() or not np.isfinite(source_sample).all():
                raise ValueError(f"Missing ray for part {iid}, side {side}")
            native_err.append(float(np.max(np.abs(native_sample - source_sample))) * 1000)
            for triangle in outer:
                normal = np.cross(triangle[1] - triangle[0], triangle[2] - triangle[0])
                normal /= np.linalg.norm(normal)
                if normal[0] < 0:
                    normal *= -1
                for a, b in zip(triangle, np.roll(triangle, -1, axis=0)):
                    a, b = sorted((a, b), key=lambda p: (p[1], p[2]))
                    key = (side, *[tuple(np.round(p[1:], 8)) for p in (a, b)])
                    if key in edges:
                        other_a, other_b, other_normal = edges.pop(key)
                        matches.append(max(np.linalg.norm(a-other_a), np.linalg.norm(b-other_b)) * 1000)
                        angle = np.degrees(np.arccos(np.clip(np.dot(normal, other_normal), -1, 1)))
                        angles.append((float(angle), key, tuple(normal), tuple(other_normal)))
                    else:
                        edges[key] = a, b, normal
        error = max(native_err)
        worst = max(worst, error)
        if error > 2:
            failed_spans.add(iz)
        rows.append([iid, z[iz], z[iz + 1], y[iy], y[iy + 1], f"{error:.6f}"])
    with (STAGE / f"{prefix}_readback.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["part", "z_a_m", "z_b_m", "y_lo_m", "y_hi_m", "max_obj_error_mm"])
        writer.writerows(rows)
    print("stations", z.tolist())
    print("parts", len(readback), "bands", len(y) - 1)
    maximum_angle = max(angles)
    print(f"worst 9x9 deviation {worst:.6f} mm, "
          f"matched edge {max(matches):.6f} mm, face angle {maximum_angle[0]:.6f} deg")
    print("angle location", maximum_angle[1:])
    return failed_spans


if __name__ == "__main__":
    source = source_surfaces(load_reference())
    extra = np.unique(source[1][:, :, 2])
    full = "--whole" in sys.argv
    primary = STATIONS if full else [SOFT_FIRST_Z, 94.730, SOFT_LAST_Z]
    prefix = "full_soft_shell" if full else "soft_patch"
    # A source feature within submicron rounding of a prescribed station is the same station.
    extra = np.array([t for t in extra if primary[0] < t < primary[-1] and
                      np.min(np.abs(np.array(primary) - t)) > 1e-6])
    z = np.unique(np.r_[primary, extra])
    for _ in range(3 if full else 5):
        failed = verify(*build(source, z, prefix), source, prefix)
        if not failed:
            break
        z = np.sort(np.r_[z, [(z[i] + z[i + 1]) * 0.5 for i in sorted(failed)]])
