import math
import numpy as np

from session import V10_BUILD
from edit import HULL, FLOOR, RIM, WOOD
from fair_curves import pchip

STATIONS=np.array([87.06,91.66,94.73,97.8])
TRACKS=(4.28,5.39)


def fair_yellow(edit):
    a,b=STATIONS[[0,-1]]
    ids=[]
    for group in (HULL,FLOOR,WOOD,RIM):
        for i in edit.groups[group]:
            v=edit.meshes[i][0]
            if edit.parts[i].get("id")!="701" or v[:,1].min()<3.0774 or v[:,1].max()>5.5001:
                continue
            lo,hi=v[:,2].min(),v[:,2].max()
            if lo>=a-.00012 and hi<=b+.00012:
                ids.append(i)
    pts=np.concatenate([edit.meshes[i][0] for i in ids])
    widths=np.array([[np.max(abs(pts[(abs(pts[:,1]-y)<.00013)&(abs(pts[:,2]-z)<.00013),0]))
                      for y in TRACKS] for z in STATIONS])
    made=[]
    for i in ids:
        v=edit.meshes[i][0].copy()
        zlo,zhi=round(float(v[4:,2].mean()),5),round(float(v[:4,2].mean()),5)
        if np.ptp(v[:4,2])>.00015 or np.ptp(v[4:,2])>.00015:
            raise ValueError(("yellow section needs planar splice",i))
        n=math.ceil((zhi-zlo)/2.25)
        nodes=np.linspace(zlo,zhi,n+1)
        extra=pchip(STATIONS,widths,nodes)-np.array([np.interp(nodes,STATIONS,widths[:,j]) for j in range(2)]).T
        profiles=[]
        for j,(z,t) in enumerate(zip(nodes,np.linspace(0.,1.,n+1))):
            r=(1.-t)*v[4:]+t*v[:4]
            r[:,2]=z
            fade=np.clip((r[:,1]-3.0775)/(4.28-3.0775),0.,1.)
            delta=fade*np.interp(r[:,1],TRACKS,extra[j])
            r[:,0]+=np.sign(r[:,0])*delta
            profiles.append(r)
        for aft,fore in zip(profiles,profiles[1:]):
            edit.split(i,np.r_[fore,aft],"黄标共截面过渡")
            made.append(edit.next_id-1)
    edit.remove(ids,"黄标区顺接")
    edit.plan["yellow"]={"removed":len(ids),"new":made,"stations_z_m":STATIONS.tolist(),
                         "max_new_span_m":max(np.ptp(edit.intended[i],axis=0)[2] for i in made)}

def lower_yellow(edit):
    """Shorten the two long lower yellow strakes and their supporting tier."""
    zs=np.array([97.8,102.,106.])
    y_lo,y_hi=2.81,3.0775
    subjects=[809,810]
    widths=np.array([
        np.linalg.norm(edit.meshes[809][0][[5,7],:1],axis=1),
        np.linalg.norm(edit.meshes[809][0][[1,3],:1],axis=1),
        np.linalg.norm(edit.meshes[810][0][[1,3],:1],axis=1)])
    neighbors=[]
    for i in edit.groups[HULL]:
        v=edit.meshes[i][0]
        if v[:,2].min()>=zs[0]-.00012 and v[:,2].max()<=zs[-1]+.00012 and abs(v[:,1].max()-y_lo)<.00012:
            if abs(v[:4,2].mean()-zs).min()<.00012 and abs(v[4:,2].mean()-zs).min()<.00012:
                neighbors.append(i)
    assert len(neighbors)>=2
    staged=[]
    for i in subjects+neighbors:
        v=edit.meshes[i][0]
        za,zb=round(v[4:,2].mean(),5),round(v[:4,2].mean(),5)
        nodes=np.linspace(za,zb,4)
        delta=pchip(zs,widths,nodes)-np.array([np.interp(nodes,zs,widths[:,k]) for k in (0,1)]).T
        shape=[]
        for k,(z,t) in enumerate(zip(nodes,np.linspace(0.,1.,len(nodes)))):
            r=v[4:]*(1.-t)+v[:4]*t
            r[:,2]=z
            weights=(r[:,1]-y_lo)/(y_hi-y_lo)
            if i in subjects:
                # The deck-side ledge remains on its actual line at the top.
                dx=(1.-np.clip(weights,0.,1.))*delta[k,0]
            else:
                dx=np.where(abs(r[:,1]-y_lo)<.00012,delta[k,0],0.)
            r[:,0]+=np.sign(r[:,0])*dx
            shape.append(r)
        for a,b in zip(shape,shape[1:]):
            edit.split(i,np.r_[b,a],"黄标前中部薄层顺接")
            staged.append(edit.next_id-1)
    edit.remove(subjects+neighbors,"下层黄标短段光顺")
    edit.plan["yellow"]["lower_new"]=staged
    edit.plan["yellow"]["lower_span_z_m"]=zs.tolist()