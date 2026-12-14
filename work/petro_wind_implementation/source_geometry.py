from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'petro_wind_study'))
from fit_cap import *
from profile import glom

g,sg=support_groups()
for height in (15.333,15.354,16.5045,16.6635,16.6845):
    q=edges_at_level(M,height)
    print('Y',height)
    for a,b in q:
        if min(a[0],b[0])>=-3.49 and max(a[0],b[0])<=3.49 and min(a[2],b[2])>=15.8 and np.linalg.norm(np.array(a)-b)>.9:
            print(a,b)
for i,g in enumerate(sg):
    q=g.reshape(-1,3)
    if q[:,0].mean()<0 or q[:,2].mean()<16.33: continue
    a,b=q.min(0),q.max(0)
    hits=M[np.all(M[:,:,[0,2]].min(1)>=a[[0,2]]-.012,axis=1)&np.all(M[:,:,[0,2]].max(1)<=b[[0,2]]+.012,axis=1)&(M[:,:,1].min(1)>=15.3539)&(M[:,:,1].max(1)<=16.6636)]
    print('RIB',i,a,b)
    for t in connected(hits):
        if len(t)<4:continue
        print(len(t))
        points=np.unique(t.reshape(-1,3),axis=0)
        for y in np.unique(points[:,1]):
            print(y,points[np.isclose(points[:,1],y)][:,[0,2]].tolist())

