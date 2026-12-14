"""Survey the live V27 snapshot and its geometrically aligned reference."""
from collections import Counter, defaultdict
import json
import xml.etree.ElementTree as ET

import numpy as np

from geometry import (HERE, PREVIOUS, OBJ, color, components, document,
                      load_source, part_triangles, vector, stock_meshes)


def fmt(a):
    return "/".join(f"{x:.4f}" for x in a)


def main():
    _, _, parts, groups = document(HERE/"input.na")
    _, _, old, _ = document(PREVIOUS/"Schlieffen_V27.na")
    geo = part_triangles(parts)
    cats = {i: [] for i in parts}
    for key, group in groups.items():
        for i in map(int, group.get("ids").split(",")):
            cats[i].append(key)

    with (HERE/"survey_parts.txt").open("w", encoding="utf-8") as out:
        for i, p in parts.items():
            if i in geo:
                lo, hi = geo[i].min((0,1)), geo[i].max((0,1))
            else:
                lo = hi = vector(p, "position")
            print(f"{i:6d} {p.get('id'):>4} {color(p)} {''.join(cats[i]):2}  "
                  f"{fmt(lo):>27} {fmt(hi):>27}  {fmt(vector(p,'position')):>27} "
                  f"{fmt(vector(p,'rotation')):>27} {fmt(vector(p,'scale')):>27}",
                  file=out)

    src = load_source(OBJ)
    with (HERE/"survey_obj.txt").open("w", encoding="utf-8") as out:
        for (obj, mat), t in src.items():
            print(f"{obj:38} {mat:20} {len(t):6d} {fmt(t.min((0,1))):>27} "
                  f"{fmt(t.max((0,1))):>27}", file=out)
    with (HERE/"survey_components.txt").open("w", encoding="utf-8") as out:
        for (obj, mat), t in src.items():
            if not obj.startswith("gsb038"):
                continue
            comps = sorted(components(t), key=lambda x: len(x), reverse=True)
            for k, c in enumerate(comps):
                if len(c) < 4:
                    continue
                lo, hi = c.min((0,1)), c.max((0,1))
                norm = np.cross(c[:,1]-c[:,0], c[:,2]-c[:,0])
                fl = np.ptp(c[:,:,1],axis=1) < .004
                h = Counter(np.around(c[fl,:,1].mean(1),3))
                print(f"{obj:38} {mat:12} {k:5d} {len(c):5d} "
                      f"{fmt(lo):>28} {fmt(hi):>28} "
                      f"{' '.join(f'{y:g}×{n}' for y,n in h.most_common(8))}",
                      file=out)

    changed = []
    for i in old.keys() & parts.keys():
        a, b = old[i], parts[i]
        af = {c.tag: dict(c.attrib) for c in a}
        bf = {c.tag: dict(c.attrib) for c in b}
        if af == bf:
            continue
        gm, gn = geo.get(i), None
        if gm is not None and b.get("id") in ("0","701") and a.get("id")==b.get("id"):
            from geometry import ng
            v, f = ng.mesh(a)
            gn = v[f]
        if gm is not None and gn is not None and gm.shape == gn.shape:
            delta = np.max(np.linalg.norm(gm-gn, axis=2))
        else:
            delta = float(np.linalg.norm(vector(a,"position")-vector(b,"position")))
        if delta > .001 or af.get("color",{}).get("hex") != bf.get("color",{}).get("hex"):
            changed.append((round(delta,6), i, b.get("id"), color(a), color(b)))
    print("V27 archived omissions", sorted(old.keys()-parts.keys()))
    print("V27 game additions", sorted(parts.keys()-old.keys()))
    print("Live transforms/color changes (>1mm for transforms):", len(changed),
          sorted(changed, reverse=True)[:50])
    print("Stock cache:", sorted(stock_meshes(),key=int))
    print("Unrendered types:", Counter(parts[i].get("id") for i in parts.keys()-geo.keys()))
    print("Barbette group:")
    for i in map(int, groups["7"].get("ids").split(",")):
        if i in geo:
            t = geo[i]
            print(i, parts[i].get("id"), color(parts[i]), fmt(t.min((0,1))),
                  fmt(t.max((0,1))), parts[i].attrib)
    print("Top face heights of steel platform and wood veneer at Y>8:")
    h = defaultdict(list)
    for i, t in geo.items():
        lo, hi = t.min((0,1)),t.max((0,1))
        if parts[i].get("id") in ("0","701") and lo[1]>8 and .008 < hi[1]-lo[1] < .35:
            if np.any(np.all(abs(t[:,:,1]-hi[1])<.001,axis=1)):
                h[round(float(hi[1]),3)].append(i)
    for k, ids in sorted(h.items()):
        if len(ids) >= 2:
            print(k, len(ids), ids[:24])


if __name__ == "__main__":
    main()
