import xml.etree.ElementTree as ET

import numpy as np

from check_inputs import STAGE, load_reference, ng, ray_x
from fit_sections import source_surfaces

LOWER_IDS = {11911, 11912, 11913, 11914, 11921}
CONTACT_Y = 3.0775


def chosen_vertices(iid, vertices):
    upper = np.isclose(vertices[:, 1], CONTACT_Y, atol=1e-8, rtol=0)
    if iid == 11921:
        upper &= np.isclose(vertices[:, 2], 97.8, atol=1e-8, rtol=0)
    return upper


def reference_x(surface, y, z):
    hit = ray_x(surface, y, z)
    return float(hit[-1])


def main():
    source = source_surfaces(load_reference())
    before_path = STAGE / "upper_contact_working.na"
    tree = ET.parse(before_path)
    entities = {int(p.get("instanceId")): p for p in tree.findall("./ship/part")}
    for iid in LOWER_IDS:
        part = entities[iid]
        points, _ = ng.mesh(part)
        contact = chosen_vertices(iid, points)
        assert np.count_nonzero(contact) == (2 if iid == 11921 else 4)
        transform = ng.rotation(part.find("rotation")) @ np.diag([float(part.find("scale").get(k)) for k in "xyz"])
        position = np.array([float(part.find("position").get(k)) for k in "xyz"])
        data = part.find("vertexData")
        for i in np.flatnonzero(contact):
            x, y, z = points[i]
            side = 1 if x > 0 else -1
            dx = side * reference_x(source[side], y, z) - x
            local = np.linalg.solve(transform, np.array([x + dx, y, z]) - position)
            for axis, coordinate in zip("xyz", local):
                data.set(ng.PRE[i] + axis, ng.fmt(coordinate, decimals=9))
    output = STAGE / "all_contacts_working.na"
    tree.write(output, encoding="utf-8")

    before = {int(p.get("instanceId")): p for p in ET.parse(before_path).findall("./ship/part")}
    actual = {int(p.get("instanceId")): p for p in ET.parse(output).findall("./ship/part")}
    assert actual.keys() == before.keys()
    assert {iid for iid in actual if ET.tostring(actual[iid]) != ET.tostring(before[iid])} == LOWER_IDS
    for iid in sorted(LOWER_IDS):
        original, _ = ng.mesh(before[iid])
        points, faces = ng.mesh(actual[iid])
        contact = chosen_vertices(iid, original)
        assert np.array_equal(points[~contact], original[~contact])
        assert ng.volume(points, faces) > 0
        assert points[:4, 2].mean() > points[4:, 2].mean()
        x_error = []
        for side, triangles in source.items():
            edge = sorted(points[contact & (points[:, 0] * side > 0)], key=lambda p: p[2])
            tested = np.linspace(*edge, 129) if len(edge) == 2 else edge
            x_error.extend(abs(side * x - reference_x(triangles, y, z)) * 1000 for x, y, z in tested)
        print(f"#{iid} contact reference error {max(x_error):.6f} mm")


if __name__ == "__main__":
    main()
