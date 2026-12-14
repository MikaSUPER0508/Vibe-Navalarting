from section_shapes import C,V
from collections import Counter
import numpy as np
for k in ['midfront3','midback3']:
    p=np.unique(V[C[k]].reshape(-1,3),axis=0)
    center=(p[:,2].min()+p[:,2].max())/2
    print(k,'n',len(p),'center',center)
    for slope in [.274,.2985,.306,.434,.455,.46]:
        q=p[:,1]-slope*(p[:,2]-center)
        print('slope',slope,sorted(Counter(round(x,2) for x in q if x>8.9).items(),key=lambda u:-u[1])[:17])
    p=p[p[:,0]>=0]
    for x in np.unique(p[:,0]):
        q=p[p[:,0]==x]; q=q[q[:,1]>9.05]
        if len(q)>=2:
            print(round(x,4),q[:,1:].round(3).tolist())

