import csv
import xml.etree.ElementTree as ET

import numpy as np

from check_inputs import STAGE, distance_to_mesh, load_reference, ng, ray_x
from fit_sections import LOWER_LIP, source_surfaces

SEAM_Z, FAR_Z = 97.8, 99.2
CONTACT = (270027, 270028)


def section_corners(triangles, z=SEAM_Z):
    """Break heights from the actual OBJ triangles crossing the contact plane."""
    points = []
    for t in triangles:
        for a, b in zip(t, np.roll(t, -1, axis=0)):
            if (a[2] - z) * (b[2] - z) < 0:
                projected = a + (b - a) * (z - a[2]) / (b[2] - a[2])
                if LOWER_LIP + 1e-7 < projected[1] < 5.5:
                    points.append(projected[1])
    return np.unique(np.round(points, 9))


def get_seam(triangles, lower, upper):
    explicit = section_corners(triangles)
    levels = list(np.r_[lower, explicit[(lower < explicit) & (explicit < upper)], upper])
    if lower < LOWER_LIP < upper:
        # The real ledge is horizontal. This 20-micrometre vertical separation
        # keeps the two outer vertices distinct while preserving the ledge.
        levels.extend([LOWER_LIP - 0.00001, LOWER_LIP + 0.00001])
        levels.sort()
    if len(levels) % 2 == 1:
        segment = int(np.argmax(np.diff(levels)))
        levels.insert(segment + 1, (levels[segment] + levels[segment + 1]) / 2)
    return np.array([[max(ray_x(triangles, y, SEAM_Z)), y, SEAM_Z] for y in levels])


def full_width(front_low, front_high, aft_high, aft_low):
    flipped = np.array([-1, 1, 1])
    return [front_low * flipped, front_low, front_high * flipped, front_high,
            aft_low * flipped, aft_low, aft_high * flipped, aft_high]


def main():
    surfaces = source_surfaces(load_reference())
    source = surfaces[1]
    ship_tree = ET.parse(STAGE / "input_v31.na")
    root = ET.Element("root")
    ship = ET.SubElement(root, "ship", description="V33 contact-fit proof at Z97.80")
    legacy = {}
    mapping = []
    key = 1
    for iid in CONTACT:
        original = ship_tree.find(f"./ship/part[@instanceId='{iid}']")
        corners, _ = ng.mesh(original)
        far = sorted(corners[(corners[:, 0] > 0) & np.isclose(corners[:, 2], FAR_Z)], key=lambda p: p[1])
        legacy[iid] = np.array(far)
        seam = get_seam(source, far[0][1], far[1][1])
        for j in range(0, len(seam) - 2, 2):
            vertices = full_width(far[0], seam[j + 2], seam[j + 1], seam[j])
            ship.append(ng.make_vertex_hull(key, vertices, color="6B777B", armor=16, decimals=9))
            mapping.append((key, iid))
            key += 1
        vertices = full_width(far[0], far[1], seam[-1], seam[-2])
        ship.append(ng.make_vertex_hull(key, vertices, color="6B777B", armor=16, decimals=9))
        mapping.append((key, iid))
        key += 1

    outfile = STAGE / "forward_collars_working.na"
    ET.ElementTree(root).write(outfile, encoding="utf-8")
    actual = ET.parse(outfile).findall("./ship/part")
    assert [int(p.get("instanceId")) for p in actual] == [i for i, _ in mapping]
    result = []
    far_readback = {iid: set() for iid in CONTACT}
    for part, (iid, old) in zip(actual, mapping):
        vertices, faces = ng.mesh(part)
        vol = ng.volume(vertices, faces)
        assert vol > 0
        assert len(np.unique(vertices, axis=0)) == 8
        front = vertices[faces[:2]]
        assert (np.cross(front[:, 1] - front[:, 0], front[:, 2] - front[:, 0])[:, 2] > 0).all()
        assert vertices[:4, 2].mean() > vertices[4:, 2].mean()
        far_readback[old].update(tuple(p.round(8)) for p in vertices
                                 if p[0] > 0 and abs(p[2] - FAR_Z) < 1e-7)
        seam_segments = set()
        for face in faces:
            for ia, ib in zip(face, np.roll(face, -1)):
                a, b = vertices[[ia, ib]]
                if a[0] > 0 and b[0] > 0 and max(abs(a[2] - SEAM_Z), abs(b[2] - SEAM_Z)) < 1e-7:
                    seam_segments.add(tuple(sorted((ia, ib))))
        # Only adjacent points on the Y-ordered source rim are exterior edges.
        seam_nodes = sorted({i for edge in seam_segments for i in edge}, key=lambda i: vertices[i, 1])
        for ia, ib in zip(seam_nodes, seam_nodes[1:]):
            distances = [distance_to_mesh(source, p) * 1000 for p in np.linspace(vertices[ia], vertices[ib], 9)]
            result.append((old, iid, vertices[ia, 1], vertices[ib, 1], max(distances)))
    for iid in CONTACT:
        assert far_readback[iid] == {tuple(p.round(8)) for p in legacy[iid]}
    with (STAGE / "forward_collars_readback.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["source_part", "working_part", "y_a_m", "y_b_m", "seam_obj_distance_mm"])
        writer.writerows(result)
    print(f"Forward collar proof: {len(actual)} pieces; "
          f"outer seam max OBJ distance {max(row[-1] for row in result):.6f} mm; fixed forward corners match.")


if __name__ == "__main__":
    main()
