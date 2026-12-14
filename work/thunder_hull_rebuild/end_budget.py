from trim import *
from build import label_hull
from meshops import *
from survey import T
from collections import Counter
import numpy as np
for key,cut_bound,positive in [('stern',-37.55,False),('bow',58.25,True)]:
    out=[]
    for t in T:
        pp=clip(t,2,cut_bound,positive)
        for j in range(1,len(pp)-1):out.append(pp[[0,j,j+1]])
    out=np.array(out)
    v,f,_=compact(out.reshape(-1,3),np.arange(out.size//3).reshape(-1,3))
    labels=label_hull(v,f)
    x,y,z=v.T
    locked=(abs(z-cut_bound)<1e-6)
    if positive:locked|=(z>58.6)&(z<63.2)&(y>2.62)&(abs(x)>.62)
    print(key,len(f),'raw pieces',len(pair_faces(v,f,labels)))
    for tol in [.015,.035,.055,.085,.14,.19]:
        ff,ll=simplify(v,f,labels,locked,tol,100,18)
        print(tol,len(ff),len(pair_faces(v,ff,ll)))

