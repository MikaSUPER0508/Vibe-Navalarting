from collections import defaultdict
import json

import numpy as np

from survey import WORK, bounds, read_obj


def components(triangles):
    _, ids = np.unique(np.round(triangles.reshape(-1, 3), 5), axis=0, return_inverse=True)
    ids = ids.reshape(-1, 3)
    parent = list(range(ids.max() + 1))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b, c in ids.tolist():
        a = root(a)
        parent[root(b)] = a
        parent[root(c)] = a
    groups = defaultdict(list)
    for i, a in enumerate(ids[:, 0].tolist()):
        groups[root(a)].append(i)
    return sorted((triangles[index] for index in groups.values()), key=len, reverse=True)


def cut(triangles, dim, position):
    coords = triangles[:, :, dim]
    hit = (coords.min(1) <= position) & (coords.max(1) >= position)
    t = triangles[hit]
    a = t.reshape(-1, 3)
    b = t[:, [1, 2, 0]].reshape(-1, 3)
    cross = (a[:, dim] > position) != (b[:, dim] > position)
    mask = cross.reshape(-1, 3).sum(1) == 2
    cross &= np.repeat(mask, 3)
    a, b = a[cross], b[cross]
    return (a + (b - a) * ((position - a[:, dim]) / (b[:, dim] - a[:, dim]))[:, None]).reshape(-1, 2, 3)


def crossings(segments, dim, values, value_dim):
    lo = segments[:, :, dim].min(1)
    hi = segments[:, :, dim].max(1)
    delta = segments[:, 1] - segments[:, 0]
    hits = []
    for value in values:
        mask = (lo <= value) & (hi >= value) & (abs(delta[:, dim]) > 1e-10)
        t = (value - segments[mask, 0, dim]) / delta[mask, dim]
        hits.append(segments[mask, 0, value_dim] + t * delta[mask, value_dim])
    return hits


def source_arrays():
    v, objects = read_obj(WORK / 'Source.obj')
    primary = {}
    for key, f in objects.items():
        name = key[0].replace('gsb038_schlieffen_1944_', '')
        if name in ('bow_1_0', 'stern_25_0', 'midfront_255_0', 'midback_60_0'):
            primary[name] = components(v[f])
    return v, objects, primary


if __name__ == '__main__':
    vertices, objects, primary = source_arrays()
    for name, groups in primary.items():
        print(name)
        for i,g in enumerate(groups[:22]):
            print(' ', i, len(g), bounds(g.reshape(-1,3)))
    print('Discrete fittings')
    for key, f in objects.items():
        if any(x in key[0].lower() for x in ('anchor', 'propeller', 'rudder', 'hawse', 'shaft', 'gsb038_schlieffen_1944_bow_1_', 'gsb038_schlieffen_1944_stern_25_')):
            print(key[0], len(f), bounds(vertices[f.reshape(-1)]))
    base = json.loads((WORK / 'Survey.json').read_text(encoding='utf-8'))['base']
    parts = {p['id']:p for p in base['instances']}
    for group in base['groups']:
        selected = [parts[x] for x in group['ids'].split(',')]
        by_color = defaultdict(list)
        for p in selected:
            by_color[p['color']].append(p['bounds'])
        print(group['name'], len(selected), {k: (len(b), bounds(np.asarray(b).reshape(-1,3))) for k,b in by_color.items()})
