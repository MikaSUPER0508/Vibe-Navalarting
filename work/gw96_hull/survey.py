from collections import Counter, defaultdict
from pathlib import Path
import math


def load_obj(path):
    vertices, faces = [], []
    for line in path.read_text(encoding='utf-8').splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0] == 'v':
            vertices.append(tuple(map(float, fields[1:4])))
        elif fields[0] == 'f':
            faces.append([int(field.split('/')[0]) - 1 for field in fields[1:]])
    return vertices, faces


def intersections(vertices, faces, z):
    for face in faces:
        points = [vertices[i] for i in face]
        for j in range(1, len(points) - 1):
            tri = [points[0], points[j], points[j + 1]]
            segment = []
            for a, b in zip(tri, tri[1:] + tri[:1]):
                if (a[2] < z) != (b[2] < z):
                    t = (z - a[2]) / (b[2] - a[2])
                    segment.append(tuple(a[i] + t * (b[i] - a[i]) for i in range(2)))
            if len(segment) == 2 and math.dist(*segment) > 1e-10:
                yield segment


if __name__ == '__main__':
    d = Path(__file__).resolve().parent
    v, f = load_obj(d / 'source/gw96hull.obj')
    edges = Counter(tuple(sorted(pair)) for face in f for pair in zip(face, face[1:] + face[:1]))
    print('edges incidence', Counter(edges.values()))
    boundary = [pair for pair, count in edges.items() if count == 1]
    print('boundary y', Counter(round(v[i][1], 1) for i in set(sum((list(e) for e in boundary), []))).most_common(25))
    parents = list(range(len(v)))

    def root(i):
        while parents[i] != i:
            i = parents[i]
        return i

    for i, j in edges:
        parents[root(i)] = root(j)
    groups = defaultdict(list)
    for i in set(sum(f, [])):
        groups[root(i)].append(v[i])
    print('components', [(len(g), [(round(min(col), 3), round(max(col), 3)) for col in zip(*g)])
                         for g in sorted(groups.values(), key=len, reverse=True)[:30]])
    for z in [-103, -102, -101, -100, -99, -98, -95, -90, -80, -65, -45, -20, 0, 20, 40, 60, 70, 80, 90, 95, 98, 100, 102, 103, 104, 105, 106, 106.5, 106.88]:
        segments = list(intersections(v, f, z+.0001))
        pts = [p for s in segments for p in s]
        if not pts:
            continue
        extreme = lambda seq: (round(min(seq), 3), round(max(seq), 3))
        x, y = zip(*pts)
        peak = max(y)
        print(z,len(segments),extreme(x),extreme(y),'top width',round(max(abs(a) for a,b in pts if b >= peak-.05),3),
              'waterline', [round(a[0]+(0-a[1])*(b[0]-a[0])/(b[1]-a[1]),3) for a,b in segments if (a[1]<0)!=(b[1]<0)])
