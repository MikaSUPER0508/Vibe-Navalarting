from copy import deepcopy
import itertools
import json
from pathlib import Path

import numpy as np

from build_v5 import *
from verify_v5 import map_parts, scene

TRIAL=OUT/'Los_Angeles_I_V5_Dive_Trial.na'
PROPULSION_REFERENCE=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Los_Angeles_I_V2.na'
SPEC=json.loads((D/'modules.json').read_text())


def position(part):
    return np.array([float(part.find('position').get(k)) for k in 'xyz'])


def add_module(ship,pid,ident,xyz,rotation,scale,color,armor):
    p=ET.Element('part',id=str(pid),instanceId=str(ident))
    for tag,xyz in [('position',xyz),('rotation',rotation),('scale',scale)]:
        ET.SubElement(p,tag,**{k:format(v,'.9g') for k,v in zip('xyz',xyz)})
    ET.SubElement(p,'color',hex=color)
    ET.SubElement(p,'armor',value=str(armor))
    ship.insert(list(ship).index(ship.find('partGroups')),p)
    return p


def scale_volume(part):
    a=SPEC[part.get('id')]['fields']['PartAttribute']
    return float(a['volume'])*abs(np.prod([float(part.find('scale').get(k)) for k in 'xyz']))


def density(part):
    a=SPEC[part.get('id')]['fields']['PartAttribute']
    if a['cl']==4:
        return a['density']
    return np.clip(float(part.find('armor').get('value'))*.008,.1,100)


def curve(pos,volume,depth):
    indices=np.argsort(pos[:,1],kind='stable')
    grouped=[]
    for i in indices:
        y=pos[i,1]
        if grouped and abs(y-grouped[-1][0])<.001:
            grouped[-1][1]+=volume[i]
        else:
            grouped.append([y,volume[i]])
    heights,vol=np.array(grouped).T
    return np.interp(depth,heights,np.cumsum(vol))


def measure_hiding(hull,p):
    prefab=SPEC[p.get('id')]['bounds']
    # Horizontal 90-degree tank and unrotated fin/engines are all simple
    # axis-aligned bounds after installation; measure the outer renderer box.
    low=np.asarray(prefab['lo']);high=np.asarray(prefab['hi']);o=position(p)
    scale=np.array([float(p.find('scale').get(k)) for k in 'xyz'])
    rotation=V4.mesh.__globals__['rotation'](p.find('rotation'))
    corners=(np.array(list(itertools.product(*zip(low,high))))*scale)@rotation.T+o
    xs=[]
    for x,y,z in corners:
        cross=section(hull,2,float(z),(0,1))
        t=crossing(cross,1,float(y))
        if not len(t):return -10.
        xs.append(min(float(max(t)-x),float(x-min(t))))
    return min(xs)


def fit():
    original=ET.parse(MODEL)
    s=original.find('ship')
    keep=map_parts(s)
    identifiers=list(keep)
    hset={i for name in HULL for i in as_ids(groups(s)[name])}
    hmask=np.isin(identifiers,list(hset))
    all_701=np.array([decode(p) for p in keep.values()]); centers=np.array([position(p) for p in keep.values()])
    boxes=np.maximum(.01,np.prod(np.ptp(all_701,axis=1),axis=1))
    start=max(keep)+1
    hull=scene(keep,[i for i in identifiers if i in hset]); modules=[]
    cb0=np.average(centers,axis=0,weights=boxes)
    reference=ET.parse(PROPULSION_REFERENCE).find('ship')
    from_v2={n:[p for p in reference.findall('part') if p.get('id')==str(n)] for n in (45,49,115)}
    assert [len(x) for x in from_v2.values()]==[2,2,2]
    items=[(101,[0,-1.10,cb0[2]-13.5],[0,90,0],[.7,.7,.7],'6F7275',10),
           (101,[0,-1.10,cb0[2]+13.5],[0,90,0],[.7,.7,.7],'6F7275',10),
           *[(106,[x,-1.72,24.0],[0,0,0 if x>0 else 180],[.20,.20,.20],'2A2B28',50) for x in (2.65,-2.65)]]
    # Transfer only the necessary propulsion types already present in the
    # player's V2. A single propeller replaces the overlapping V2 pair.
    for p in from_v2[45]:
        xyz=position(p);xyz[1]=-1.0
        items.append((45,xyz,[0,180,0],[.2,.2,.2],'2A2B28',50))
    p=from_v2[49][0]
    items.append((49,position(p),[0,0,0],[1,1,1],p.find('color').get('hex'),50))
    rr=from_v2[115][0];rpos=position(rr);rpos[1]=-.70
    items.append((115,rpos,[0,0,0],[.10,.10,.10],'2A2B28',50))
    for ident,item in enumerate(items,start=start):
        modules.append(add_module(s,item[0],ident,*item[1:]))
    module_vol=np.array([scale_volume(p) for p in modules]);module_pos=np.array([position(p) for p in modules]);module_mass=module_vol*np.array([density(p) for p in modules])
    pos=np.vstack((centers,module_pos)); vol=np.r_[boxes,module_vol]
    cb=np.average(pos,axis=0,weights=vol)
    for p,z in zip(modules[:2],cb[2]+np.array([-13.5,13.5])):
        p.find('position').set('z',format(z,'.9g'))
    module_pos=np.array([position(p) for p in modules]);pos=np.vstack((centers,module_pos))
    cb=np.average(pos,axis=0,weights=vol)
    # Iterate the equal-volume pair to the final volume-weighted force center.
    zshift=np.average(np.vstack([centers,module_pos[2:]]),axis=0,weights=np.r_[boxes,module_vol[2:]])
    for p,z in zip(modules[:2],zshift[2]+np.array([-13.5,13.5])):
        p.find('position').set('z',format(z,'.9g'))
    module_pos=np.array([position(p) for p in modules]);pos=np.vstack((centers,module_pos))
    cb=np.average(pos,axis=0,weights=vol)
    hidden={p.get('instanceId'):measure_hiding(hull,p) for p in modules if p.get('id')!='49'}
    assert min(hidden.values())>.08,hidden
    weights=np.array([max(.1,int(p.find('armor').get('value'))*.008) for p in keep.values()])*boxes
    non=weights[~hmask]
    design_mass=curve(pos,vol,0.)
    b=centers[hmask]; bv=boxes[hmask]
    # Fit mass and longitudinal moment at the V5 construction waterline.
    # Keep the vertical center slightly below the buoyancy center for stability.
    dead=module_mass.sum()+non.sum()
    moment=non@centers[~hmask]+module_mass@module_pos
    target=np.array([design_mass-dead,design_mass*(cb[1]-.70)-moment[1],design_mass*cb[2]-moment[2]])
    coef=np.c_[np.ones(len(b)),b[:,1]-cb[1],(b[:,2]-cb[2])/50]
    A=(np.vstack((np.ones(len(b)),b[:,1],b[:,2]))*bv)@coef
    desired=(coef@np.linalg.solve(A,target))/.008
    armor=np.clip(np.rint(desired),13,140).astype(int)
    assert not ((desired<13)|(desired>140)).any(),(desired.min(),desired.max())
    for i,a in zip(np.asarray(identifiers)[hmask],armor):
        keep[i].find('armor').set('value',str(a))
    weights[hmask]=armor*.008*bv
    mass=np.r_[weights,module_mass]; center=np.average(pos,axis=0,weights=mass)
    measured=float(mass.sum())
    lo,hi=-.2,.2
    for _ in range(30):
        y=(lo+hi)/2
        if curve(pos,vol,y)<measured:lo=y
        else:hi=y
    at_surface=(lo+hi)/2
    force_z=np.mean(module_pos[:2,2]);B=float(vol.sum());reserve=B-measured
    assert abs(force_z-cb[2])<=.001 and abs(center[2]-cb[2])<.025 and center[1]<cb[1]-.55
    assert abs(at_surface)<.03 and reserve>0 and np.all(module_pos[2:4,1]<at_surface-1)
    controls=[]
    for speed in (0,2,3,4):
        F=2*3.924*4*speed**2*10
        residual=.01*reserve*9.81
        controls.append(dict(speed_m_s=speed,full_deflection_pair_force=F,residual_at_99_percent=residual,
                             net_vertical_at_99_percent_down=residual-F,net_vertical_at_99_percent_up=residual+F))
    pg=s.find('partGroups')
    mid=[p.get('instanceId') for p in modules]
    ET.SubElement(pg,'group',name='Dive trial machinery',hotkey='9',primary=mid[0],ids=','.join(mid))
    s.set('description','Los Angeles I V5 | Functional dive trial with stock 101 and 106 modules')
    ET.indent(original.getroot(),space='  ');original.write(TRIAL,encoding='utf-8',xml_declaration=True)
    reloaded=map_parts(ET.parse(TRIAL).find('ship'))
    for i,p in keep.items():
        assert np.array_equal(decode(p),decode(reloaded[i]))
    assert len(reloaded)==len(keep)+len(modules)
    for p in modules:
        assert ET.tostring(reloaded[int(p.get('instanceId'))]).strip()==ET.tostring(p).strip()
    report=dict(save_sha256=digest(TRIAL),bow_save_sha256=digest(MODEL),propulsion_reference_sha256=digest(PROPULSION_REFERENCE),
                package_modules=[dict(id=p.get('id'),instance=p.get('instanceId'),position=position(p).tolist(),
                                      clearance_to_hull_in_stowed_state_m=hidden.get(p.get('instanceId'))) for p in modules],
                approximate_game_volume=B,approximate_game_mass=measured,positive_reserve=reserve,ballast_force_center_z_m=force_z,
                approximate_CG_m=center.tolist(),approximate_CoB_m=cb.tolist(),approximate_empty_waterline_y_m=at_surface,
                structural_armor_mm=[int(armor.min()),int(armor.max())],ballast_time_s=25,simulated_static_force_table=controls,
                method='Installed game BoxCollider and legacy volume coefficients, serialized stock prefab field values, ordinary-part cumulative height curve. No hydrodynamic integration or game runtime test.',
                game_runtime_test=False)
    (OUT/'Los_Angeles_I_V5_Dive_Trial_Checks.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':fit()
