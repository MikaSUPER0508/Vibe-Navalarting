from collections import Counter
import json
from pathlib import Path
import shutil
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
V6 = HERE.parent / 'schlieffen_v6'
sys.path.insert(0, str(V6))
from build_v6 import pipe_mesh
from mesh_patch import source
from sections import source_arrays, components
from survey import GAME, WORK, bounds, ng, sha
from validate import load

LIVE = GAME / '施里芬_船体阶段1_V6.na'
INPUT = HERE / 'Input_V6.na'
OBJ = WORK / 'Source.obj'
FINAL = HERE / '施里芬_船体阶段1_V7.na'


def gauge(vertices, faces=ng.F):
    triangles = vertices[faces]
    n = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    length = np.linalg.norm(n, axis=1)
    normal = n[length > 1.e-9] / length[length > 1.e-9, None]
    return float(np.ptp(vertices @ normal.T, axis=0).min()) if len(normal) else 0.


def summary():
    if not INPUT.exists():
        with INPUT.open('xb') as dst, LIVE.open('rb') as src:
            shutil.copyfileobj(src, dst)
    p, g, m = load(INPUT)
    grp = {i:[name for name, ids in g.items() if i in ids] for i in p}
    skin = {}
    for i, e in p.items():
        if m[i] is None and e.get('id') == '1148':
            m[i] = pipe_mesh(e)
        if m[i] is not None:
            v, f = m[i]
            skin[i] = dict(bounds=bounds(v), center=v.mean(0).tolist(), groups=grp[i],
                           color=e.find('color').get('hex'), physics=e.get('ignorePhysics'), id=e.get('id'),
                           volume=ng.volume(v, f), thickness=gauge(v, f))
    print('SHA', sha(INPUT), 'original', sha(OBJ), 'parts', len(p), 'groups', {k:len(v) for k,v in g.items()})
    print('anchors', Counter(int(np.sign(skin[i]['center'][0])) if skin[i]['center'][2]>0 else 0
                             for i in g['锚窝与锚筒'] if i in skin))
    print('unsupported anchors', [(i,p[i].get('id')) for i in g['锚窝与锚筒'] if i not in skin])
    thin = {i:v for i,v in skin.items() if v['id']=='701' and (v['volume']<.0001 or v['thickness']<.02)}
    print('affected thin', len(thin), Counter((tuple(v['groups']),v['physics'],v['center'][2]>100,v['center'][2]<-100) for v in thin.values()))
    print('green', [(i,v['bounds'],v['groups']) for i,v in skin.items() if v['color'].upper() in ('00FF00','00FF00FF')])
    picks=('4134','4135','4136','4137','4138','4139','4227','4230','4272','4273','4274','4275','4276','4277','4364','4367','4409','4420','4467','4468')
    for i in picks:
        print(i,skin.get(i))
    (HERE/'Original.json').write_text(json.dumps(dict(parts=len(p),groups={k:len(x) for k,x in g.items()},
        sha256=sha(INPUT),obj_sha256=sha(OBJ),thin=list(thin),meshes=skin),ensure_ascii=False,indent=2),encoding='utf8')
    v, objects, primary = source_arrays()
    lo,hi = [(-9.,5.,93.),(9.,26.,135.)]
    print('Source candidates above forward deck (detached elements)')
    fits = []
    for (name, material), faces in objects.items():
        w = v[faces]; lim=np.asarray(bounds(w.reshape(-1,3)))
        if (lim[0,1] >= 4.8 and lim[1,1] <= 28. and lim[1,0]>=lo[0] and lim[0,0]<=hi[0] and lim[0,2]<144.
                and not any(q in name.lower() for q in ('aa_', 'gun', 'turret', 'barrel', 'cannon'))):
            fits.append((name,material,len(faces),lim.tolist()))
    (HERE/'UpperObjects.json').write_text(json.dumps(fits,ensure_ascii=False,indent=2),encoding='utf8')


if __name__ == '__main__':
    summary()
