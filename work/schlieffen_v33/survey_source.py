from collections import Counter, defaultdict
import xml.etree.ElementTree as ET

import numpy as np

from check_inputs import BOW_IDS, GROUPS, PARTNERS, STAGE, load_reference, ng, ray_x

STATIONS = [
    36.630, 38.600, 42.190, 45.390, 46.760, 48.130, 52.380, 56.630, 60.870,
    63.350, 64.960, 69.370, 73.620, 77.870, 82.110, 86.364, 89.104,
    89.950, 90.000, 90.130, 90.607, 91.660, 94.730, 97.800,
]


def local_shell(reference):
    triangles = np.concatenate([reference[name] for name in GROUPS])
    low, high = triangles.min(axis=1), triangles.max(axis=1)
    window = (high[:, 0] > 7) & (low[:, 1] < 6.7) & (high[:, 1] > 2.7)
    window &= (low[:, 2] < 99.3) & (high[:, 2] > 35.2)
    return triangles[window]


def components(triangles):
    parents = np.arange(len(triangles))
    first = {}

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for i, triangle in enumerate(triangles):
        vertices = [tuple(point) for point in triangle]
        for a, b in zip(vertices, vertices[1:] + vertices[:1]):
            key = tuple(sorted((a, b)))
            j = first.setdefault(key, i)
            a_root, b_root = root(i), root(j)
            if a_root != b_root:
                parents[a_root] = b_root

    sections = defaultdict(list)
    for i in range(len(triangles)):
        sections[root(i)].append(i)
    return [triangles[rows] for rows in sorted(sections.values(), key=len, reverse=True)]


def check_points(items):
    for z in [36.63, 45.389, 46.76, 56.63, 63.35, 64.96, 70.0, 82.464, 89.1, 90.13, 97.8]:
        by_group = [t[(t[:, :, 2].min(1) <= z) & (t[:, :, 2].max(1) >= z)] for t in items]
        print("SECTION", z)
        for y in (3.0775, 3.0815, 3.7, 4.2795, 4.8795, 5.4375, 5.4795, 5.5, 5.5125):
            hits = [(i, np.round(ray_x(t, y, z), 5).tolist()) for i, t in enumerate(by_group) if len(t)]
            print(y, [(i, x) for i, x in hits if x])


def check_aft_neighbours():
    ship = ET.parse(STAGE / "input_v31.na").getroot().find("ship")
    allowed = BOW_IDS | set(PARTNERS) | {11911, 11912, 11913, 11914, 11921}
    for part in ship.findall("part"):
        if part.get("id") != "701" or int(part.get("instanceId")) in allowed:
            continue
        v, _ = ng.mesh(part)
        if abs(v[:, 2].max() - 36.63) > 1e-5 or v[:, 1].min() > 5.51 or v[:, 1].max() < 3.07:
            continue
        p = v[(v[:, 0] > 10) & np.isclose(v[:, 2], 36.63, atol=1e-5, rtol=0)]
        if len(p):
            print("aft neighbour", part.get("instanceId"), p.round(8).tolist())


if __name__ == "__main__":
    triangles = local_shell(load_reference())
    grouped = components(triangles)
    print(len(grouped), "components", len(triangles), "triangles")
    for i, group in enumerate(grouped[:20]):
        print(i, len(group), group.min(axis=(0, 1)), group.max(axis=(0, 1)))
    check_points(grouped[:20])
    check_aft_neighbours()
