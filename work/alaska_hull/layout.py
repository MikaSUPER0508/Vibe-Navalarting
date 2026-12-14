from collections import Counter, defaultdict
from source import D, np, read_source


def normals(t):
    return np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-15)


def edges(faces):
    result = defaultdict(list)
    for i, t in enumerate(faces):
        for a, b in zip(t, np.roll(t, -1)):
            result[tuple(sorted((a, b)))].append(i)
    return result


def main_shell(o):
    ids = np.sort(o.components()[0])
    main = []
    for i in ids:
        v = o.vertices[o.faces[i]]
        y = v[:, 1]
        z = v[:, 2]
        if i in (9,):
            continue
        if i < 755 or 1337 <= i <= 1971:
            if y.max() > 11.26 and z.mean() < 64.5:
                continue
            main.append(i)
        if 763 <= i <= 801 or 1980 <= i <= 2018 or 2091 <= i <= 2150 or 7821 <= i <= 7852:
            main.append(i)
    return np.array(main)


def collect():
    objs, meta = read_source()
    hull = objs[2]
    ids = main_shell(hull)
    shell = hull.vertices[hull.faces[ids]]
    deck = objs[5]
    deck_indices = np.concatenate([deck.components()[i] for i in (0, 3, 5, 7, 23, 24)])
    decks = deck.vertices[deck.faces[deck_indices]]
    colors = np.where(shell[:, :, 1].mean(1) < -1e-4, "Underwater", "Topsides")
    return objs, meta, np.concatenate([shell, decks]), np.r_[colors, np.full(len(decks), "Decks")], np.r_[ids, deck_indices + 10000]


def joined(triangles, labels, ref):
    p, inverse = np.unique(np.round(triangles.reshape(-1, 3), 7), axis=0, return_inverse=True)
    f = inverse.reshape(-1, 3)
    area = np.linalg.norm(normals(p[f]), axis=1)
    _, unique = np.unique(np.sort(f, axis=1), axis=0, return_index=True)
    keep = np.sort(unique[area[unique] > 1e-9])
    return p, f[keep], labels[keep], ref[keep]


if __name__ == "__main__":
    obj, meta, t, lab, ref = collect()
    p, f, lab, ref = joined(t, lab, ref)
    es = edges(f)
    print(len(f), Counter(lab), Counter(map(len, es.values())))
    pending={e for e,fs in es.items() if len(fs)==1}
    while pending:
        seed = min(pending)
        loop=[seed]
        pending.remove(seed)
        reached=set(seed)
        while True:
            extra=[e for e in pending if reached.intersection(e)]
            if not extra:break
            pending.difference_update(extra)
            loop.extend(extra)
            reached.update(v for e in extra for v in e)
        if len(loop)>2:
            print('BOUNDARY',len(loop),p[list(reached)].min(0).round(3).tolist(),p[list(reached)].max(0).round(3).tolist())
            for a,b in loop:
                print(int(ref[es[a,b][0]]),p[[a,b]].round(3).tolist())
    for e,fs in es.items():
        if len(fs)>2:
            print('TRIPLE',ref[fs],p[list(e)].round(3))
