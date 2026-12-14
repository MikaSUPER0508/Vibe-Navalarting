from survey import cut,T
from meshops import normal,unit
import numpy as np
N=unit(normal(T))
for z in [43.,47.,50.5,52.,53.,55.,56.7,57.3,58.,58.25]:
    seg,ix=cut(T,z)
    good=(N[ix,1]>.72)&(seg[:,:,1].mean(1)>2.7)
    q=np.array(sorted(np.unique(np.round(seg[good].reshape(-1,3),6),axis=0),key=lambda a:-a[0]))
    print(z,q[:8,:2].round(5))

