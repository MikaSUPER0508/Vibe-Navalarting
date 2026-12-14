from study import *
from orthogonal import SourceHull, cut
from build import native
p,v,c=load(D/'input.na')
for part,w,color in zip(p,v,c):
    i=int(part.get('instanceId'))
    if i in {1084,1085,1086,1087,1120,1121,1122,1123,1132,1133,1134,1135} or 1910<i<2142 and w[:,1].max()>4.93 and color=='65727B':
        print(i,np.round(w[[0,1,2,3,4,5,6,7]],3).tolist())
s=SourceHull()
for z in [40,50,60,65,70,75,79.72,87.8,93,96.8,100.5,103.1,105.5]:
    q=np.unique(np.round(s.section(z)[0].reshape(-1,2),4),axis=0)
    print('PROFILE',z,q[(q[:,0]>.01)&(q[:,1]>2)&(q[:,1]<7.5)].tolist())
for y in [-6.8,-6.7,-6.5,-6,-5,-4,-3,-2,-1,0,.75,2,4,5,6,7,8,9,10,10.6,10.8]:
    h=cut(s.tris[:,:,[0,2,1]],y).reshape(-1,2)
    q=h[h[:,1].argmax()]
    print('STEM',y,q.round(5))
