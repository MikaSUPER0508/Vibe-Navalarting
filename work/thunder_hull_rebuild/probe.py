from survey import T,cut,V,C
from meshops import normal,unit
import numpy as np
for z in [-34,-32,-30,-27,-23,-20,-12,0.0001,10,20,30,39.01,47,51,54,55.5,57.9,58.5]:
    q,ids=cut(T,z)
    small=q[:,:,1]<=2.8
    t=sorted(set(tuple(np.round(v,4)) for v in q.reshape(-1,3) if v[0]>=-1e-5 and v[1]<=2.81),key=lambda v:v[1])
    low=np.asarray(t[0])
    kept=[v for v in t if abs(v[1]-low[1])<.03]
    print(z,len(t),'bottom',kept,'upper',max(v[1] for v in t))
q,i=cut(T,2.8,1)
q=q[(q[:,:,0].mean(1)>0)&(q[:,:,2].max(1)>-30)&(q[:,:,2].min(1)<58.)]
z=np.unique(np.round(q[:,:,2].ravel(),4));print('top',len(z),z)
from itertools import permutations,product
import native_geometry as N
grid=np.array([[1,1,1],[0,1,1],[1,0,1],[0,0,1],[1,1,0],[0,1,0],[1,0,0],[0,0,0]])
ix={tuple(v):i for i,v in enumerate(grid)}
sets=lambda f:set(tuple(sorted(t)) for t in f)
for ax in range(3):
    result=[]
    for axes in permutations(range(3)):
        for flips in product([0,1],repeat=3):
            p=np.array([ix[tuple(q[list(axes)]^flips)] for q in grid])
            if N.volume(grid[p],N.F)<0 or axes[2]!=ax: continue
            diff=sets(p[N.F])^sets(N.F)
            result.append((len(diff),p))
    print('axis',ax,sorted({r[0] for r in result}))

