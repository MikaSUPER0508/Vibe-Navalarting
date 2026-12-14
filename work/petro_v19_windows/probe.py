from pathlib import Path
from collections import Counter
from hashlib import sha256
import sys
import xml.etree.ElementTree as ET
import numpy as np

D = Path(__file__).resolve().parent
ROOT = D.parent.parent
sys.path.insert(0, str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts'))
import native_geometry as ng

LOCAL_NA = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/V18_AA_Bulwarks_and_Bridge.1.na'
LOCAL_OBJ = Path('E:/\u6d77\u519b\u7d20\u6750/\u6a21\u578b/\u5f7c\u5f97\u7f57\u5df4\u752b\u6d1b\u592b\u65af\u514b/\u5f7c\u5f97\u7f57\u5df4\u752b\u6d1b\u592b\u65af\u514b.obj')
NA = D/'inputs/input.na' if (D/'inputs/input.na').is_file() else LOCAL_NA
OBJ = D/'inputs/reference.obj' if (D/'inputs/reference.obj').is_file() else LOCAL_OBJ

def vec(element, tag='position'):
    return np.array([float(element.find(tag).get(axis)) for axis in 'xyz'])

def read_parts(path):
    tree = ET.parse(path)
    ship = tree.find('ship')
    by = {int(p.get('instanceId')): p for p in ship.findall('part')}
    groups = {g.get('hotkey'): set(map(int, g.get('ids').split(','))) for g in ship.findall('./partGroups/group')}
    return tree, ship, by, groups

def read_obj():
    coords = []
    faces = []
    labels = []
    objects = ['']
    materials = ['']
    o = m = 0
    with OBJ.open(encoding='utf-8-sig', errors='replace') as fh:
        for line in fh:
            if line.startswith('v '):
                coords.append(tuple(map(float, line.split()[1:4])))
            elif line.startswith(('o ', 'g ')):
                objects.append(line.split(None, 1)[-1].strip())
                o = len(objects)-1
            elif line.startswith('usemtl '):
                name = line.split(None, 1)[-1].strip()
                if name not in materials:
                    materials.append(name)
                m = materials.index(name)
            elif line.startswith('f '):
                inds = [int(s.split('/')[0]) for s in line.split()[1:]]
                inds = [i-1 if i>0 else len(coords)+i for i in inds]
                for j in range(1,len(inds)-1):
                    faces.append((inds[0], inds[j], inds[j+1]))
                    labels.append((o,m))
    return np.array(coords)*15, np.array(faces), np.array(labels), objects, materials

def clip(t, lo, hi):
    return np.all(t.min(1)<=hi, axis=1) & np.all(t.max(1)>=lo, axis=1)

if __name__ == '__main__':
    tree, ship, by, groups = read_parts(NA)
    _, _, previous, _ = read_parts(ROOT/'outputs/V18_AA_Bulwarks_and_Bridge.na')
    sig = lambda p: [(e.tag, sorted(e.attrib.items())) for e in p.iter()]
    print('NA', NA.name, len(by), 'PREV', len(previous), 'new', sorted(by.keys()-previous.keys()), 'gone',sorted(previous.keys()-by.keys()))
    print('sha NA', sha256(NA.read_bytes()).hexdigest(), 'sha OBJ', sha256(OBJ.read_bytes()).hexdigest())
    print('ship',ship.attrib, 'groups', [(k,len(v)) for k,v in groups.items()])
    region=[]
    for i,p in by.items():
        v = vec(p)
        if max(abs(v[0])-7, 11.8-v[1], v[1]-16.8, 9-v[2], v[2]-22)>0 and i in previous:
            continue
        c=p.find('color').get('hex')
        g=ng.mesh(p)
        v=g[0] if g is not None else v[None,:]
        if g is not None and not clip(v[None,:,:],[-7,11.8,9],[7,16.8,22])[0] and i in previous:
            continue
        print(i,p.get('id'),c, [k for k,s in groups.items() if i in s],v.min(0).round(5),v.max(0).round(5),'DIFF' if i not in previous or sig(previous[i])!=sig(p) else '')
        if g is not None:
            region.append((i,v,g[1]))
        if (16151<=i<=16152) or (17540<=i<=17555) or (i not in previous and g is not None and v.max(0)[1]>13):
            print('  ',v.round(5).tolist())
    v,f,labels,objects,materials=read_obj()
    print('OBJ',v.shape,f.shape, v.min(0).round(3),v.max(0).round(3))
    t=v[f]
    use=clip(t,[-9,10,7],[9,25,25])
    print('OBJ context',[(objects[o],materials[m], n) for (o,m),n in Counter(map(tuple,labels[use])).most_common(45)])
    np.savez_compressed(D/'reference_bridge.npz',t=t[use], labels=labels[use], objects=np.array(objects), materials=np.array(materials))
