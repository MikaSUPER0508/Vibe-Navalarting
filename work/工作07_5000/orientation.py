import itertools
import numpy as np
from native_geometry import F, mesh, volume, PRE, fmt

cube = np.array([[-1,-1,1],[1,-1,1],[-1,1,1],[1,1,1],[-1,-1,-1],[1,-1,-1],[-1,1,-1],[1,1,-1]])
lookup = {tuple(v): i for i,v in enumerate(cube)}
orders = [np.array([lookup[tuple(v)] for v in cube[:,axis]*sgn]) for axis in itertools.permutations(range(3)) for sgn in itertools.product((-1,1),repeat=3)]

def forward_score(v):
    normal = np.cross(v[1]-v[0],v[2]-v[0])+np.cross(v[1]-v[2],v[3]-v[2]); dz=v[:4,2].mean()-v[4:,2].mean()
    return (normal[2]/max(1e-15,np.linalg.norm(normal)),dz)

def orient(vertices, keep_surface=False):
    v=np.asarray(vertices,float)
    sign=volume(v,F)>0
    viable=[]
    for order in orders:
        a=v[order]; n,d=forward_score(a)
        if d<1e-9 or n<1e-9 or volume(a,F)<=1e-11:continue
        if keep_surface:
            orig={tuple(sorted(f)) for f in F}
            changed=[f for f in order[F] if tuple(sorted(f)) not in orig]
            for f in changed:
                side=next(np.unique(F[j:j+2]) for j in range(0,12,2) if set(f)<=set(F[j:j+2].flatten())); pts=v[side]; nn=np.cross(pts[1]-pts[0],pts[2]-pts[0]); height=abs((pts[3]-pts[0])@nn)/max(np.linalg.norm(nn),1.e-20)
                if height>1e-6:break
            else: viable.append((n,d,order));continue
            continue
        viable.append((n,d,order))
    if not viable: raise ValueError(('no valid forward orientation',v))
    return max(viable,key=lambda x:x[:2])[2]

