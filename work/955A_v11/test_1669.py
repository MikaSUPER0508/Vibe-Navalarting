from collections import Counter
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import numpy as np

from measure_input import HERE,REF,V10,MANAGED,Source,Ship,digest,read,evaluate,mesh_read
from core import mesh,world,section,vector
from build import ray_distances
from physics import advanced,CATALOG
from build_v10 import add_sail_curve
from sail_curve import freeform_part
from trim import measure,totals
from check_v2 import F


ROOT=HERE.parents[1]
TARGET=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/VMF Imperator Aleksandr III.na'
OUT=ROOT/'outputs/955A_1669_Trial'
FROM,TO=-46.,45.
LABEL='1669 trial main hull'


def ring_points(tri,z,angles,*,allow_open=False):
    cut=section(tri[(tri[:,:,2].min(1)<z)&(tri[:,:,2].max(1)>=z)],2,z,[0,1])
    low,high=cut.min((0,1)),cut.max((0,1))
    mid=np.array([0,(low[1]+high[1])/2])
    rays=np.c_[np.cos(angles),np.sin(angles)]*(high-low)/2
    rays/=np.linalg.norm(rays,axis=1)[:,None]
    radius=ray_distances(cut,rays,mid)
    closed=np.isfinite(radius)
    if allow_open:
        radius[~closed]=np.nan
    else:
        assert np.all(closed),z
    return mid+rays*radius[:,None]


def evaluated(path):
    content=path.read_text('ascii').splitlines()
    offset=0
    while offset<len(content):
        _,i,nv,nf,nn=content[offset].split()
        nv,nf,nn=map(int,(nv,nf,nn))
        pos=offset+1
        v=np.array([t.split()[1:] for t in content[pos:pos+nv]],float)
        pos+=nv
        f=np.array([t.split()[1:] for t in content[pos:pos+nf]],int)
        offset=pos+nf+nn
        yield int(i),v,f


def curves_with_freeform(parts,free,bottom):
    ordinary=[]
    for i,p in parts.items():
        if i in free:
            continue
        ordinary.append((np.float32(vector(p,'position')[1]),np.float32(measure(p,{})[1])))
    keys=[]
    for height,volume in sorted(ordinary):
        if not volume:
            continue
        if keys and height-keys[-1][0]<.001:
            keys[-1][1]+=volume
        else:
            keys.append([height,volume])
    yh,d=np.array(keys).T
    yh=np.r_[bottom,yh]
    d=np.r_[0,np.cumsum(d,dtype=np.float32)]
    sample=np.unique(np.r_[yh,*[x['level'] for x in free.values()]])
    vd=np.interp(sample,yh,d)
    for shape in free.values():
        vd+=np.interp(sample,shape['level'],shape['displacement'])
    mass=sum(measure(p,free.get(i,{}))[2] for i,p in parts.items())
    volume=sum(measure(p,free.get(i,{}))[1] for i,p in parts.items())
    return float(mass),float(volume),float(np.interp(mass,vd,sample)),float(np.interp((mass+volume)/2,vd,sample))


def run():
    OUT.mkdir(exist_ok=True)
    snapshot=HERE/'Input_1669_latest.na'
    shutil.copy2(TARGET,snapshot)
    base,_=read(snapshot)
    prev,g=read(V10)
    structural=g['Main hull']+g['Round hull']
    assert all(base[i].get('id')==prev[i].get('id') for i in structural)
    nodes={i:mesh(base[i]) for i in structural}
    removed=[i for i,(v,_) in nodes.items() if v[:,2].min()>=FROM-.00011 and v[:,2].max()<=TO+.00011]
    current=np.concatenate([v[f] for v,f in nodes.values()])
    source=Source(REF).components('Hull')[0]
    layout=ET.parse(snapshot)
    root=layout.find('ship')
    pg=root.find('partGroups')
    using={k:[i for i in ids if i in base] for k,ids in g.items()}
    for group in list(pg):
        k=group.get('name')
        assert set(map(int,group.get('ids').split(',')))<=set(using[k])
        pg.remove(group)
    using['Player additions'].extend(sorted(set(base)-set(sum(using.values(),[]))))
    for k,ids in using.items():
        ET.SubElement(pg,'group',name=k,ids=','.join(map(str,ids)))
    grouped=HERE/'Grouped_1669.na'
    layout.write(grouped,encoding='utf-8',xml_declaration=True)
    ship=Ship(grouped,excluded=set(),description='955A | 1669 midbody trial / separate test save')
    ship.groups={k:[i for i in ids if i not in removed] for k,ids in ship.groups.items() if any(i not in removed for i in ids)}
    ship.groups[LABEL]=[]
    for node in ship.ship.findall('part'):
        if int(node.get('instanceId')) in removed:
            ship.ship.remove(node)
    angles=np.linspace(np.pi/2-.0003,-np.pi/2+.0003,26)
    rings=[]
    stations=np.unique(np.r_[np.arange(FROM,TO,2.5),FROM,TO,-45.7,44.7,-41,-35,-21,-13,-11.9,15.2,16.4,29.])
    for z in stations:
        at=np.clip(z,FROM+.0001,TO-.0001)
        xy=ring_points(current,at,angles)
        coords=np.c_[xy,np.full(len(xy),z)]
        mirror=coords[::-1].copy()
        mirror[:,0]*=-1
        rings.append(np.r_[coords,mirror])
    i,node=freeform_part(ship,rings,LABEL,'292D30')
    payload=node.find('advancedHullDesign/payload')
    design=json.loads(payload.text)
    design['armor']['baseMillimetres']=92.
    node.find('armor').set('value','92')
    node.find('color').set('gloss','45')
    for name,value in design['appearance'].items():
        if name.endswith('Paint'):
            value['specularLevel']=45
    payload.text=json.dumps(design,separators=(',',':'))
    path=OUT/'VMF Imperator Aleksandr III - 1669 Trial.na'
    ship.write(path,limit=3500)
    parts,groups=read(path)
    assert len(parts)==len(base)-len(removed)+1
    assert sorted(sum(groups.values(),[]))==sorted(parts)
    for j,p in parts.items():
        if j!=i:
            assert ET.tostring(p).strip()==ET.tostring(base[j]).strip(),j
        if p.get('id')=='701':
            v,_=mesh(p)
            a=v[F[:2]]
            assert v[:4,2].mean()>v[4:,2].mean() and np.all(np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0])[:,2]>0),j
    text_mesh=HERE/'Trial1669.txt'
    evaluate(path,text_mesh,MANAGED)
    evaluated_mesh={j:world(parts[j],v[f]) for j,v,f in evaluated(text_mesh)}
    tr=evaluated_mesh[i]
    conventional_id=next(j for j in evaluated_mesh if j!=i)
    other=advanced(snapshot)
    add_sail_curve(other,evaluated_mesh[conventional_id])
    test=ET.parse(path)
    other_node=next(p for p in test.findall('./ship/part') if int(p.get('instanceId'))==conventional_id)
    test.find('ship').remove(other_node)
    probe=HERE/'Trial1669_probe.na'
    test.write(probe,encoding='utf-8',xml_declaration=True)
    model=advanced(probe)
    add_sail_curve(model,tr)
    bottom=min(current[:,:,1].min(),tr[:,:,1].min())
    physics_old=curves_with_freeform(base,{conventional_id:other},bottom)
    physics_new=curves_with_freeform(parts,{conventional_id:other,i:model},bottom)
    check_z=np.linspace(FROM+.002,TO-.002,121)
    directions=np.linspace(1.55,-1.55,45)
    measured=np.stack([np.stack([ring_points(t,z,directions,allow_open=True) for z in check_z])
                        for t in (current,source,tr)])
    dif=np.linalg.norm(measured[:2]-measured[2],axis=-1)
    seams=[]
    for z in (FROM,TO):
        toward=np.sign((FROM+TO)/2-z)
        zs=z+toward*.00008
        exact=ring_points(current,z-toward*.00008,directions)
        actual=ring_points(tr,zs,directions)
        seams.append(float(np.linalg.norm(exact-actual,axis=1).max()))
    stats={
        'source_save':str(TARGET),'baseline_sha256':digest(snapshot),'obj_sha256':digest(REF),
        'candidate_sha256':digest(path),'replaced_z_m':[FROM,TO],
        'parts_before':len(base),'parts':len(parts),'removed':len(removed),
        'removed_by_type':dict(Counter(base[j].get('id') for j in removed)),
        'new_hull_instance':i,'rings':len(rings),'columns':len(rings[0]),
        'new_hull_volume_m3':model['VolumeCubicMeters'],
        'old_segment_accounted_volume_m3':sum(measure(base[j],{})[1] for j in removed),
        'error_to_original_game_p95_m':float(np.nanpercentile(dif[0],95)),
        'error_to_obj_p95_m':float(np.nanpercentile(dif[1],95)),
        'original_game_to_obj_p95_m':float(np.nanpercentile(np.linalg.norm(measured[0]-measured[1],axis=-1),95)),
        'obj_open_rays_excluded':int(np.count_nonzero(~np.isfinite(dif[1]))),
        'open_rays_original_obj_candidate':[int(np.count_nonzero(~np.isfinite(t[:,:,0]))) for t in measured],
        'seam_radial_max_m':seams,'physics_keys':['mass_t','volume_m3','static_y_m','half_ballast_y_m'],
        'before':physics_old,'after':physics_new,'in_game_test':False
    }
    (OUT/'Verification.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),'utf-8')
    np.savez_compressed(HERE/'Trial1669Preview.npz',old=current,new=tr,source=source,cuts=measured,z=check_z)
    print(json.dumps(stats,ensure_ascii=False,indent=2))


if __name__=='__main__':
    run()
