import numpy as np

from session import MARKS, V10_BUILD
from edit import BELOW, REFLECT, SHELL, STEEL
from inspect_inputs import FLOOR, HULL, RIM, WATER
from fair_curves import pchip, rounded_rows

BOW=V10_BUILD["end_profiles"]["艏"]
Z_BOWL_LIMIT=136.18
FIRST=8


def solid_nose(edit):
    old=np.asarray(BOW["guide_rings"],float)
    levels=np.asarray(BOW["course_y_m"],float)
    low=int(np.searchsorted(levels,1.04))
    wanted=[]
    for i in edit.groups[HULL]:
        v=edit.meshes[i][0]
        if v[:,1].min()<1.0398 or v[:,2].mean()<135.50:
            continue
        threshold=np.interp(v[:,1],old[:,FIRST,1],old[:,FIRST,2])
        if (v[:,2]-threshold).min()>-.00022 and (v[:,2]-threshold).max()>.001:
            wanted.append(i)
    deck=[]
    for group in (FLOOR,RIM):
        for i in edit.groups[group]:
            v=edit.meshes[i][0]
            if v[:,2].min()>=Z_BOWL_LIMIT-.00015:
                deck.append(i)
    red={i for i,g,c,b in MARKS["red"]}
    assert red<=set(wanted)|set(deck),red-set(wanted)-set(deck)
    edit.remove(wanted+deck,"红标前方实心艏段")
    rings=old[low:,FIRST:].copy()
    # Start rounding at the shoulder. Match the incoming breadth derivative
    # and run into the stem square to the centerline like the reference decks.
    for j in range(1,len(rings)):
        base=rings[j].copy()
        tip=base[-1,2]
        xpos=max(.035,base[-1,0])
        q=rounded_rows(base[2],base[1],xpos,tip,len(base)-3,1.)
        if j==len(rings)-1:
            q[:,1]=pchip(base[:,2],base[:,1],q[:,2])
        blend=min(1., (levels[low+j]-1.04)/1.12)
        rings[j,3:]=base[3:]*(1.-blend)+q[1:]*blend
    for a,b in zip(rings,rings[1:]):
        for i in range(len(a)-1):
            c=np.array([a[i],a[i]*REFLECT,b[i]*REFLECT,b[i]])
            d=np.array([a[i+1],a[i+1]*REFLECT,b[i+1]*REFLECT,b[i+1]])
            edit.slab(HULL,c,d,SHELL,role="前艏全宽实心六面体")
    roof=rings[-1].copy()
    roof[:,1]+=.11
    old_paint=[]
    for i in deck:
        if FLOOR not in edit.owners[i]:
            continue
        v=edit.meshes[i][0]
        k=edit.tones.get(i,edit.parts[i].find("color").get("hex"))
        old_paint.append((float(v[:,2].min()),float(v[:,2].max()),k))
    breaks=[z for lo,hi,k in old_paint if k!=STEEL for z in (lo,hi)
            if roof[0,2]+.001<z<roof[-1,2]-.001 and min(abs(roof[:,2]-z))>.0005]
    z=np.unique(np.r_[roof[:,2],breaks])
    roof=np.c_[np.interp(z,roof[:,2],roof[:,0]),np.interp(z,roof[:,2],roof[:,1]),z]
    def paint(z):
        return next((k for lo,hi,k in old_paint if lo-.00005<=z<hi+.00005),STEEL)
    surface_deck(edit,roof,False,"艏",paint)
    edit.plan["bow"]={"removed_hull":len(wanted),"replacement_hull":(len(rings)-1)*(rings.shape[1]-1),
                      "roof":roof.tolist(),"complete_rings":rings.tolist(),
                      "junction_z":Z_BOWL_LIMIT,"solid_count":(len(rings)-1)*(rings.shape[1]-1)}


def surface_deck(edit, roof, wooden, label, palette=None):
    inner=roof.copy()
    inner[:,0]-=np.minimum(.4,roof[:,0]*.55)
    v=np.array([0.,-.11,0.])
    for j in range(len(roof)-1):
        p,q=inner[j:j+2]
        for side in (1.,-1.):
            r=np.array([p,q,roof[j+1],roof[j]])*[side,1.,1.]
            edit.slab(RIM,r,r+v,SHELL,role=label+"同高勾边",armor=5)
        r=np.array([p,p*REFLECT,q*REFLECT,q])
        color=palette(float((p[2]+q[2])*.5)) if palette else "AA9575" if wooden else STEEL
        edit.slab(FLOOR,r,r+v,color,role=label+"顺接甲板",armor=5,wooden=wooden)