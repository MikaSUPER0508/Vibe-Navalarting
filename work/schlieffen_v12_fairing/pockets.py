import copy
import numpy as np

from apertures import BOW_RECESS, projected_rim, transition
from edit import REFLECT, SHELL, unit, ng
from hawse import WELL
from inspect_inputs import HAWSE, cut, crossings, source
from loft import perimeter, plate_inward
from session import V10_BUILD, V11_BUILD

PAINT="687176"
ROUNDING=.44


def envelope(outer, points):
    lo,hi=outer.min(0),outer.max(0)
    a=outer[abs(outer[:,2]-lo[2])<.00001]
    b=outer[abs(outer[:,2]-hi[2])<.00001]
    m=outer[abs(outer[:,1]-lo[1])<.00001]
    n=outer[abs(outer[:,1]-hi[1])<.00001]
    a,b=a[np.argsort(a[:,1])],b[np.argsort(b[:,1])]
    m,n=m[np.argsort(m[:,2])],n[np.argsort(n[:,2])]
    y,z=points.T
    t=(z-lo[2])/(hi[2]-lo[2])
    u=(y-lo[1])/(hi[1]-lo[1])
    x=(1.-t)*np.interp(y,a[:,1],a[:,0])+t*np.interp(y,b[:,1],b[:,0])
    x+=(1.-u)*(np.interp(z,m[:,2],m[:,0])-(1.-t)*m[0,0]-t*m[-1,0])
    x+=u*(np.interp(z,n[:,2],n[:,0])-(1.-t)*n[0,0]-t*n[-1,0])
    return x


def reference_x(hull, yz):
    hits=[]
    for y,z in yz:
        v=crossings(cut(hull,1,float(y)),2,[float(z)],0)[0]
        side=v[v>0.]
        hits.append(side.max() if len(side) else np.nan)
    return np.asarray(hits)


def fit_break(hull, outer, rays, center):
    """Locate the concavity from the local OBJ, in the same projected bow plane."""
    result=[]
    ref=[]
    # The contour shifts into the skin where the original mesh first drops
    # below the fair side surface. Use its outermost connected band of hits.
    for a,d in zip(outer,rays):
        ray=center+np.linspace(.26,.96,43)[:,None]*d
        x=reference_x(hull,ray)
        depth=envelope(outer,ray)-x
        ok=np.flatnonzero((depth>.085)&np.isfinite(depth))
        if len(ok):
            k=ok[-1]
            q=ray[min(k+2,len(ray)-1)]
        else:
            q=center+.67*d
        result.append(q);ref.append(float(np.nanmax(depth)) if np.isfinite(depth).any() else 0.)
    return np.asarray(result),ref


def rebuild_pockets(edit):
    rows=np.asarray(V10_BUILD["end_profiles"]["艏"]["guide_rings"])
    frame=perimeter(rows[21:27,5:9].copy())
    assert len(frame)==16
    surface=source()["bow_1_0.0"]
    qa=[]
    for spec in V11_BUILD["openings"]:
        if not spec["name"].startswith("艏"):
            continue
        label=spec["name"]
        side=-1. if label.endswith("左舷") else 1.
        mirror=np.array([side,1.,1.])
        mouth=int(spec["exterior"])
        seat=np.asarray(spec["joints"][-2][1],float)
        behind=np.asarray(spec["joints"][0][1],float)
        core=np.asarray(spec["joints"][1][1],float)
        positive=seat*mirror
        center=np.mean(positive[:,1:],axis=0)
        coarse=frame[:,1:]-center
        model,depths=fit_break(surface,frame,coarse,center)
        # Fit a tilted rounded opening to the measured source outline. Use
        # the scans for the dish slope and depth with a continuous slot edge.
        origin=BOW_RECESS.mean(0)
        _,_,basis=np.linalg.svd(BOW_RECESS-origin)
        ax=(BOW_RECESS-origin)@basis.T
        radius=np.ptp(ax,axis=0)*.51
        center_fit=origin+(.5*(ax.max(0)+ax.min(0)))@basis
        t=np.linspace(0.,2.*np.pi,80,endpoint=False)
        half=(np.c_[np.cos(t),np.sin(t)]*radius)@basis
        ext=abs(half).max(0)
        gap=np.minimum(center_fit-frame[:,1:].min(0),frame[:,1:].max(0)-center_fit)-.12
        ellipse=center_fit+half*min(1.,float(min(gap/ext)))
        rim=projected_rim(np.c_[np.zeros(len(ellipse)),ellipse],(1,2),center,coarse)
        original=projected_rim(np.c_[np.zeros(len(BOW_RECESS)),BOW_RECESS],(1,2),center,coarse)
        surveyed=.5*(original[:,1:]+model)
        yz=(1.-ROUNDING)*surveyed+ROUNDING*rim[:,1:]
        if not np.all((yz>=frame[:,1:].min(0))&(yz<=frame[:,1:].max(0))):
            raise ValueError(("source aperture outside skin frame",label))
        floors=yz*.52+positive[:,1:]*.48
        ref=reference_x(surface,floors)
        expected=envelope(frame,floors)
        observed=np.where(np.isfinite(ref),np.clip(expected-ref,.16,.74),.43)
        blended=np.clip(.44*observed+.22*(np.roll(observed,1)+np.roll(observed,-1))
                        +.06*(np.roll(observed,2)+np.roll(observed,-2)),.19,.60)
        base=np.clip(np.where(np.isfinite(ref),np.clip(expected-ref,.14,.81),.45)*.88,.17,.71)
        deep=base*(1.-ROUNDING)+blended*ROUNDING
        new_limit=envelope(frame,positive[:,1:])
        old_depth=new_limit-positive[:,0]
        shift=float(np.clip(.53-np.median(old_depth),.16,.36))
        offset=np.array([-side*shift,0.,0.])
        sleeve=copy.deepcopy(edit.parts[mouth])
        pp=sleeve.find("position")
        pp.set("x",ng.fmt(float(pp.get("x"))+offset[0],7))
        edit.modified[mouth]=sleeve
        seat=seat+offset
        for i,(g,role) in V11_BUILD["new"].items():
            if role!=label+"锚窝底座至导管":
                continue
            i=int(i)
            v=edit.meshes[i][0].copy()
            a=np.linalg.norm(v[:,None,:]-behind[None,:,:],axis=2).min(1)
            b=np.linalg.norm(v[:,None,:]-core[None,:,:],axis=2).min(1)
            nearest=a<b
            assert nearest.sum()==4
            v[nearest]+=offset
            edit.change(i,v)
        old_skin={int(i) for i,(g,role) in V10_BUILD["new"].items()
                  if role.startswith(label+"锚穴")}
        old_skin|={int(i) for i,(g,role) in V11_BUILD["new"].items()
                   if role==label+"整圈承托槽底"}
        assert old_skin<=set(edit.parts)
        edit.remove(old_skin,"按源深度重塑侧舷锚窝")
        crest=np.c_[envelope(frame,yz),yz]*mirror
        floor=np.c_[expected-deep,floors]*mirror
        # Preserve every original skin boundary. New bevels and floor share
        # the same points, with no triangle infill at the pocket edge.
        back=lambda q:plate_inward(q,side,.107)
        transition(edit,frame*mirror,crest,back,SHELL,label+"锚穴同面外缘",armor=0)
        transition(edit,crest,floor,back,PAINT,label+"源形深锚窝侧壁",armor=20)
        transition(edit,floor,seat,back,WELL,label+"锚窝承托底板",armor=20)
        rec=copy.deepcopy(spec)
        rec["joints"][0][1]=(behind+offset).tolist()
        rec["joints"][-2][1]=seat.tolist()
        rec["mouth"]=(np.asarray(rec["mouth"])+offset).tolist()
        rec["axis"][0]=(np.asarray(rec["axis"][0])+offset).tolist()
        qa.append({"name":label,"actual_source_depths_m":depths,"inner_fit_m":deep.tolist(),
                   "entrance_recess_extra_m":shift,"rim":crest.tolist(),"floor":floor.tolist(),
                   "calculated_from":rec})
    edit.plan["pockets"]=qa