import copy

import numpy as np

from aft import tail_guides
from base import REFLECT, SHELL, HULL, V11_BUILD, V12, ng, roles, rvec
from fair_curves import pchip
from hawse import JOINT, Tube
from loft import perimeter


def frame():
    low,top=tail_guides()[-2:]
    t=(1.777-low[:,1])/(top[:,1]-low[:,1])
    start=np.flatnonzero(low[:,0]+t*(top[:,0]-low[:,0])>.575)[-1]
    lower=np.r_[low[start:]*REFLECT,low[start:][::-1]]
    upper=np.r_[top[start:]*REFLECT,top[start:][::-1]]
    return np.array([lower,upper])


def counter(edit):
    old=roles(edit,lambda g,r:r in ("艉环口齐面整板","艉柱竖向整板"))
    edit.remove(old,"从装甲带到翘艉恢复长竖向外板")
    p,q=frame()
    outer=perimeter(np.array([p,q]))
    spec=copy.deepcopy(next(spec for spec in V11_BUILD["openings"] if spec["name"]=="艉中线"))
    i,points=V12["stern"]["joint"]
    part=edit.parts[i]
    ring=Tube(rvec(part,"position"),ng.rotation(part.find("rotation")),rvec(part,"scale")[[0,2]]*.5,(-.131,.131))
    old_seat=np.asarray(points)
    dirs=((old_seat-ring.center)@ring.frame)[:,[0,2]]/(JOINT*ring.radii)
    assert len(dirs)==len(outer)
    assert len(old)==2*len(outer)-2

    def vertical(xy):
        values=[]
        for x,y in xy:
            t=np.clip((y-p[:,1])/(q[:,1]-p[:,1]),0.,1.)
            band=p+t[:,None]*(q-p)
            fit=pchip(band[:,0],band[:,2],[np.clip(x,band[0,0],band[-1,0])])[0]
            values.append(fit)
        return np.asarray(values)

    seed=ring.points(dirs,JOINT,0.)
    joints=[]
    for seed_i in seed:
        a=ring.frame[:,1]
        pos=0.
        for _ in range(10):
            pt=seed_i+a*pos
            residual=vertical(pt[None,:2])[0]-pt[2]
            pos=float(np.clip(pos+residual/a[2],-.106,.106))
        joints.append(seed_i+a*pos)
    seat=np.asarray(joints)
    xy=outer[:,:2]*.47+seat[:,:2]*.53
    mid=np.c_[xy,vertical(xy)]
    end_pairs=[0,len(p)-1,len(p),len(outer)-1]
    mid[end_pairs]=.47*outer[end_pairs]+.53*seat[end_pairs]
    new=[]
    for j in range(len(outer)):
        k=(j+1)%len(outer)
        # The two return panels remain continuous. The other panels follow
        # the full vertical bow of the stern above or below the aperture.
        courses=(outer,seat) if j in (len(p)-1,len(outer)-1) else (outer,mid,seat)
        for a,b in zip(courses,courses[1:]):
            slab=np.array([a[j],a[k],b[k],b[j]])
            item=edit.slab(HULL,slab,slab+[0.,0.,.105],SHELL,role="艉柱贯通竖板",armor=0)
            new.append(item)
    spec["joints"][-2]=[i,seat.tolist()]
    edit.plan["stern"]=dict(opening=spec,boundary=outer.tolist(),bands=[a.tolist() for a in (outer,mid,seat)],
                            ids=new, axial_insertion_m=((seat-ring.center)@ring.frame[:,1]).tolist(),
                            skin_residual_m=(seat[:,2]-vertical(seat[:,:2])).tolist())
    return spec

