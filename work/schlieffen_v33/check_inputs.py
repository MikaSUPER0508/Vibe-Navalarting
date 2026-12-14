from collections import Counter, defaultdict
import csv
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

STAGE = Path(__file__).parent
PROJECT = STAGE.parent.parent
HARNESS = Path.home() / "Documents/deepseek-harness/default-workspace/agy-schlieffen"
OBJ = HARNESS / "ref_obj/施里芬.obj"
sys.path.insert(0, str(PROJECT / "NavalArt_Agent_Kit/navalart-native-shipwright/scripts"))
import native_geometry as ng

GROUPS = (
    "gsb038_schlieffen_1944_bow_0",
    "gsb038_schlieffen_1944_midfront_254",
)
BOW_IDS = set(range(270473, 270534))
PARTNERS = (270027, 270028, 270043, 270045, 270047)


def load_reference():
    vertices = []
    face_ids = defaultdict(list)
    group = ""
    with OBJ.open(encoding="utf-8") as stream:
        for line in stream:
            if line.startswith("v "):
                vertices.append(tuple(map(float, line.split()[1:4])))
            elif line.startswith("o "):
                group = line.strip()[2:]
            elif line.startswith("f ") and group in GROUPS:
                face = [int(token.split("/")[0]) for token in line.split()[1:]]
                face = [i - 1 if i > 0 else len(vertices) + i for i in face]
                face_ids[group].extend((face[0], a, b) for a, b in zip(face[1:], face[2:]))
    vertices = np.asarray(vertices) * 15
    return {name: vertices[face_ids[name]] for name in GROUPS}


def ray_x(triangles, y, z):
    yz = triangles[:, :, 1:] - [y, z]
    rotated = np.roll(yz, -1, axis=1)
    areas = yz[:, :, 0] * rotated[:, :, 1] - yz[:, :, 1] * rotated[:, :, 0]
    total = areas.sum(axis=1)
    inside = ((areas >= -1e-10).all(axis=1) | (areas <= 1e-10).all(axis=1))
    inside &= np.abs(total) > 1e-10
    xs = (triangles[inside, :, 0] * np.roll(areas[inside], -1, axis=1)).sum(axis=1) / total[inside]
    return np.unique(xs.round(9))


def distance_to_mesh(triangles, point):
    # Minimum of valid orthogonal plane projections and finite edge projections.
    edge = np.roll(triangles, -1, axis=1) - triangles
    offsets = point - triangles
    ratio = np.clip((edge * offsets).sum(axis=2) / np.maximum((edge * edge).sum(axis=2), 1e-28), 0, 1)
    on_edge = triangles + ratio[:, :, None] * edge
    distances = np.linalg.norm(point - on_edge, axis=2)
    normal = np.cross(edge[:, 0], -edge[:, 2])
    normal_length = np.linalg.norm(normal, axis=1)
    valid = normal_length > 1e-14
    normal[valid] /= normal_length[valid, None]
    signed = (normal * offsets[:, 0]).sum(axis=1)
    projected = point - signed[:, None] * normal
    winding = (np.cross(edge, projected[:, None] - triangles) * normal[:, None]).sum(axis=2)
    valid &= (winding >= -1e-10).all(axis=1)
    return float(min(distances.min(), np.min(np.abs(signed[valid]), initial=np.inf)))


def baseline():
    root = ET.parse(STAGE / "input_v31.na").getroot()
    ship = root.find("ship")
    parts = {int(p.get("instanceId")): p for p in ship.findall("part")}
    print("part counts", len(ship.findall("part")), len(parts), Counter(p.get("id") for p in parts.values()).most_common(5))
    for group in root.findall(".//partGroups/group"):
        ids = {int(i) for i in group.get("ids", "").split(",") if i}
        print("group", group.get("name"), "members", len(ids), "replacement members", len(ids & BOW_IDS))
    print("replacement parts", len(BOW_IDS & parts.keys()))
    bad_vol, bad_fwd, bad_normal = [], [], []
    for iid, part in parts.items():
        if part.get("id") != "701":
            continue
        v, f = ng.mesh(part)
        if ng.volume(v, f) <= 0:
            bad_vol.append(iid)
        if v[:4, 2].mean() <= v[4:, 2].mean():
            bad_fwd.append(iid)
        front = v[f[:2]]
        if (np.cross(front[:, 1] - front[:, 0], front[:, 2] - front[:, 0])[:, 2] <= 0).any():
            bad_normal.append(iid)
    print("bad_vol", len(bad_vol), bad_vol[:30])
    print("bad_fwd", len(bad_fwd), bad_fwd[:30])
    print("bad_front_triangle_normal", len(bad_normal), bad_normal[:30])
    return parts


def seam_edges(parts):
    for iid in PARTNERS:
        vertices, _ = ng.mesh(parts[iid])
        for sign in (1, -1):
            if iid in (270027, 270028):
                ys = sorted(set(vertices[4:, 1]))
                edge = [p for p in vertices[4:] if sign * p[0] > 0]
                assert len(edge) == len(ys) == 2 and np.allclose(np.array(edge)[:, 2], 97.8)
            else:
                edge = [p for p in vertices if sign * p[0] > 0 and np.isclose(p[1], 5.5)]
                assert len(edge) == 2
            yield iid, sign, np.array(sorted(edge, key=lambda p: (p[2], p[1])))


def check_seams(parts, references):
    report = STAGE / "fixed_seams_v31.csv"
    fields = ["part", "side", "sample", "x_m", "y_m", "z_m", "obj_x_m",
              "x_error_mm", "obj_distance_mm", "min_error_with_1mm_snap_mm"]
    summaries = []
    with report.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        for iid, sign, edge in seam_edges(parts):
            errors = []
            for sample, fraction in enumerate(np.linspace(0, 1, 9)):
                point = edge[0] + fraction * (edge[1] - edge[0])
                x, y, z = point
                xs = ray_x(references[GROUPS[0]], y, z)
                outer = sign * max(sign * xs[sign * xs > 0])
                distance_mm = 1000 * min(distance_to_mesh(t, point) for t in references.values())
                lower_bound = max(0, distance_mm - 1)
                writer.writerow([iid, "starboard" if sign == 1 else "port", sample,
                                 *[f"{n:.9f}" for n in (*point, outer)],
                                 *[f"{n:.6f}" for n in (abs(x - outer) * 1000, distance_mm, lower_bound)]])
                errors.append(distance_mm)
            summaries.append((iid, sign, max(errors), int(np.argmax(errors)),
                              sum(error > 3 for error in errors)))
    return summaries


def outer_face(triangles, y, z):
    yz = np.array([y, z])
    candidate = ((triangles[:, :, 1:].min(axis=1) <= yz).all(axis=1)
                 & (triangles[:, :, 1:].max(axis=1) >= yz).all(axis=1))
    hits = ((float(x), i) for i in np.flatnonzero(candidate)
            for x in ray_x(triangles[i:i+1], y, z))
    x, index = max(hits)
    a, b, c = triangles[index]
    normal = np.cross(b - a, c - a)
    return x, index, normal / np.linalg.norm(normal)


def check_reference_knuckles(triangles):
    z = 93.195
    out = STAGE / "reference_knuckles.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["z_m", "reference_y_m", "below_y_m", "above_y_m",
                         "below_obj_x_m", "above_obj_x_m", "below_triangle_0based",
                         "above_triangle_0based", "normal_angle_deg"])
        for y in (4.8797, 5.0250, 5.4795, 5.5000):
            below, above = y - 0.002, y + 0.002
            x0, i0, n0 = outer_face(triangles, below, z)
            x1, i1, n1 = outer_face(triangles, above, z)
            angle = np.degrees(np.arccos(np.clip(np.dot(n0, n1), -1, 1)))
            writer.writerow([f"{z:.3f}", *[f"{v:.6f}" for v in (y, below, above, x0, x1)],
                             i0, i1, f"{angle:.6f}"])
            print(f"reference Z={z:.3f} Y={y:.4f}: {angle:.6f} degrees, triangles {i0}/{i1}")


if __name__ == "__main__":
    np.set_printoptions(precision=8, suppress=True)
    parts = baseline()
    references = load_reference()
    for name, triangles in references.items():
        print("OBJ ×15", name, len(triangles), triangles.min(axis=(0, 1)), triangles.max(axis=(0, 1)))
    for iid, sign, worst, sample, failures in check_seams(parts, references):
        print(f"#{iid} side={sign:+} max OBJ distance={worst:.6f} mm at sample {sample}/8;"
              f" {failures}/9 points beyond the 3 mm combined tolerance")
    check_reference_knuckles(references[GROUPS[0]])
