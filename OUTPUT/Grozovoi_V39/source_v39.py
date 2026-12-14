from collections import defaultdict
from pathlib import Path
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V38'))
from build_v38 import B, ET, N, digest, group_ids, np, read, write_json

OBJ = Path('E:/\u6d77\u519b\u7d20\u6750/\u6a21\u578b/\u96f7\u66b4 (2)/\u96f7\u66b4.obj')
SOURCE = Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Grozovoi_V38.na'
PETRO = SOURCE.with_name('USSR Petropavlovsk.na')
BASE = D/'input_live_V38.na'
STAGE1 = D.parents[1]/'work/thunder_stage1'


def components():
    # The decomposed components are from the byte-identical OBJ and are already scaled.
    assert digest(OBJ)==digest(STAGE1/OBJ.name)
    with np.load(STAGE1/'obj.npz') as raw, np.load(STAGE1/'components.npz') as groups:
        xyz = raw['v']
        return {key:xyz[groups[key]] for key in groups.files}


def obj():
    vertices = []
    objects = defaultdict(list)
    name = 'default'
    with OBJ.open(encoding='utf-8-sig') as data:
        for line in data:
            if line.startswith('v '):
                vertices.append(tuple(map(float,line.split()[1:4])))
            elif line.startswith('o '):
                name = line.split(maxsplit=1)[1].strip().removeprefix('rsd021_grozovoy_1945_')
            elif line.startswith('f '):
                indices=[int(v.split('/')[0]) for v in line.split()[1:]]
                indices=[k-1 if k>0 else len(vertices)+k for k in indices]
                objects[name].extend((indices[0],indices[j],indices[j+1]) for j in range(1,len(indices)-1))
    vertices = np.array(vertices)*15
    return {key:vertices[np.array(faces)] for key,faces in objects.items()}


def bounds(tri):
    v = tri.reshape(-1,3)
    return v.min(0),v.max(0)


def survey():
    m = obj()
    out = {k:{'lo':lo.round(5).tolist(),'hi':hi.round(5).tolist(),'triangles':len(m[k])}
           for k,(lo,hi) in ((name,bounds(t)) for name,t in m.items())}
    write_json(D/'OBJ_Inventory.json',out)
    print(len(m),sorted(set(k.split('_')[0] for k in m)))


if __name__=='__main__':
    survey()
