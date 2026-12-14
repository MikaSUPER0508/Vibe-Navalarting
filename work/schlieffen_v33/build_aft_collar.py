import xml.etree.ElementTree as ET

import numpy as np

from build_forward_collars import full_width, section_corners
from check_inputs import STAGE, distance_to_mesh, load_reference, ng, ray_x
from fit_sections import LOWER_LIP, source_surfaces

SEAM_Z = 36.630
ORIENTATION = [4, 5, 6, 7, 0, 1, 2, 3]


def main():
    triangles = source_surfaces(load_reference())[1]
    original = ET.parse(STAGE / "input_v31.na").find("./ship/part[@instanceId='1237']")
    v, _ = ng.mesh(original)
    far = sorted(v[(v[:, 0] > 0) & (v[:, 2] < SEAM_Z - 0.01)], key=lambda p: p[1])
    top = float(far[-1][1])
    actual_levels = section_corners(triangles, SEAM_Z)
    y = list(np.r_[LOWER_LIP, actual_levels[(actual_levels > LOWER_LIP) & (actual_levels < top)], top])
    if len(y) % 2 == 1:
        j = int(np.argmax(np.diff(y)))
        y.insert(j + 1, (y[j] + y[j + 1]) / 2)
    seam = np.array([[max(ray_x(triangles, u if u > LOWER_LIP else u + 1e-7, SEAM_Z)), u, SEAM_Z]
                     for u in y])

    perimeter = []
    for j in range(0, len(seam) - 2, 2):
        perimeter.append(full_width(far[0], seam[j + 2], seam[j + 1], seam[j]))
    perimeter.append(full_width(far[0], far[1], seam[-1], seam[-2]))
    root = ET.Element("root")
    ship = ET.SubElement(root, "ship", description="V33 contact-fit proof at Z36.630")
    for i, vertices in enumerate(perimeter, 1):
        ship.append(ng.make_vertex_hull(i, np.array(vertices)[ORIENTATION],
                                       color=original.find("color").get("hex"),
                                       gloss=float(original.find("color").get("gloss")),
                                       armor=float(original.find("armor").get("value")),
                                       decimals=9))
    out = STAGE / "aft_collar_working.na"
    ET.ElementTree(root).write(out, encoding="utf-8")
    frozen = set()
    joined = set()
    for part in ET.parse(out).findall("./ship/part"):
        vertices, faces = ng.mesh(part)
        front = vertices[faces[:2]]
        assert (np.cross(front[:, 1] - front[:, 0], front[:, 2] - front[:, 0])[:, 2] > 0).all()
        assert len(np.unique(vertices, axis=0)) == 8
        assert ng.volume(vertices, faces) > 0
        assert vertices[:4, 2].mean() > vertices[4:, 2].mean()
        for p in vertices[vertices[:, 0] > 0]:
            group = joined if abs(p[2] - SEAM_Z) < 1e-8 else frozen
            group.add(tuple(p.round(8)))
    assert frozen == {tuple(p.round(8)) for p in far}
    actual = np.array(sorted(joined, key=lambda p: p[1]))
    errors = [distance_to_mesh(triangles, p) * 1000
              for a, b in zip(actual, actual[1:]) for p in np.linspace(a, b, 9)]
    print(f"Aft collar proof: {len(perimeter)} 701, "
          f"readback contact max OBJ error {max(errors):.6f} mm, fixed far corners match.")


if __name__ == "__main__":
    main()
