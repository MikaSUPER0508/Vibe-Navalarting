import contextlib,io
with contextlib.redirect_stdout(io.StringIO()):
    import survey_v40 as S
from build_v39 import N, height
from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union
B,c,o,m,p,rep=S.B,S.c,S.o,S.m,S.p,S.rep
np=S.np
np.set_printoptions(precision=3,suppress=True)
for y,x,z in [(8.3355,0,14.55),(10.5455,0,14.57),(15.792,0,14.58),(22.0185,0,13.195),(24.134,0,13.13),
              (12.725,-1.911,15.28),(15.2865,0,-19.74),(18.515,0,-19.9),(8.285,0,-29.19),
              (8.8125,2.586,-26.41),(8.8035,2.586,5.4735)]:
    print('LEVEL',y,x,z)
    found=[]
    for k,t in c.items():
        lo,hi=S.bounds(t)
        if hi[0]<x-.65 or lo[0]>x+.65 or hi[2]<z-.65 or lo[2]>z+.65 or hi[1]<y-.35 or lo[1]>y+.10:continue
        f=t[(np.ptp(t[:,:,1],axis=1)<.006)&(abs(t[:,:,1].mean(1)-y)<.34)]
        if len(f):
            poly=B.outline(f)
            if poly and poly.distance(Point(x,z))<.5 and poly.area>.035:
                print(k,len(f),lo.round(3),hi.round(3),'coverage/voids',poly.geom_type,
                       poly.covers(Point(x,z)),[(np.round(q.bounds,3).tolist(),round(q.area,3)) for q in B.sh.get_parts(poly) if q.area>.03],
                       [np.round(h.bounds,3).tolist() for q in B.sh.get_parts(poly) for h in q.interiors if Polygon(h).area>.01])
    for i,part in p.items():
        q=B.xyz(part,'position')
        if part.get('id') not in ('0','701') or np.linalg.norm((q-[x,y,z])*[1,.8,1])>7:continue
        v,f=N.mesh(part)
        a=S.bounds(v.reshape(-1,1,3))
        if np.all(a[1]>[x-.31,y-.25,z-.60]) and np.all(a[0]<[x+.31,y+.075,z+.60]):
            found.append((i,part.get('id'),[np.round(b,3).tolist() for b in a]))
    if y in (8.8125,8.8035):
        print('bases',found)
    print()
for k in ('midfront47','midfront218','midfront309','midfront1282','midfront1074','midfront1452','midfront1453','midfront1052','midfront1053','midback138','midback803','midback806','midfront503'):
    if k not in c:continue
    t=c[k]; v=np.unique(t.reshape(-1,3),axis=0)
    vm=v.mean(0);_,_,rot=np.linalg.svd(v-vm,full_matrices=False)
    o2=(v-vm)@rot.T
    print(k,len(t),vm,np.ptp(o2,axis=0),vm+rot[0]*o2[:,0].min(),vm+rot[0]*o2[:,0].max())
print('ladder ids',[(r['ids'],r['source']) for r in rep['ladders']])
