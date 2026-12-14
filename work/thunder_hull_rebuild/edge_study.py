from survey import cut,T,V,C,D
from meshops import unit,normal
from trim import clip
import numpy as np
from collections import Counter
N=unit(normal(T))
for z in [-39.01,-37,-34,-32,-29,-20,-1,0.001,13,15.1,18,22,24,25.4,26,37,38.999,39.001,44,50,57.8,58.2]:
    q,i=cut(T,z)
    good=(N[i,1]>.72)&(q[:,:,1].mean(1)>2.7)
    arr=np.vstack(q[good]); p=arr[np.argmax(arr[:,0])]
    ctr=arr[np.argmin(abs(arr[:,0]))]
    h=q[:,:,1].mean(1)
    above=(q[:,:,1].max(1)>ctr[1]+.10)&(q[:,:,0].max(1)>0)
    print(z,'edge',p[:2].round(5),'ctr',ctr[:2].round(5),'maxX', q[:,:,0].max().round(5),'yex',np.round(q[above,:,:2],3).tolist()[:11])
for length in [(-39,58.25),(-40,58.7),(-44,58.3),(-33,58.3)]:
    ts=[]
    for tri in T:
        for pp in [clip(tri,2,length[0],False),clip(tri,2,length[1],True)]:
            for j in range(1,len(pp)-1):
                ts.append(pp[[0,j,j+1]])
    from meshops import compact,pair_faces
    ts=np.array(ts);v,f,_=compact(ts.reshape(-1,3),np.arange(ts.size//3).reshape(-1,3))
    print(length,len(f),len(pair_faces(v,f,np.zeros(len(f)))))

