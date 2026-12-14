from pathlib import Path
import sys
import numpy as np
from build import C,V,HULL_KEYS,faces,label_hull,hull_lock
from meshops import *
p,f,_=compact(V,faces(HULL_KEYS)[:,::-1])
l=label_hull(p,f)
for tol in [.12,.19,.26,.40]:
    ff,ll=simplify(p,f,l,hull_lock(p),tol,940,18)
    print(tol,len(ff),len(pair_faces(p,ff,ll)),flush=True)
for k in ('midfront','midback','stern'):
    print(k)
    for a in C.files:
        if not a.startswith(k):continue
        t=V[C[a]]
        lo=t.min((0,1)); hi=t.max((0,1))
        if (hi[1]-lo[1]>1.6 and (hi[1]>14 and lo[1]>7 or k=='stern' and lo[1]<-1.3)):
            print(a,len(t),lo.round(2),hi.round(2))

