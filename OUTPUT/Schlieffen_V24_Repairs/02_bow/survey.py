from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts'))
from native_geometry import mesh


def parts(path):
    s = ET.parse(path).find('ship')
    group = {}
    for g in s.findall('partGroups/group'):
        for i in g.get('ids').split(','):
            group.setdefault(i, []).append(g.get('name'))
    return s, group


if __name__ == '__main__':
    for path, threshold, yrange in (
        (HERE.parent / 'input.na', 140, (8.6, 10.2)),
        (Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Schlachtschiff H.na', 95, (4, 13)),
    ):
        s, group = parts(path)
        candidates = []
        max_z = 0
        for p in s.findall('part'):
            info = mesh(p)
            if info is None:
                v = np.array([[float(p.find('position').get(k)) for k in 'xyz']])
            else:
                v = info[0]
                max_z = max(max_z, float(v[:, 2].max()))
            lo, hi = v.min(0), v.max(0)
            if hi[2] < threshold or hi[1] < yrange[0] or lo[1] > yrange[1]:
                continue
            candidates.append((p,lo,hi))
        print(path.name, max_z)
        for p, lo, hi in sorted(candidates, key=lambda row: (row[2][2], row[2][1])):
            if hi[2] < max_z - 5:
                continue
            i = p.get('instanceId')
            print(i, p.get('id'), group.get(i), p.find('color').get('hex'), lo.round(5), hi.round(5))
