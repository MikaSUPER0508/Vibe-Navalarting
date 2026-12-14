from rebuild_hull import B,V,C,T,AFT,FORE
from meshops import *
from collections import Counter
import numpy as np
from trim import clip
for lab,arr in [('anchor', [f'bow{i}' for i in B.ANCHOR_R]),('rim',B.RIMS)]:
    raw=V[B.faces(arr)][:,::-1]
    if lab=='rim':
        raw=raw[unit(normal(raw))[:,1]>.63]
    p,f,_=compact(raw.reshape(-1,3),np.arange(raw.size//3).reshape(-1,3))
    print(lab,len(f),len(pair_faces(p,f,np.zeros(len(f)))))
    for tol in [.002,.006,.012,.02,.035,.05,.075,.1]:
        ff,ll=simplify(p,f,np.zeros(len(f)),np.zeros(len(p),bool),tol,100,18)
        print(tol,len(ff),len(pair_faces(p,ff,ll)))
print('mirror')
for forward, z in [(True,FORE),(False,AFT)]:
    out=[]
    for tri in T:
        p=clip(tri,2,z,forward)
        for j in range(1,len(p)-1):
            out.append(p[[0,j,j+1]])
    t=np.array(out);good=np.linalg.norm(normal(t),axis=1)>1e-9;t=t[good]
    def k(q):
        return tuple(sorted(tuple(row) for row in np.round(q,4)))
    keys={k(q):i for i,q in enumerate(t)}
    pos=(t[:,:,0].min(1)>-.00002)&(unit(normal(t))[:,0]>.025)
    neg_ids={}
    for i in np.flatnonzero(pos):
        j=keys.get(k(t[i]*[-1,1,1]))
        if j is not None and i!=j:
            neg_ids[i]=j
    print(forward,'mirrored pair available',len(neg_ids),'of',len(t))
    for i,(lo,hi) in enumerate([(-100,2.65),(-100,3.4),(-100,4.4),(-1.35,2.95),(-2.5,3.15),(-3.0,3.15)]):
        print(lo,hi,sum(lo<t[j,:,1].min() and hi>=t[j,:,1].max() for j in neg_ids))

