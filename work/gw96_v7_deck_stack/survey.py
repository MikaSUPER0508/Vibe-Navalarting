from collections import Counter, defaultdict
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D / 'deps'))
sys.path.insert(0, str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts'))
import numpy as np
import native_geometry as native


def read(path):
    root = ET.parse(path)
    parts = {int(p.get('instanceId')): p for p in root.findall('./ship/part')}
    geometry = {i: native.mesh(p)[0] for i, p in parts.items() if p.get('id') in ('0','701')}
    return root, parts, geometry


def color(part):
    return part.find('color').get('hex')


def families(parts, geom, predicate):
    rows = defaultdict(list)
    for i, v in geom.items():
        if predicate(parts[i], v):
            span = (round(v[:, 2].min(), 3), round(v[:, 2].max(), 3))
            rows[span].append((i, v[:, 1].min(), v[:, 1].max(), abs(v[:, 0]).max()))
    return rows


if __name__ == '__main__':
    _, p, g = read(D/'input.na')
    for name, predicate in [
        ('wood', lambda p,v: color(p) == '675B4A'),
        ('main crown', lambda p,v: color(p) == '65727B' and v[:,1].min() > 7.24 and v[:,1].max() > 7.7 and v[:,2].min() > -60.001),
        ('bow', lambda p,v: color(p) == '65727B' and v[:,2].max() > 95.3 and v[:,1].min() < 7.24),
    ]:
        print(name)
        for span, rows in sorted(families(p,g,predicate).items()):
            print(span, len(rows), [q[0] for q in rows], np.round([min(q[1] for q in rows), max(q[2] for q in rows),max(q[3] for q in rows)],4))
    for i in [0,1,2,25,26,3,4]:
        _,_,demo = read(D/'demo.na')
        print('DEMO',i,np.round(demo[i],5))
    for i in [1089,2442,2749,2751,2825,2826]:
        print(i,np.round(g[i],6))
