from collections import defaultdict
import csv
from itertools import product
import json
import xml.etree.ElementTree as ET

import numpy as np

from check_inputs import STAGE, load_reference, ng
from fit_sections import LOWER_LIP, TOP_LIP, ray_x_batch, source_surfaces
from survey_source import STATIONS


def unit_normal(face):
    n = np.cross(face[1] - face[0], face[2] - face[0])
    return n / np.linalg.norm(n)


def angle(a, b):
    return float(np.degrees(np.arccos(np.clip(np.dot(a, b), -1, 1))))


def join_nodes():
    bins = defaultdict(list)
    tolerance = 3e-8

    def canonical(point):
        coordinate = point[1:]
        i, j = np.floor(coordinate / tolerance).astype(np.int64)
        for di, dj in product((-1, 0, 1), repeat=2):
            for prior in bins.get((i+di, j+dj), ()):
                if np.max(np.abs(coordinate-prior)) <= tolerance:
                    return tuple(prior)
        bins[i, j].append(coordinate)
        return tuple(coordinate)

    return canonical


def source_side_normal(surface, z):
    yz = np.array([[TOP_LIP - 1e-6, z]])
    index = int(np.argmax([ray_x_batch(t[None], yz)[0] for t in surface]))
    normal = unit_normal(surface[index])
    return normal * np.sign(normal[0])


def same_design_boundary(tag):
    _, a, b = tag
    for j, bounds in ((0, [LOWER_LIP, TOP_LIP]), (1, [STATIONS[0], STATIONS[-1]])):
        if any(abs(a[j] - coord) < 2e-6 and abs(b[j] - coord) < 2e-6 for coord in bounds):
            return True
    return False


def main():
    sections = json.loads((STAGE / "assembly_layout.json").read_text(encoding="utf-8"))
    skin = source_surfaces(load_reference())
    triangles = defaultdict(list)
    hard = []
    canonical = join_nodes()
    parts = {int(p.get("instanceId")): p for p in ET.parse(
        STAGE / "assembled_stage_working.na").findall("./ship/part")}
    for iid in sections["soft"]:
        vertices, faces = ng.mesh(parts[iid])
        for side, index in ((1, [4, 5]), (-1, [6, 7])):
            external = vertices * [side, 1, 1]
            for row in faces[index]:
                norm = unit_normal(external[row])
                norm *= np.sign(norm[0])
                for j, k in zip(row, np.roll(row, -1)):
                    a, b = sorted((external[j], external[k]), key=lambda p: (p[1], p[2]))
                    key = side, canonical(a), canonical(b)
                    triangles[key].append((a, b, norm))
                    if abs(a[1]-TOP_LIP) > 1e-8 or abs(b[1]-TOP_LIP) > 1e-8:
                        continue
                    mid = (a+b)/2
                    if not 64.96 <= mid[2] <= 89.10:
                        continue
                    inward = ray_x_batch(skin[side], np.array([[TOP_LIP+1e-6, mid[2]]]))[0]
                    if mid[0] - inward < 0.0001:
                        continue
                    mates = [face for face in faces if j in face and k in face and set(face) != set(row)]
                    assert len(mates) == 1
                    cap = unit_normal(external[mates[0]])
                    cap *= np.sign(cap[1])
                    raw = angle(source_side_normal(skin[side], mid[2]), [0, 1, 0])
                    model = angle(norm, cap)
                    hard.append((iid, side, a[2], b[2], raw, model, abs(model-raw)))
    maximum_angle, maximum_gap, unmatched = 0.0, 0.0, []
    for key, matching in triangles.items():
        if len(matching) == 1 and same_design_boundary(key):
            continue
        if len(matching) != 2:
            unmatched.append(key)
            continue
        (a,b,n), (c,d,m) = matching
        maximum_angle = max(maximum_angle, angle(n, m))
        maximum_gap = max(maximum_gap, np.linalg.norm(a-c)*1000, np.linalg.norm(b-d)*1000)
    assert hard and not unmatched, unmatched[:8]
    assert maximum_angle <= 5 and maximum_gap <= 1
    minimum_hard = min(v[5] for v in hard)
    assert minimum_hard >= 15
    print("soft max angle", maximum_angle, "gap mm", maximum_gap, "unmatched", len(unmatched))
    print("source ridge range", min(v[4] for v in hard), max(v[4] for v in hard),
          "native ridge range", minimum_hard, max(v[5] for v in hard),
          "max difference", max(v[6] for v in hard), "edges", len(hard))
    with (STAGE / "crease_readback.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["part", "side", "z_a_m", "z_b_m", "obj_angle_deg", "saved_angle_deg", "residual_deg"])
        writer.writerows(hard)
    (STAGE / "crease_readback.json").write_text(json.dumps(
        {"soft_angle_max": maximum_angle, "soft_gap_mm": maximum_gap, "unmatched": len(unmatched),
         "source_hard_min": min(v[4] for v in hard), "source_hard_max": max(v[4] for v in hard),
         "saved_hard_min": minimum_hard, "saved_hard_max": max(v[5] for v in hard),
         "hard_angle_residual_max": max(v[6] for v in hard), "hard_edges": len(hard)},
        indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
