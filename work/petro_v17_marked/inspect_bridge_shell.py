from geom17 import *
from collections import Counter
def boundary_points(tris,y):
    pts=[]
    for t in tris:
        dy=t[:,1]-y
        for i,j in ((0,1),(1,2),(2,0)):
            if dy[i]*dy[j]<0:
                p=t[i]+(t[j]-t[i])*dy[i]/(dy[i]-dy[j])
                pts.append(p[[0,2]])
    return np.unique(np.round(pts,5),axis=0)
t=ranked[0]
boxidx=(t[:,:,2].min(1)>12.89)&(t[:,:,2].max(1)<18.35)&(t[:,:,1].max(1)>13.025)&(t[:,:,1].min(1)<15.226)
t=t[boxidx]
print('OBJ shell vertex y counts',Counter(t[:,:,1].round(3).flatten()).most_common(26))
for y in (13.04,13.09,13.2,13.35,14.16,14.31,14.5,14.7,14.95,15.13,15.201,15.225):
 pts=boundary_points(t,y)
 half=pts[(pts[:,0]>=-.002)&(pts[:,1]>13.4)]
 from scipy.spatial import ConvexHull
 if len(half)>3:
    k=ConvexHull(half).vertices
    print(y,len(half),half[k].round(3).tolist())
for i in [15559,15577,15578,15595,15596,15601,15604,15607,15612,15613,15614,15617,15633,15635,15636,15637,15666,15675,16151,16152,640,641]:
 e=current[i];v,f=ng.mesh(e); print(i,note(i),color(e),bbox(e),np.round(v[:4],3).tolist())

