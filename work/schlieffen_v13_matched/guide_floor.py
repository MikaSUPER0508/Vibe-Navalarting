from base import *
import numpy as np
from edit import unit

_,p,g,m=read_full(CANDIDATE)
d=np.load(HERE/"source_guides.npz")
h={i:v[f] for i,(v,f) in m.items() if p[i].get("id")=="701"}
for k in d.files:
    if not k.startswith("gm065_firelead"):
        continue
    v=np.unique(d[k].reshape(-1,3),axis=0)
    c=(v.min(0)+v.max(0))/2.
    fit=[]
    for dx in (0.,-.16,-.36,-.58,-.82):
        q=np.array([c[0]+dx*np.sign(c[0]),18.,c[2]])
        group=[f for f in h.values() if (f[:,:,[0,2]].min((0,1))<=q[[0,2]]).all() and (f[:,:,[0,2]].max((0,1))>=q[[0,2]]).all()]
        if group:
            hit=ng.ray_hits(q,np.array([0.,-1.,0.]),np.concatenate(group))
            fit.append(18.-hit.min() if len(hit) else -99.)
        else:
            fit.append(-99.)
    print(k,np.round(c,3),round(v[:,1].min(),3),np.round(fit,3))

