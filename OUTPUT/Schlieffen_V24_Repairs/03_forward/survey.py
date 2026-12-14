from collections import Counter, defaultdict
from pathlib import Path
import os, sys
import xml.etree.ElementTree as E

import numpy as np
from shapely.geometry import MultiPoint, Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts')]
import native_geometry as ng


def read(path):
    s = E.parse(path).find('ship')
    groups = {g.get('name'): set(map(int, g.get('ids').strip(',').split(','))) for g in s.findall('partGroups/group')}
    parts = {int(p.get('instanceId')): p for p in s.findall('part')}
    return parts, groups


def world(p):
    m = ng.mesh(p)
    if m is not None:
        return m[0]
    return np.array([[float(p.find('position').get(a)) for a in 'xyz']])


def outline(p):
    return MultiPoint(world(p)[:,[0,2]]).convex_hull


def desc(i, p):
    v = world(p)
    return (i, p.get('id'), p.find('color').attrib, v.min(0).round(4).tolist(), v.max(0).round(4).tolist())


def source():
    cache = HERE / 'midfront.npz'
    if cache.exists():
        return dict(np.load(cache))
    v, faces = [], defaultdict(list)
    o, m = '', ''
    with (HERE.parent / 'reference.obj').open('rb') as f:
        for raw in f:
            if raw.startswith(b'v '):
                v.append(list(map(float, raw.split()[1:4])))
            elif raw.startswith(b'o '):
                o = raw[2:].strip().decode()
            elif raw.startswith(b'usemtl '):
                m = raw[7:].strip().decode()
            elif raw.startswith(b'f ') and o.startswith('gsb038_schlieffen_1944_midfront'):
                ids = [int(x.split(b'/')[0]) - 1 for x in raw.split()[1:]]
                faces[m].extend((ids[0], a, b) for a, b in zip(ids[1:-1], ids[2:]))
            elif raw.startswith(b'g ') and o.startswith('gsb038_schlieffen_1944_midfront'):
                pass
    points = np.array(v) * 15.
    arrays = {m: points[ids] for m, ids in faces.items()}
    np.savez_compressed(cache, **arrays)
    return arrays


if __name__ == '__main__':
    a, groups = read(HERE.parent/'input.na')
    b, bg = read(ROOT/'work/schlieffen_v24/finish_guards.na')
    fwd = lambda p: (world(p)[:,2].mean() > 17 and world(p)[:,2].mean() < 56 and world(p)[:,1].mean() > 7)
    print('New current count',len(a), [(k,len(v)) for k,v in groups.items()])
    for path in ['Schlachtschiff H.na', 'KMS Württemberg.na']:
        loc = Path(os.environ['LOCALAPPDATA']).parent / 'LocalLow/RZEntertainment/NavalArt/ShipSaves' / path
        p,g = read(loc)
        print(path,len(p), [(k,len(v)) for k,v in g.items()],Counter((r.get('id'), r.find('color').get('deckType')) for r in p.values()).most_common(15))
    print('Green marks')
    for i,p in a.items():
        c=p.find('color').get('hex')[:6]
        if len(c)==6 and int(c[2:4],16)>1.45*max(int(c[:2],16),int(c[4:],16)):
            print(desc(i,p))
    print('Missing or edited parts, forward')
    for i,p in b.items():
        if fwd(p) and (i not in a or E.tostring(a[i]) != E.tostring(p) and (np.shape(world(a[i])) != np.shape(world(p)) or np.max(abs(world(a[i])-world(p))) > .001 or a[i].find('color').attrib!=p.find('color').attrib)):
            print('remove' if i not in a else 'edited',desc(i,p), '' if i not in a else desc(i,a[i]))
    print('Current main floor levels')
    by = defaultdict(list)
    for i in groups['上层建筑']:
        p=a[i]; v=world(p); lo,hi=v.min(0),v.max(0)
        if fwd(p) and .001<=hi[1]-lo[1]<=.5 and outline(p).area>.018:
            by[(round(hi[1],3),p.find('color').get('deckType',''))].append(i)
    for k, ids in sorted(by.items()):
        q=unary_union([outline(a[i]) for i in ids]); print(k,len(ids),round(q.area,3),np.round(q.bounds,3).tolist(),ids if len(ids)<35 else ids[:16])
    q = np.concatenate(list(source().values()))
    h = q[:,:,1].mean(1); flat = np.ptp(q[:,:,1],axis=1)<.015
    n = np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])[:,1]
    s = q[(h>7.5)&(h<30)&(q[:,:,2].mean(1)>17)&(q[:,:,2].mean(1)<57)&flat&(n>.003)]
    for y in sorted(set(np.round(s[:,:,1].mean(1),2))):
        poly=unary_union([Polygon(t[:,[0,2]]) for t in s[abs(s[:,:,1].mean(1)-y)<.007]])
        if poly.area>.27: print('obj',y, round(poly.area,3), np.round(poly.bounds,3).tolist())
