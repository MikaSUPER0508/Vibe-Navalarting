import csv
import sys

import numpy as np

from check_inputs import STAGE, load_reference, ray_x
from survey_source import STATIONS, components, local_shell

sys.path.insert(0, str(STAGE.parent / "schlieffen_v12_fairing"))
from fair_curves import hermite, slopes

TOP_LIP = 5.4795
LOWER_LIP = 3.0795


def ray_x_batch(triangles, yz):
    """Evaluate +X ray intersections from vectors of fixed Y and Z."""
    base = triangles[:, 0]
    a, b = triangles[:, 1] - base, triangles[:, 2] - base
    d = a[:, 1] * b[:, 2] - a[:, 2] * b[:, 1]
    d_safe = np.where(np.abs(d) > 1e-13, d, 1)
    my = yz[:, None, 0] - base[:, 1]
    mz = yz[:, None, 1] - base[:, 2]
    u = (my * b[:, 2] - mz * b[:, 1]) / d_safe
    v = (a[:, 1] * mz - a[:, 2] * my) / d_safe
    valid = (u >= -1e-8) & (v >= -1e-8) & (u + v <= 1 + 1e-8)
    valid &= np.abs(d) > 1e-13
    return np.max(np.where(valid, base[:, 0] + u * a[:, 0] + v * b[:, 0], -np.inf), axis=1)


def source_surfaces(reference):
    """Weld each side's main hull from the two named OBJ objects."""
    surfaces = {}
    for side in (1, -1):
        axes = np.array([side, 1, 1])
        triangles = local_shell({name: part * axes for name, part in reference.items()})
        surfaces[side] = components(triangles)[0]
    return surfaces


def station_intersector(triangles, z):
    keep = (triangles[:, :, 2].min(axis=1) <= z + 1e-10) & (triangles[:, :, 2].max(axis=1) >= z - 1e-10)
    at_station = triangles[keep]

    def intersection(y):
        # Use the limit from inside the plate at the lower horizontal ledge.
        inset = y + 1e-7 if abs(y - LOWER_LIP) < 1e-9 else y
        hits = ray_x(at_station, inset, z)
        if not len(hits):
            raise ValueError(f"No source hull at Y={y:.6f}, Z={z:.6f}")
        return float(hits[-1])

    return intersection


def section_samples(surfaces, z, y_values):
    y = np.where(np.abs(y_values - LOWER_LIP) < 1e-9, y_values + 1e-7, y_values)
    yz = np.c_[y, np.full(len(y), z)]
    values = []
    for triangles in surfaces.values():
        keep = (triangles[:, :, 2].min(axis=1) <= z + 1e-9) & (triangles[:, :, 2].max(axis=1) >= z - 1e-9)
        x = ray_x_batch(triangles[keep], yz)
        if not np.isfinite(x).all():
            raise ValueError(f"Missing source ray at Z={z:.6f}")
        values.append(x)
    return np.vstack(values)


def cubic(y, x, targets, end_tangents):
    d = slopes(y, x)
    d[0], d[-1] = end_tangents
    selected = np.clip(np.searchsorted(y, targets) - 1, 0, len(y) - 2)
    length = y[selected + 1] - y[selected]
    return hermite(x[selected], x[selected + 1], d[selected], d[selected + 1],
                   (targets - y[selected]) / length, length)


def fit_profile(y, source, error_goal=0.0007):
    """Keep the two source edges fixed and refine the soft cubic where needed."""
    tangents = (source[1] - source[0]) / (y[1] - y[0]), (source[-1] - source[-2]) / (y[-1] - y[-2])
    knots = np.linspace(0, len(y) - 1, 9).round().astype(int)
    fitted = cubic(y[knots], source[knots], y, tangents)
    difference = np.abs(fitted - source)
    while difference.max() > error_goal:
        split = int(np.argmax(difference))
        if split in knots:
            raise ValueError("Cubic missed a fixed source knot")
        knots = np.sort(np.r_[knots, split])
        fitted = cubic(y[knots], source[knots], y, tangents)
        difference = np.abs(fitted - source)
    return knots, fitted, tangents


def main():
    surfaces = source_surfaces(load_reference())
    y = np.linspace(LOWER_LIP, TOP_LIP, 1201)
    mids = (y[1:] + y[:-1]) * 0.5
    with (STAGE / "station_splines.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["z_m", "y_m", "obj_starboard_half_width_m", "obj_port_half_width_m",
                         "spline_half_width_m", "spline_knot", "max_side_error_mm"])
        worst = 0.0
        for z in sorted(set(STATIONS) | {82.464}):
            source = section_samples(surfaces, z, y)
            symmetric = source.mean(axis=0)
            knots, fitted, tangents = fit_profile(y, symmetric)
            mid_x = cubic(y[knots], symmetric[knots], mids, tangents)
            raw_mid = section_samples(surfaces, z, mids)
            dense_error = np.abs(source - fitted).max(axis=0) * 1000
            mid_error = np.abs(raw_mid - mid_x).max() * 1000
            worst = max(worst, dense_error.max(), mid_error)
            for i, (yy, xx) in enumerate(zip(y, fitted)):
                writer.writerow([f"{z:.6f}", f"{yy:.9f}", f"{source[0, i]:.9f}",
                                 f"{source[1, i]:.9f}", f"{xx:.9f}", int(i in knots),
                                 f"{dense_error[i]:.6f}"])
            print(f"Z={z:8.3f}: cubic nodes {len(knots):2d}, "
                  f"dense {dense_error.max():.3f} mm, midpoint {mid_error:.3f} mm,"
                  f" OBJ sides difference {np.max(np.abs(source[0]-source[1]))*1000:.3f} mm")
    print(f"Maximum spline deviation against either OBJ side: {worst:.6f} mm")


if __name__ == "__main__":
    main()
