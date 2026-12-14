from collections import defaultdict
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
SCALE = 15


def read_obj():
    vertices = []
    faces = defaultdict(list)
    with (HERE / 'source.obj').open(encoding='utf-8') as source:
        for line in source:
            if line.startswith('v '):
                vertices.append(tuple(map(float, line.split()[1:4])))
            elif line.startswith('g '):
                group = line.split()[1]
            elif line.startswith('f '):
                indexes = [int(word.split('/')[0]) for word in line.split()[1:]]
                indexes = [index - 1 if index > 0 else len(vertices) + index for index in indexes]
                for a, b in zip(indexes[1:-1], indexes[2:]):
                    faces[group].append((indexes[0], a, b))
    vertices = np.asarray(vertices) * SCALE
    return {group: vertices[indices] for group, indices in faces.items()}


def components(triangles):
    _, inverse = np.unique(np.round(triangles.reshape(-1, 3), 4), axis=0, return_inverse=True)
    parents = list(range(inverse.max() + 1))

    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    indexes = inverse.reshape(-1, 3).tolist()
    for a, b, c in indexes:
        parents[root(b)] = root(a)
        parents[root(c)] = root(a)
    result = defaultdict(list)
    for face_index, (a, _, _) in enumerate(indexes):
        result[root(a)].append(face_index)
    return sorted((triangles[rows] for rows in result.values()), key=len, reverse=True)


def slice_segments(triangles, axis, value):
    delta = triangles[:, :, axis] - value
    crosses = (delta.min(1) < 0) & (delta.max(1) > 0)
    triangles, delta = triangles[crosses], delta[crosses]
    rows, cols = np.where((delta < 0) != (np.roll(delta, -1, axis=1) < 0))
    nxt = (cols + 1) % 3
    a, b = triangles[rows, cols], triangles[rows, nxt]
    t = delta[rows, cols] / (delta[rows, cols] - delta[rows, nxt])
    return (a + (b - a) * t[:, None]).reshape(-1, 2, 3)


HULL_COMPONENTS = {
    'bow_1_0': 0, 'bow_1_1': 0,
    'stern_29_0': 0, 'midback_54_0': 0, 'midback_54_2': 0,
    'midfront_115_0': 3, 'midfront_115_3': 0,
}


def hull_and_groups():
    groups = {key.removeprefix('bsb020_dreadnought_1906_'): value
              for key, value in read_obj().items() if key.startswith('bsb020_')}
    parts = {key: components(group) for key, group in groups.items()}
    hull = np.concatenate([parts[key][index] for key, index in HULL_COMPONENTS.items()])
    return hull, groups, parts


if __name__ == '__main__':
    groups = {name: tri for name, tri in read_obj().items() if name.startswith('bsb020')}
    for name, triangles in groups.items():
        pts = triangles.reshape(-1, 3)
        print(name, len(triangles), np.round(pts.min(0), 3), np.round(pts.max(0), 3))
        for i, part in enumerate(components(triangles)[:40]):
            points = part.reshape(-1, 3)
            extent = np.ptp(points, axis=0)
            if len(part) > 24 or max(extent) > 3:
                area = np.linalg.norm(np.cross(part[:, 1]-part[:, 0], part[:, 2]-part[:, 0]), axis=1).sum()/2
                print(f' {i:3} {len(part):5} {area:6.1f}', np.round(points.min(0), 2), np.round(points.max(0), 2))
