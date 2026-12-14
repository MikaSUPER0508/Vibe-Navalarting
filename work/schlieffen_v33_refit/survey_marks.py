import collections
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "schlieffen_v33"))
from check_inputs import load_reference, ng, ray_x
from survey_source import components

INPUT = HERE / "V33_input.na"
LOW_Z, HIGH_Z, FORE_Z = 33.680, 87.060, 106.0
FLOOR, SPLIT_Y, CEILING = 3.0775, 5.50, 7.790
RED = {1227, 270039, 270040, 1417, 1418, 1419, 1420}


def load():
    tree = ET.parse(INPUT)
    return tree, {int(p.get("instanceId")):p for p in tree.findall("./ship/part")}


def material(p):
    geometry = {"position", "rotation", "scale", "vertexData"}
    tags = [ET.tostring(c, encoding="unicode").strip() for c in p if c.tag not in geometry]
    return tuple((k,v) for k, v in sorted(p.attrib.items()) if k!="instanceId"), tuple(tags)


def profiles(parts):
    for iid, part in parts.items():
        if part.get("id") != "701":
            continue
        v, _ = ng.mesh(part)
        p, n = v[v[:, 0] > 0.1], v[v[:, 0] < -0.1] * [-1, 1, 1]
        if p.shape != (4, 3) or n.shape != (4, 3):
            continue
        if np.max(np.linalg.norm(p[:, None] - n, axis=2).min(axis=1)) > 0.001:
            continue
        if min(p[:, 0]) < 5:
            continue
        yield iid, part, p


def extent(chart):
    return chart.min(axis=0), chart.max(axis=0)


def targets(parts):
    selected = {}
    for iid, part, p in profiles(parts):
        if iid in RED or part.find("color").get("hex") != "6B777B":
            continue
        lo, hi = extent(p)
        a = lo[2] >= LOW_Z-1e-4 and hi[2] <= FORE_Z+1e-4
        low = a and lo[1] >= FLOOR-1e-4 and hi[1] <= SPLIT_Y+1e-4
        high = (lo[2] >= HIGH_Z-1e-4 and hi[2] <= FORE_Z+1e-4 and lo[1] >= SPLIT_Y-1e-4
                and hi[1] <= CEILING and lo[1] < 7.7)
        if low or high:
            selected[iid] = "lower" if low else "upper"
    return selected


def source(reference):
    sb, pb = [], []
    for sign, output in ((1, sb), (-1, pb)):
        joined = np.concatenate(list(reference.values())) * [sign, 1, 1]
        low, high = joined.min(axis=1), joined.max(axis=1)
        within = ((high[:, 0] > 5) & (low[:, 1] < 9.1) & (high[:, 1] > 2.7)
                  & (low[:, 2] < 111.0) & (high[:, 2] > 30))
        output.extend(components(joined[within])[:1])
    return {1: sb[0], -1: pb[0]}


if __name__ == "__main__":
    tree, parts = load()
    chosen = targets(parts)
    print("selected", len(chosen), collections.Counter(chosen.values()))
    print("material", collections.Counter((chosen[i], material(parts[i])) for i in chosen).most_common(10))
    groups = tree.findall(".//partGroups/group")
    print("groups involved")
    for group in groups:
        members = {int(i) for i in group.get("ids","").split(",") if i}
        if members & chosen.keys():
            print(group.get("name"), collections.Counter(chosen[i] for i in members & chosen.keys()))
    print("existing nearby partition pieces:")
    for iid, part, p in profiles(parts):
        if iid in chosen and iid>270547:
            continue
        lo, hi = extent(p)
        if hi[2]<=LOW_Z-0.01 or lo[2]>=FORE_Z+0.01 or hi[1]<FLOOR-1e-5 or lo[1]>CEILING+0.04:
            continue
        if lo[1] >= SPLIT_Y-0.01 and hi[2] < HIGH_Z-1e-5:
            continue
        print(iid, "*" if iid in chosen else "-", part.find("color").get("hex"),
              np.round(p.tolist(),6))
    ref = source(load_reference())
    print("source main",[(s,len(t),t.min(axis=(0,1)),t.max(axis=(0,1))) for s,t in ref.items()])
    for z in (33.68,36.63,43.656,52.2045,63.35,64.96,73.2645,82.464,87.06,89.1,90.13,91.665,97.8,100.8645,106):
        print("ref profile",z,[(y,np.round(ray_x(ref[1],y,z),5).tolist())
                               for y in (3.0775,3.079501,4.28,5.39,5.4795,5.500001,6.63,7.71,7.74,7.7683,7.79165)])
