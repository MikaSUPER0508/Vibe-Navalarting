from survey_v36 import np, unit
from build_v35 import DECK, compass
from scipy.interpolate import PchipInterpolator


UP=np.array([0.,1.,0.])
DARK='4B5557'
CHAIN='3A4244'


def local_height(b,x,z):
    y=float(b.deck.y(x,z))
    assert np.isfinite(y),(x,z)
    return y


def aligned_floor(b,x,z):
    slope=(local_height(b,x,z+.10)-local_height(b,x,z-.10))/.20
    axial=unit(np.array([0.,slope,1.]))
    width=np.array([1.,0.,0.])
    return np.column_stack((width,np.cross(axial,width),axial))


def capstans(b):
    records=[]
    for i,base,source in ((2551,2550,12),(2553,2552,13),(2555,2554,14)):
        c,s=b.dimensions(7,source)
        x,z=c[[0,2]]
        top=b.mesh[base][:,:,1].max()
        s[1]=max(.68,s[1]-.066)
        c[1]=top+s[1]*.5-.015
        b.refit(i,c,s,aligned_floor(b,x,z),'Replace marked horizontal winch with a matching stock round capstan',DARK,key=1260)
        records.append(dict(id=i,base=base,source=source,deck_center_y=local_height(b,x,z),base_top=float(top)))
    return records


def guide(b,i,source,tangent):
    c,s=b.dimensions(7,source)
    f=compass(tangent)
    snew=np.array([min(s[0]*.91,.60),min(s[1]*.67,.40),s[2]*.91])
    c[1]=local_height(b,c[0],c[2])+snew[1]*.5-.020
    b.refit(i,c,snew,f,'Align the original route with a low stock anchor-chain lead',DARK,key=1340)
    return c


def route_nodes(b,anchors,count,elevated=True):
    coords=np.array(anchors,float)
    xs=PchipInterpolator(coords[:,0],coords[:,1]);bread=np.linspace(coords[0,0],coords[-1,0],220)
    arc=np.r_[0,np.cumsum(np.hypot(np.diff(bread),np.diff(xs(bread))))]
    zs=np.interp(np.linspace(0,arc[-1],count+1),arc,bread)
    result=[]
    heights=[]
    for z in zs:
        x=float(xs(z)); y=local_height(b,x,z)
        rise=.108 + (.15*np.exp(-((z-zs[0])/.99)**2) if elevated else .03)
        result.append([x,y+rise,z]);heights.append(rise)
    return np.asarray(result),heights


def link(b,a,c,existing=None,source=None):
    forward=unit(c-a);right=unit(np.cross(UP,forward));up=np.cross(forward,right)
    frame=np.column_stack((right,up,forward))
    scale=[.222,.195,np.linalg.norm(c-a)+.085]
    center=(a+c)*.5
    if existing is None:
        i=b.fit(228,'Anchor capstan lead chain link',center,scale,frame,color=CHAIN,group=DECK,source=source)
    else:
        i=existing
        b.refit(i,center,scale,frame,'Follow OBJ anchor chain centerline and saved deck slope',CHAIN)
    return i


def anchor(b):
    cap=capstans(b)
    lead_left=guide(b,2561,412,[-.27,0,1])
    lead_right=guide(b,2560,411,[-.036,0,1])
    lines=[
        (68,range(2562,2571),[(87.46,-.99),(89.378,-1.004),(91.569,-1.5035),(94.146,-2.0918),(lead_left[2]+.12,lead_left[0])]),
        (70,range(2571,2584),[(87.44,.89),(88.01,.61),(91.655,.323),(94.528,.234),(97.888,.158),(lead_right[2]-.055,lead_right[0])]),
    ]
    for src,part_ids,anchors in lines:
        rows,rise=route_nodes(b,anchors,len(part_ids))
        for i,a,c in zip(part_ids,rows,rows[1:]):
            link(b,a,c,existing=i)
        b.details['chains'].append(dict(ids=list(part_ids),object=7,source=src,nodes=rows.tolist(),rise=rise))
    # The opaque OBJ also shows short off-axis leads beside each round capstan.
    for src,guide_id,start in [(68,2558,[-1.562,86.93]),(70,2559,[1.562,87.01])]:
        center=b.mesh[guide_id].reshape(-1,3).mean(0)
        x0,z0=start
        direction=unit(np.array([center[0]-x0,0.,center[2]-z0]))
        nodes=np.linspace([x0,z0],[(center-.10*direction)[0],(center-.10*direction)[2]],3)
        world=np.array([[x,local_height(b,x,z)+y,z] for (x,z),y in zip(nodes,[.21,.14,.16])])
        k=[link(b,a,c,source=[7,src,'short off-axis lead']) for a,c in zip(world,world[1:])]
        b.details['chains'].append(dict(ids=k,object=7,source=src,nodes=world.tolist(),rise=[.21,.14,.16]))
    b.evidence['yellow_anchors']=dict(capstans=cap,guide_ids=[2560,2561],source_components=[12,13,14,68,70,411,412])
