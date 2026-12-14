import json
from pathlib import Path
import sys

import numpy as np

from assemble import digest, load_obj, triangles


def connected_faces(vertices, faces):
    _, welded = np.unique(np.round(vertices, 4), axis=0, return_inverse=True)
    parent = list(range(int(welded.max()) + 1))

    def root(i):
        while i != parent[i]:
            i, parent[i] = parent[i], parent[parent[i]]
        return i

    for a, b, c in welded[faces]:
        ra = root(a)
        parent[root(b)] = ra
        parent[root(c)] = ra
    labels = np.array([root(i) for i in welded[faces[:, 0]]])
    groups = [np.flatnonzero(labels == k) for k in np.unique(labels)]
    return sorted(groups, key=len, reverse=True)


def section(tris, axis, pos, dims):
    other = np.roll(tris, 1, axis=1)
    active = (tris[:, :, axis] < pos) != (other[:, :, axis] < pos)
    a, b = tris[active], other[active]
    t = (pos - a[:, axis]) / (b[:, axis] - a[:, axis])
    return (a + t[:, None] * (b - a))[:, dims].reshape(-1, 2, 2)


def report(reference):
    assembly = json.loads((reference / 'Assembly.json').read_text(encoding='utf-8'))
    registered = set()
    for state, spec in assembly['poses'].items():
        path = reference / f'955A_{state}_68.81x.obj'
        assert digest(path) == spec['sha256']
        v, uv, n, obj = load_obj(path)
        assert set(obj) == set(spec['objects']) - set(spec['alternate_objects'])
        registered.update(obj)
        print(state, len(obj), sum(len(record[2]) for record in obj.values()))
        for name, (ids, normal_ids, faces) in obj.items():
            corners = triangles(faces)
            for k, limit in enumerate([len(v), len(uv), len(n)]):
                assert corners[:, :, k].min() >= 1 and corners[:, :, k].max() <= limit
            bounds = np.array([v[ids].min(0), v[ids].max(0)])
            assert np.allclose(bounds, spec['objects'][name]['bounds_m'], atol=1e-8, rtol=0)
            if state == 'Surfaced' or name in ('Sail_Submerged', 'Fwd_Plane_Port', 'Fwd_Door_Port'):
                print(f'{name:22s} {len(faces):6d}', np.round(bounds, 3).tolist())
        if state == 'Surfaced':
            faces = triangles(obj['Hull'][2])[:, :, 0] - 1
            groups = connected_faces(v, faces)
            print('Hull welded components:', len(groups))
            for i, group in enumerate(groups[:25]):
                p = v[faces[group].ravel()]
                print(i, len(group), np.round([p.min(0), p.max(0)], 3).tolist())
            hull = v[faces[groups[0]]]
            for z in np.arange(-83, 86, 3.5):
                xy = section(hull, 2, z, [0, 1]).reshape(-1, 2)
                if len(xy):
                    print(f'{z:7.2f}', np.round(xy.min(0), 3), np.round(xy.max(0), 3))
    assert len(registered) == len(spec['objects']) == 44


if __name__ == '__main__':
    report(Path(sys.argv[1]))
