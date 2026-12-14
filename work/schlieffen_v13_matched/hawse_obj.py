import copy

import numpy as np
from shapely.geometry import Polygon

from anchor_probe import boundaries
from apertures import BOW_RECESS, projected_rim, sorted_profile, transition
from base import HAWSE, SHELL, V11_BUILD, ng, roles, rvec
from edit import unit
from fair_curves import pchip
from hawse import COLLAR, JOINT, WELL, Tube, connector, even_directions, frame_for
from inspect_inputs import source
from loft import plate_inward
from throat import local


class BowSurvey:
    def __init__(self):
        hull=source()["bow_1_0.0"]
        self.outline=next(v for v in boundaries(hull) if len(v)==8 and v[:,0].mean()>.5)
        self.skin=hull[(hull[:,:,0].min(1)>.5)&(hull[:,:,1].max(1)>4)&(hull[:,:,2].max(1)>131.)]
        a,b,c=self.skin[:,:,1:].transpose(1,0,2)
        d=np.stack((b-a,c-a),axis=2)
        valid=abs(np.linalg.det(d))>1.e-10
        self.anchor=a[valid]
        self.inverse=np.linalg.inv(d[valid])
        self.xyz=self.skin[valid,:,0]

    def values(self,yz):
        r=np.einsum("ijk,pik->pij",self.inverse,yz[:,None,:]-self.anchor)
        valid=(r>=-1.e-7).all(2)&(r.sum(2)<=1.+1.e-7)
        xs=self.xyz[:,0]+r[:,:,0]*(self.xyz[:,1]-self.xyz[:,0])+r[:,:,1]*(self.xyz[:,2]-self.xyz[:,0])
        x=np.where(valid,xs,-np.inf).max(1)
        return np.where(np.isfinite(x),x,np.nan)


def fair_x(grid,yz):
    values=[]
    for y,z in yz:
        heights=np.array([np.interp(z,row[:,2],row[:,1]) for row in grid])
        widths=np.array([np.interp(z,row[:,2],row[:,0]) for row in grid])
        values.append(pchip(heights,widths,[np.clip(y,heights[0],heights[-1])])[0])
    return np.asarray(values)


def fitted_ring(outline):
    center=outline.mean(0)
    _,_,basis=np.linalg.svd(outline-center)
    normal=basis[-1]*np.sign(basis[-1,0])
    frame=frame_for(normal,basis[0])
    xy=((outline-center)@frame)[:,[0,2]]
    poly=Polygon(xy).convex_hull
    assert poly.is_valid
    local=np.array(poly.centroid.coords[0])
    center+=frame[:,[0,2]]@local
    bounds=np.ptp(xy,axis=0)*.5
    return center,frame,bounds*np.array([.84,.86])


def physical_bowl(edit, outer, grid):
    survey=BowSurvey()
    _,_,vertices,_=local()
    # This is the continuous 12-edge rim of the tube circled in the
    # side-elevation screenshot, above the separate lower shell boundary.
    raw=vertices[[59,68,81,86,84,75,50,39,22,9,13,33]]
    center,frame,radii=fitted_ring(raw)
    radii*=np.array([.975/.84,.975/.86])
    c=center[1:]
    directions=outer[:,1:]-c
    direction_length=np.linalg.norm(directions,axis=1)
    src_lip=projected_rim(raw,(1,2),c,directions)
    outer_form=BOW_RECESS.copy()
    upper=outer_form[:,0]>6.7
    outer_form[upper,0]+=.22*(outer_form[upper,0]-6.7)
    crest=projected_rim(np.c_[np.zeros(len(outer_form)),outer_form],(1,2),c,directions)
    limit=np.linalg.norm(crest[:,1:]-c,axis=1)
    raw_limit=np.linalg.norm(src_lip[:,1:]-c,axis=1)
    # Sample the actual dish between its break line and open throat.
    scans=np.linspace(.10,.96,24)
    ray=c+(directions[:,None,:]*scans[None,:,None])
    depths=(fair_x(grid,ray.reshape(-1,2))-survey.values(ray.reshape(-1,2))).reshape(len(outer),-1)
    for j in range(len(outer)):
        allowed=(scans*direction_length[j]>raw_limit[j])&(depths[j]>.095)
        if allowed.any():
            measurement=scans[allowed][-1]*direction_length[j]
            limit[j]=.78*limit[j]+.22*np.clip(measurement,limit[j]-.22,limit[j]+.22)
    limit=np.minimum(direction_length-.105,np.maximum(limit,raw_limit+.095))
    unit_yz=directions/direction_length[:,None]
    crest_yz=c+unit_yz*limit[:,None]
    crest=np.c_[fair_x(grid,crest_yz),crest_yz]
    raw_lip=src_lip.copy()
    opened=[]
    geometry=[]
    for spec in V11_BUILD["openings"]:
        if not spec["name"].startswith("艏"):
            continue
        label=spec["name"]
        side=-1. if label.endswith("左舷") else 1.
        mirror=np.array([side,1.,1.])
        fmat=np.diag(mirror)@frame
        if side<0:
            fmat[:,2]*=-1.
        positive=Tube(center,frame,radii,(-.203,.010))
        ring=Tube(center*mirror,fmat,radii,positive.span)
        ring.install(edit,"757D80",label+"源喉口整圈环")
        a=np.linalg.solve(frame[[1,2]][:,[0,2]],unit_yz.T).T
        # Chord lengths on both rings must stay inside the stock wall.
        angle=np.unwrap(np.arctan2(a[:,1]/radii[1],a[:,0]/radii[0]))
        eq=np.arange(len(angle))*np.sign(angle[-1]-angle[0])*2.*np.pi/len(angle)
        eq+=float(np.mean(angle-eq))
        angle=.30*angle+.70*eq
        a=np.c_[np.cos(angle),np.sin(angle)]
        # Keep the external rim in the source plane. The first ring is flat
        # on the shell, then cut the original depth around the open throat.
        seat=positive.points(a,JOINT,-.052)
        well_depth=fair_x(grid,seat[:,1:])-seat[:,0]
        bands=[outer,crest]
        for t in (.28,.59,.85):
            yz=(1.-t)*crest_yz+t*seat[:,1:]
            flat=fair_x(grid,yz)
            observed=flat-survey.values(yz)
            modeled=well_depth*t**1.06
            use=np.isfinite(observed)&(np.linalg.norm(yz-c,axis=1)>raw_limit+.035)
            observed=np.where(use,np.clip(observed,modeled-.085,modeled+.24),modeled)
            adjustment=observed-modeled
            adjustment=(.50*adjustment+.19*(np.roll(adjustment,1)+np.roll(adjustment,-1))
                        +.06*(np.roll(adjustment,2)+np.roll(adjustment,-2)))
            depth=modeled+.60*adjustment
            bands.append(np.c_[flat-np.maximum(np.minimum(.012,modeled-.05),depth),yz])
        bands.append(seat)
        ids=[]
        for k,(lo,hi) in enumerate(zip(bands,bands[1:])):
            # Use one hull color where the source is carved. Shading and
            # the fitted exit ring give the lip and recess their definition.
            ids.extend(transition(edit,lo*mirror,hi*mirror,lambda q:plate_inward(q,side,.099),
                                  SHELL,label+"原型锚窝分层雕板",armor=20 if k else 0))
        old_roles=roles(edit,lambda g,r:r==label+"锚窝底座至导管")
        edit.remove(old_roles+[spec["exterior"]],"源喉口复位及内管顺接")
        near=positive.points(a,JOINT,positive.span[0]+.030)*mirror
        core_id=spec["barrel"]
        core=edit.parts[core_id]
        core_rot=ng.rotation(core.find("rotation"))
        core_center=rvec(core,"position")
        core_scale=rvec(core,"scale")
        axis=core_rot[:,1]
        cut=.89
        p=core_center+axis*cut
        core_radius=core_scale[0]*.5
        upper=Tube(core_center,core_rot,np.full(2,core_radius),(cut-.052,core_scale[1]*.5))
        upper.install(edit,"455059",label+"上段原位整件管")
        edit.remove([core_id],"源喉口与原甲板通道顺接")
        old_axis=-ring.frame[:,1]
        radial=near-near.mean(0)
        cross=np.cross(old_axis,axis)
        alignment=old_axis@axis
        rotated=radial+np.cross(cross,radial)+np.cross(cross,np.cross(cross,radial))/(1.+alignment)
        param=even_directions(rotated,np.zeros(3),core_rot,np.full(2,core_radius))
        rotated=param@core_rot[:,[0,2]].T
        far=p+rotated*JOINT*core_radius
        outer_near=near+radial*.17
        outer_far=p+rotated*1.21*core_radius
        first_liner=edit.next_id
        connector(edit,near,far,outer_near,outer_far,label+"源喉口到底管内衬")
        for i in range(first_liner,edit.next_id):
            edit.new[i][2].find("color").set("hex","3A434B")
        item=copy.deepcopy(spec)
        item["exterior"]=ring.instance
        item["axis"][0]=ring.center.tolist()
        deck=np.asarray(item["axis"][1])
        pos=rvec(edit.parts[item["deck_end"]],"position")
        deck_n=ng.rotation(edit.parts[item["deck_end"]].find("rotation"))[:,1]
        upper_joint=np.asarray(item["joints"][3][1]).mean(0)
        outside=ring.center+ring.frame[:,1]*.59
        lower_in=ring.center+ring.frame[:,1]*(ring.span[0]+.030)
        item["clear_path"]=[q.tolist() for q in (outside,lower_in,p,upper_joint,deck,pos+.18*deck_n)]
        item["barrel"]=upper.instance
        item["joints"][0]=[ring.instance,near.tolist()]
        item["joints"][1]=[upper.instance,far.tolist()]
        item["joints"][3][0]=upper.instance
        item["joints"][-2]=[ring.instance,(seat*mirror).tolist()]
        item["mouth"]=(positive.points(a,.9,positive.span[1])*mirror).tolist()
        opened.append(item)
        geometry.append(dict(name=label, ring=ring.instance, plate_ids=ids, raw= (raw*mirror).tolist(),
                             source_center_m=(center*mirror).tolist(), normal=ring.frame[:,1].tolist(), span_m=(2.*radii).tolist(),
                             measured_depth_m=(fair_x(grid,seat[:,1:])-seat[:,0]).tolist(),
                             bands=[(band*mirror).tolist() for band in bands]))
    edit.plan["pockets"]=geometry
    return opened

