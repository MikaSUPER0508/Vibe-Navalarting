import copy

import numpy as np
from counter import frame
from edit import unit
from fair_curves import pchip
from hawse import JOINT, Tube, even_directions, connector
from inspect_inputs import source,cut,crossings
from loft import perimeter
from stern_fair import fair_stern
from stage import HAWSE,HULL,SHELL,V13,V11_BUILD,ng,rvec


def section_surface(p,q,coords):
    result=[]
    for x,y in coords:
        t=np.clip((y-p[:,1])/(q[:,1]-p[:,1]),0.,1.)
        s=p+(q-p)*t[:,None]
        # A single even curve takes each side from the centerline to the
        # same outer support, leaving one round unbroken counter section.
        u=np.abs(s[:,0])/max(s[:,0])
        z=s[:,2]
        polynomial=np.array([np.ones(len(u)),u**1.85,u**3.5]).T
        weights=np.array([1.,1.,1.,1.,1.8,1.8,1.,1.,1.,1.])
        coef=np.linalg.lstsq(polynomial*weights[:,None],z*weights,rcond=None)[0]
        a=min(abs(x)/max(s[:,0]),1.)
        zf=coef@[1.,a**1.85,a**3.5]
        clean=pchip(s[:,0],s[:,2],[np.clip(x,s[0,0],s[-1,0])])[0]
        end_weight=np.clip((1.-a)/.2,0.,1.)
        result.append((1.-end_weight)*clean+end_weight*zf)
    return np.asarray(result)


def build_stern(e,fair=.68,refine=0):
    old=V13["stern"]
    e.remove(old["ids"],"艉柱竖板按一致截面重排")
    op=copy.deepcopy(next(x for x in V13["openings"] if x["name"]=="艉中线"))
    part=e.parts[op["exterior"]]
    s=rvec(part,"scale")
    ring=Tube(rvec(part,"position"),ng.rotation(part.find("rotation")),s[[0,2]]*.5,(-s[1]*.5,s[1]*.5))
    p,q=frame()
    outer=perimeter(np.array([p,q]))
    def depth(xy):
        old_z=[]
        for x,y in xy:
            t=np.clip((y-p[:,1])/(q[:,1]-p[:,1]),0.,1.)
            band=p+t[:,None]*(q-p)
            old_z.append(pchip(band[:,0],band[:,2],[np.clip(x,band[0,0],band[-1,0])])[0])
        return fair*section_surface(p,q,xy)+(1.-fair)*np.array(old_z)
    prior=np.asarray(op["joints"][-2][1])
    a=(prior-ring.center)@ring.frame
    dirs=a[:,[0,2]]/(ring.radii*JOINT)
    foot=ring.points(dirs,JOINT,0.)
    h=ring.frame[:,1]
    seat=[]
    for v in foot:
        pos=0.
        for _ in range(10):
            pt=v+h*pos
            pos=float(np.clip(pos+(depth(pt[None,:2])[0]-pt[2])/h[2],-.105,.104))
        seat.append(v+h*pos)
    seat=np.array(seat)
    # Start on the player's existing vertical run. A new fit at the
    # intermediate points tracks the normals of neighboring long plates.
    xy=outer[:,:2]*.47+seat[:,:2]*.53
    mid=np.c_[xy,depth(xy)]
    l=len(p);n=len(outer)
    end=[0,l-1,l,n-1]
    mid[end]=.47*outer[end]+.53*seat[end]
    mid,seat=fair_stern(outer,mid,seat,h,(seat-ring.center)@h)
    ids=[]
    added_seat=[]
    middle_levels=[]
    for j in range(n):
        k=(j+1)%n
        rows=[outer,mid,seat] if j not in (l-1,n-1) else [outer,seat]
        added_seat.append(seat[j])
        if j not in (3,4,5):
            for a,b in zip(rows,rows[1:]):
                v=np.array([a[j],a[k],b[k],b[j]])
                ids.append(e.slab(HULL,v,v+[0.,0.,.105],SHELL,role="艉柱横竖共面整板",armor=0))
            continue
        # Carry three short central divisions all the way to the ring.
        # Each bottom edge stays on its unmodified armor seam.
        base=(outer[j]+outer[k])*.5
        middle=(mid[j]+mid[k])*.5
        mask=np.argsort(mid[:l,0])
        middle[2]=.55*middle[2]+.45*pchip(mid[:l][mask,0],mid[:l][mask,2],[middle[0]])[0]
        a=(seat[j]+seat[k])*.5
        axispos=(a-ring.center)@ring.frame[:,1]
        angle=(dirs[j]+dirs[k])*.5
        angle/=np.linalg.norm(angle)
        top=ring.points(angle[None,:],JOINT,axispos)[0]
        added_seat.append(top)
        middle_levels.append(middle.tolist())
        splits=(base,middle,top)
        for a,b,u,v in zip(rows,rows[1:],splits,splits[1:]):
            for shape in ((a[j],u,v,b[j]),(u,a[k],b[k],v)):
                poly=np.asarray(shape)
                ids.append(e.slab(HULL,poly,poly+[0.,0.,.105],SHELL,role="艉环下缘顺弧竖板",armor=0))

    # Rebuild the complete lower sleeve. The old outer border was offset
    # using the opposite end's normal, which distorted the annulus at the
    # counter. Each end now increases thickness in its own bore plane.
    low_ids=[int(i) for i,(g,r) in V11_BUILD["new"].items() if r=="艉中线锚窝底座至导管"]
    e.remove(low_ids,"原艉锚道内衬穿模")
    core=e.parts[op["barrel"]]
    centroid=rvec(core,"position")
    cv=ng.rotation(core.find("rotation"))
    radii=rvec(core,"scale")[[0,2]]*.5
    old_near=np.asarray(op["joints"][0][1])
    old_far=np.asarray(op["joints"][1][1])
    near_depth=ring.span[0]+.014
    core_depth=(old_far.mean(0)-centroid)@cv[:,1]
    neck=Tube(centroid,cv,radii,(-.5,.5))
    near=ring.points(dirs,JOINT,near_depth)
    unit_dirs=even_directions(near,near.mean(0),cv,radii)
    far=neck.points(unit_dirs,JOINT,core_depth)
    around_a=ring.points(dirs,.978,near_depth)
    around_b=neck.points(unit_dirs,1.16,core_depth)
    aim=op["deck_end"]
    outer_start=ring.center+h*(ring.span[1]+.48)
    near_center=ring.center+h*near_depth
    core_center=centroid+cv[:,1]*core_depth
    other_core=np.asarray(op["joints"][3][1]).mean(0)
    neck_cap=np.asarray(op["axis"][1])
    deck_extra=rvec(e.parts[aim],"position")+ng.rotation(e.parts[aim].find("rotation"))[:,1]*.20
    first=e.next_id
    connector(e,near,far,around_a,around_b,"艉锚口同轴封闭过渡")
    for i in range(first,e.next_id):
        e.new[i][2].find("color").set("hex","3A444C")
    op["joints"][0]=[op["exterior"],near.tolist()]
    op["joints"][1]=[op["barrel"],far.tolist()]
    op["joints"][-2]=[op["exterior"],np.asarray(added_seat).tolist()]
    op["clear_path"]=[v.tolist() for v in (outer_start,near_center,core_center,other_core,neck_cap,deck_extra)]
    e.plan["stern"]=dict(ids=ids,bands=[r.tolist() for r in (outer,mid,seat)],connector=list(range(first,e.next_id)),
                      before_liner=low_ids,boundary=outer.tolist(),collar=op["exterior"],curve_divisions=middle_levels)
    return op

