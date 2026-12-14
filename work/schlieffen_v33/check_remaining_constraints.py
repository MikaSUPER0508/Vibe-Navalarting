import csv
import xml.etree.ElementTree as ET

import numpy as np

from check_inputs import BOW_IDS, PARTNERS, STAGE, distance_to_mesh, load_reference, ng, ray_x

BOTTOM_Y = 3.0775
Z_START, Z_END = 36.630, 97.800


def lower_edges(parts):
    for part in parts:
        iid = int(part.get("instanceId"))
        if part.get("id") != "701" or iid in BOW_IDS or iid in PARTNERS:
            continue
        vertices, _ = ng.mesh(part)
        if not np.isclose(vertices[:, 1].max(), BOTTOM_Y, rtol=0, atol=1e-7):
            continue
        for side in (1, -1):
            on_top = np.isclose(vertices[:, 1], BOTTOM_Y, rtol=0, atol=1e-7)
            edge = vertices[on_top & (vertices[:, 0] * side > 5)]
            if len(edge) != 2:
                continue
            edge = edge[np.argsort(edge[:, 2])]
            if edge[0, 2] <= Z_END + 1e-8 and edge[1, 2] >= Z_START - 1e-8:
                yield iid, side, edge


def check_frozen_lower_edges(triangles):
    parts = ET.parse(STAGE / "input_v31.na").findall("./ship/part")
    bounds_min, bounds_max = triangles.min(axis=1), triangles.max(axis=1)
    failures = {}
    with (STAGE / "frozen_lower_contacts.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["part", "side", "x_m", "y_m", "z_m", "obj_x_m", "obj_distance_mm",
                         "min_error_with_1mm_snap_mm"])
        for iid, side, edge in lower_edges(parts):
            a, b = edge
            start = np.clip(Z_START, a[2], b[2])
            end = np.clip(Z_END, a[2], b[2])
            count = 1 if np.isclose(start, end, rtol=0, atol=1e-8) else 17
            for z in np.linspace(start, end, count):
                x = np.interp(z, edge[:, 2], edge[:, 0])
                p = np.array([x, BOTTOM_Y, z])
                # Outside this box no point can be closer than 0.5 m.
                keep = ((bounds_min <= p + 0.5).all(axis=1) & (bounds_max >= p - 0.5).all(axis=1))
                local = triangles[keep]
                dist_mm = distance_to_mesh(local, p) * 1000
                assert dist_mm < 500
                hits = ray_x(local, BOTTOM_Y, z)
                x_obj = side * max(side * hits[side * hits > 0])
                writer.writerow([iid, side, *[f"{n:.9f}" for n in (*p, x_obj)],
                                 f"{dist_mm:.6f}", f"{max(dist_mm-1, 0):.6f}"])
                if dist_mm > 3:
                    failures[iid] = max(failures.get(iid, 0), dist_mm)
    for iid, error in sorted(failures.items()):
        print(f"frozen #{iid}: source distance {error:.6f} mm, minimum with 1-mm contact {error-1:.6f} mm")


def check_required_station_chord(triangles):
    # Use the two welded source edges meeting at Z=82.464 on the outer top lip.
    nodes = np.array([[11.6295, 5.4795, 73.2645],
                      [10.6395, 5.4795, 82.464],
                      [9.7695, 5.4795, 89.100]])
    edges = np.stack([triangles, np.roll(triangles, -1, axis=1)], axis=2).reshape(-1, 2, 3)
    for a, b in zip(nodes, nodes[1:]):
        forward = np.isclose(edges, [a, b], rtol=0, atol=1e-8).all(axis=(1, 2))
        reverse = np.isclose(edges, [b, a], rtol=0, atol=1e-8).all(axis=(1, 2))
        assert (forward | reverse).any()
    y = nodes[0, 1]
    a, b = [np.array([np.interp(z, nodes[:, 2], nodes[:, 0]), y, z]) for z in (82.110, 86.364)]
    knot = nodes[1]
    edge = b - a
    closest = a + edge * np.clip(np.dot(knot - a, edge) / np.dot(edge, edge), 0, 1)
    offset_mm = np.linalg.norm(knot - closest) * 1000
    print(f"OBJ lip at {knot.tolist()}: distance to required-station chord {offset_mm:.6f} mm")


def check_aft_contact(triangles):
    part = ET.parse(STAGE / "input_v31.na").find("./ship/part[@instanceId='1237']")
    points, _ = ng.mesh(part)
    path = STAGE / "frozen_aft_contact.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["part", "side", "x_m", "y_m", "z_m", "obj_distance_mm",
                         "min_error_with_1mm_snap_mm"])
        for side in (1, -1):
            on_face = np.isclose(points[:, 2], Z_START, rtol=0, atol=1e-7)
            edge = sorted(points[on_face & (points[:, 0] * side > 0)], key=lambda p: p[1])
            for point in np.linspace(*edge, 9):
                distance = distance_to_mesh(triangles, point) * 1000
                writer.writerow([1237, side, *[f"{n:.8f}" for n in point],
                                 f"{distance:.6f}", f"{max(0, distance - 1):.6f}"])


if __name__ == "__main__":
    reference = load_reference()
    triangles = np.concatenate(list(reference.values()))
    check_frozen_lower_edges(triangles)
    check_required_station_chord(triangles)
    check_aft_contact(triangles)
