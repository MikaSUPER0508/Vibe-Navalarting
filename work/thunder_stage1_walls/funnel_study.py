from section_shapes import C,V
from flats import plane_patches
import numpy as np
for k in ['midfront3','midback3']:
    t=V[C[k]][:,::-1]
    print(k)
    for n,d,u,w,p,faces in plane_patches(t,.22):
        q=np.asarray(p.exterior.coords)[:-1]
        xyz=q[:,0:1]*u+q[:,1:2]*w+d*n
        if abs(n[1])<.12:continue
        print('n',n.round(3),'area',round(p.area,2),'faces',faces,'min',xyz.min(0).round(3),'max',xyz.max(0).round(3),'holes',len(p.interiors),round(d,4))

