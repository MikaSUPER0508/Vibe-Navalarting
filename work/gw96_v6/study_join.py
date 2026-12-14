from pathlib import Path
import sys
import json
from collections import Counter

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'gw96_v5'))
from rework import F, np, normals, load

parts,v,colors=load(D/'input.na')
ids=[int(p.get('instanceId')) for p in parts]
g={i:v[k] for k,i in enumerate(ids)}


def normal(q,inds):
    n=normals(q[np.array(inds)[None,:]])[0]
    mag=np.linalg.norm(n)
    return n/mag if mag>1e-10 else n


def angle(a,b):
    return float(np.rad2deg(np.arccos(np.clip(a@b,-1.,1.))))


afters=sorted(set(range(2446,2461))|set(range(2741,2745)))
fores=sorted(set(range(2466,2481))|set(range(2745,2749)))
for p,q in zip(afters,fores):
    a,b=g[p],g[q]
    print('seam',p,q,'angle',round(angle(normal(a,[6,0,2]),normal(b,[4,0,6])),3),
          'x given',a[[6,2],0].round(4).tolist(),b[2,0].round(4))
print('crown',angle(normal(g[2749],[6,0,2]),normal(g[2751],[4,0,6])))
