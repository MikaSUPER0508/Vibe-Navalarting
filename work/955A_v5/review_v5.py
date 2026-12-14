from collections import Counter, defaultdict
from itertools import product
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from build_v5 import HERE, Source, digest, world
from check_v2 import F, check_hexes, unity_vertices, volume
from core import mesh, section
from geometry import part_mesh, read
from preview import obj_geometry, view
from review_v4 import curvature
from show_v2 import combine, crop

V4=HERE.parent/'955A_v4'
STOCK=HERE.parent/'955A_v2'/'stock.npz'


def read_geometry(save,curve):
    parts,groups=read(save)
    stock=np.load(STOCK)
    free=np.load(curve)
    geom={}
    v=world(parts[int(free['iid'])],free['v'])
    f=free['f']
    for group,ids in groups.items():
        chunks=[]
        for i in ids:
            p=parts[i]
            if i==int(free['iid']):
                pts,fs,n=v,f,free['n'].mean(1)
            else:
                pts,fs,n=part_mesh(p,stock)
            tint=list(bytes.fromhex(p.find('color').get('hex')[:6]))
            chunks.append((pts[fs],np.broadcast_to(tint,(len(fs),3)),n))
        geom[group]=tuple(np.concatenate(x) for x in zip(*chunks))
    return parts,groups,geom,v,f


def checks():
    b=json.loads((HERE/'Build.json').read_text('utf-8'))
    save=HERE/'955A_V5.na'
    assert digest(save)==b['candidate_sha256']
    assert digest(Path(b['reference']))==b['reference_sha256']
    assert digest(HERE/'SailMesh.npz')==b['sail_mesh_sha256']
    parts,groups,geom,v,f=read_geometry(save,HERE/'SailMesh.npz')
    baseline=Path(b['baseline'])
    assert digest(baseline)==b['baseline_sha256']
    original,_=read(baseline)
    _,_,old_geom,_,_=read_geometry(Path(b.get('baseline_grouped',baseline)),
                                   Path(b.get('baseline_curve',V4/'SailMesh.npz')))
    kept=set(original)-set(b['removed_ids'])
    assert all(ET.tostring(original[i])==ET.tostring(parts[i]) for i in kept)
    assert len(parts)==len(ET.parse(save).findall('./ship/part'))<=2800
    assert sorted(sum(groups.values(),[]))==sorted(parts)
    assert {p.get('id') for p in parts.values()}=={'0','701','717','1148','1669'}
    assert groups['Sail']==[i for i,p in parts.items() if p.get('id')=='1669']
    paint=sum((groups[g] for g in ('Draft marks','Deck cover outlines','Bow cover outlines',
                                    'White waterline','Walkway diagonals','Walkway borders')),[])
    assert all(parts[i].get('ignorePhysics')=='true' for i in paint)
    assert len(b['deck_outlines'])==16 and len([n for n in b['bow_outlines'] if
                                               n.startswith('Tube_')])==6
    vertices={i:unity_vertices(p) for i,p in parts.items() if p.get('id')=='701'}
    vv=np.asarray(list(vertices.values()))
    forward=vv[:,:4,2].mean(1)-vv[:,4:,2].mean(1)
    face=vv[:,F[:2]]
    normals=np.cross(face[:,:,1]-face[:,:,0],face[:,:,2]-face[:,:,0])[:,:,2]
    jac=check_hexes(vv)
    problems=[(int(i),float(j)) for i,j in zip(vertices,jac) if j<=0]
    assert (forward>0).all() and (normals>0).all() and not problems, problems
    assert all(volume(row,F)>1e-10 for row in vv)
    planned=np.load(HERE/'Planned701.npz')
    target=dict(zip(planned['ids'],planned['vertices']))
    clusters=defaultdict(list)
    for i,actual in vertices.items():
        expected=target[i] if i in target else mesh(original[i])[0]
        assert np.linalg.norm(expected-actual,axis=1).max()<.001
        for point,vert in zip(expected,actual):
            clusters[tuple(point.round(6))].append(vert)
    shared=[np.asarray(c) for c in clusters.values() if len(c)>1]
    delta=max(np.linalg.norm(c[:,None]-c[None,:],axis=2).max() for c in shared)
    assert delta<=.001
    conf=curvature(v,f,geom,old_geom,Path(b['reference']))
    conf['previous'],conf['current']=conf.pop('v3'),conf.pop('v4')
    source=Source(Path(b['reference'])).components('Sail_Submerged')[0]
    heights=np.arange(8.28,10.76,.045)
    vals=[]
    for sample in (source,old_geom['Sail'][0],geom['Sail'][0]):
        rows=np.array([section(sample,1,y,[2,0])[...,0].max() for y in heights])
        vals.append(rows)
    def front_metrics(x):
        return {'p95_ref_deviation_m':float(np.percentile(abs(x-vals[0]),95)),
                'max_step_in_slope':float(abs(np.diff(x,2)/(heights[1]-heights[0])).max())}
    assert front_metrics(vals[2])['max_step_in_slope']<front_metrics(vals[1])['max_step_in_slope']
    report={'candidate_sha256':digest(save),'baseline_sha256':b['baseline_sha256'],
            'reference_sha256':b['reference_sha256'],'parts':len(parts),
            'retained_parts':len(kept),'types':dict(Counter(p.get('id') for p in parts.values())),
            'checked_701':len(vertices),'shared_701_max_mm':float(delta*1000),
            'verified_nonphysical_details':len(paint),'sail':conf,
            'nose_slope':{'v4':front_metrics(vals[1]),'v5':front_metrics(vals[2])},
            'game_runtime_test':False}
    (HERE/'Verification.json').write_text(json.dumps(report,indent=2),'utf-8')
    print(json.dumps(report,indent=2))


def render():
    b=json.loads((HERE/'Build.json').read_text('utf-8'))
    source=obj_geometry(Path(b['reference']))
    old=combine(read_geometry(Path(b.get('baseline_grouped',b['baseline'])),
                              Path(b.get('baseline_curve',V4/'SailMesh.npz')))[2])
    current=combine(read_geometry(HERE/'955A_V5.na',HERE/'SailMesh.npz')[2])
    views=[
        ('FORWARD SAIL ROOT',(1,.65,.86),([-2.1,7.95,43.5],[2.1,10.0,46.15])),
        ('FORWARD SAIL PROFILE',(1,.22,.18),([-2,7.7,41.7],[2,11.85,46.45])),
        ('DECK COVER OUTLINES',(0,1,0),([-5.3,7.05,-.4],[5.3,8.40,15.6])),
        ('BOW AND MARKING CROSSINGS',(0,.52,.92),([-4.35,1.3,79.9],[4.35,5.95,84.9])),
        ('WALKWAY AND WATERLINE',(1,.55,.05),([5.72,2.87,-3],[6.83,4.95,9])),
    ]
    width,height=720,280
    sheet=Image.new('RGB',(3*width,54+len(views)*(height+27)),(19,32,43))
    draw=ImageDraw.Draw(sheet)
    large=ImageFont.truetype('arial.ttf',25)
    small=ImageFont.truetype('arial.ttf',18)
    for j,label in enumerate(('SUBMERGED OBJ','NAVALART V4','NAVALART V5')):
        draw.text((j*width+18,13),label,font=large,fill='white')
    for row,(label,cam,(lo,hi)) in enumerate(views):
        top=54+row*(height+27)
        frame=np.array(list(product(*zip(lo,hi))))
        for col,model in enumerate((source,old,current)):
            draw.text((col*width+18,top),label,font=small,fill='white')
            data=crop(model,np.array(lo)-[3,4,12],np.array(hi)+[3,4,12])
            sheet.paste(view(data,cam,(width,height),frame),(col*width,top+23))
    sheet.save(HERE/'955A_V5_Details.png')


if __name__=='__main__':
    (render if '--render' in sys.argv else checks)()
