import numpy as np

from model17 import HULL,FLOOR,WOOD,RIM,GRAY,METAL,WOOD_COLOR
from inspect_inputs import cut,crossings
from proof import seams_at,outboard
from fair_curves import pchip
from source17 import trilon,named

A,B,C=87.06,97.8,106.
BASE=np.array([87.06,88.59333,90.12667,91.66,93.195,94.73,96.265,97.8,99.2,100.6,102.,104.55,106.])
EXTRA=np.array([89.54,98.66,103.32])


def hull_repair(e):
    mesh=e.meshes
    faces=named(trilon(),"gsb038_schlieffen_1944_bow")
    # The knuckle crosses the side of the raised forecastle from its
    # lower edge near 88 m to the underside of the deck at 98 m.
    old=e.groups[HULL]
    rows=seams_at(mesh,old,4.28,False)
    source_nodes=[(87.06,5.531),(88.59333,5.553),(90.12667,6.17),(91.66,6.44),
                  (93.195,6.81),(94.73,7.19),(96.265,7.37),(97.8,7.58),
                  (99.20,7.12),(100.60,6.90),(102.,6.63),(104.55,6.63),(106.,6.63)]
    y_arr=np.array(source_nodes)
    splice=np.unique(np.r_[BASE,EXTRA])
    ref=[
        [82.46,9.7695,7.73551],[97.8,9.7694,7.73977],[102.,9.26780,7.74630],[106.,8.72588,7.76834],
    ]
    ref=np.array(ref)
    # Use the actual right rim's outer bottom edge at each existing
    # deck station. The innermost deck boundary remains on its old line.
    rids=[1400,1408,1416]
    for j,z in enumerate(ref[:,0]):
        hs=[]
        for i in rids:
            v=mesh[i][0]
            hits=v[(abs(v[:,2]-z)<.00024)&(v[:,0]>0)]
            if len(hits):
                edge=hits[hits[:,0]>hits[:,0].max()-.00019]
                hs.append((float(edge[:,0].max()),float(edge[:,1].min())))
        assert hs,(z,rids)
        ref[j,1:]=np.mean(hs,axis=0)
    xx=outboard(rows,splice,1.)[:,0]
    assert np.isfinite(xx).all()
    lowids=[i for i in old if (v:=mesh[i][0])[:,2].min()>=A-.00016
            and v[:,2].max()<=C+.00016 and abs(v[:,1].min()-4.28)<.00018]
    upperids=[i for i in old if (v:=mesh[i][0])[:,2].min()>=A-.00016
              and v[:,2].max()<=C+.00016 and v[:,1].min()>5.4999]
    lroof=[i for i in e.groups[FLOOR]+e.groups[WOOD]+e.groups[RIM]
           if (v:=mesh[i][0])[:,2].min()>=A-.00016 and v[:,2].max()<=B+.00016
           and v[:,1].min()>=5.3899 and v[:,1].max()<=5.5001]
    e.deleted.update({i:"重做红标共截面与实测折线" for i in lowids+upperids+lroof})
    assert {1376,1387,1396,1404,6030,6033,6034,6037,6044,7451,7453,7454,7462,7463}<=e.deleted.keys()
    # Marks on the roof rim cover the long ends. Re-slice both sides so
    # every 701 can still use the same aft and forward sections.
    for i in [1399,1400,1407,1408,1415,1416]:
        v=mesh[i][0].copy()
        lo,hi=v[4:,2].mean(),v[:4,2].mean()
        course=np.r_[lo,splice[(splice>lo+.0002)&(splice<hi-.0002)],hi]
        for a,b in zip(course,course[1:]):
            fa=(a-lo)/(hi-lo)
            fb=(b-lo)/(hi-lo)
            q=np.r_[v[4:]*(1.-fb)+v[:4]*fb,v[4:]*(1.-fa)+v[:4]*fa]
            e.add(RIM,q,GRAY,role="红标勾边共截面",armor=5)
        e.deleted[i]="重分红标顶缘并贴合甲板"
    def body(yz):
        z,y=yz
        s=cut(faces,2,float(z))
        xs=crossings(s,1,[float(y)],0)[0]
        return max(xs,default=np.nan)
    us=[]
    for k,z in enumerate(splice):
        topx,top_y=[np.interp(z,ref[:,0],ref[:,j]) for j in (1,2)]
        h=float(np.interp(z,y_arr[:,0],y_arr[:,1]))
        h=np.clip(h,5.525,top_y-.055)
        x0=xx[k]
        x1=body((z,5.39))
        x2=body((z,5.50))
        xh=topx if z<98.66 else body((z,h))
        if z<90.12667:
            # The original plate edge is proud at the aft end.
            slope=(z-A)/(90.12667-A)
            x1=(1.-slope)*np.interp(z,[A,90.12667],[10.0303,9.6724])+slope*x1
        ux=x1 if z<88.59 else x2
        if z<89.54:
            x2=topx
        if z==C:
            x1=7.619
            x2=7.58110
            xh=8.17884
        if z==B:
            x1=(x1+x2)*.5
        if z>=B:
            # Here the deck below is inside the curved side. The upper
            # wall and the lower shell share their 5.50 m section.
            ux=x2
        if z < 88.59:
            ux=x1
        us.append(np.array([[x0,4.28,z],[x1,5.39,z],[ux,5.50,z],
                           [x2,5.50,z],[xh,h,z],[topx,top_y,z]]))
    # At the unmodified forward splice the exterior nodes are the actual
    # adjacent 701 underside. This keeps the existing transition outside scope.
    for r,y in ((3,5.50),(4,6.63)):
        pts=[]
        for i in old:
            v=mesh[i][0]
            if v[:,2].max()>C+.001:
                a=v[(abs(v[:,2]-C)<.00024)&(abs(v[:,1]-y)<.0002)&(v[:,0]>0)]
                pts.extend(a[:,0])
        if pts:
            us[-1][r,0]=max(pts)
    us[-1][2,0]=us[-1][3,0]
    refl=np.array([-1.,1.,1.])
    def row(a,b):
        return np.array([a,a*refl,b*refl,b])
    selected=[]
    for a,b in zip(us,us[1:]):
        if b[0,2]<=B+1.e-6:
            selected.append(e.slab(HULL,row(a[0],a[1]),row(b[0],b[1]),GRAY,role="红标下壳共边"))
            # Complete lower deck reaches its actual edge. Half breadths
            # follow the common 701 section at both vertical offsets.
            for p,q,g,color,wood in ((5.39,5.49,FLOOR,METAL,False),(5.49,5.50,WOOD,METAL,False)):
                def panel(s,y):
                    x=s[1,0]+(s[2,0]-s[1,0])*(y-5.39)/.11
                    return np.array([x,y,s[0,2]])
                selected.append(e.slab(g,row(panel(a,p),panel(a,q)),row(panel(b,p),panel(b,q)),
                                       color,role="红标露沿原折线随壳",armor=5,wooden=wood))
        else:
            selected.append(e.slab(HULL,row(a[0],a[3]),row(b[0],b[3]),GRAY,role="红标下壳共边"))
        for j,k in ((3,4),(4,5)):
            selected.append(e.slab(HULL,row(a[j],a[k]),row(b[j],b[k]),GRAY,role="OBJ上舷折角共边"))
    e.plan["red"]=dict(raw_ids=[i for i,p in e.parts.items() if p.find("color").get("hex")=="FF0000"],
                        rebuilt=selected,sections=np.asarray(us).tolist(),rim=ref.tolist())

