from collections import Counter, defaultdict
from itertools import product
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from build_v4 import HERE, digest, world
from check_v2 import F, check_hexes, unity_vertices, volume
from core import Source, mesh, vector
from details import Surface
from geometry import geometry, read
from native_geometry import rotation
from preview import obj_geometry, view
from show_v2 import combine

sys.path.append(str(HERE.parent/'955A_v3'))
from check_v3 import visible_sail


def load():
    build=json.loads((HERE/'Build.json').read_text('utf-8'))
    p=HERE/'955A_V4.na'
    parts,groups=read(p)
    stash=ET.parse(p)
    stash.find('./ship').remove(stash.find('./ship/part[@id="1669"]'))
    stash.find('./ship/partGroups').remove(stash.find('./ship/partGroups/group[@name="Sail"]'))
    regular=HERE/'PreviewRegular.na'
    stash.write(regular,encoding='utf-8')
    g=geometry(regular)
    path=HERE/'SailMesh.npz'
    assert digest(path)==build['sail_mesh_sha256']
    data=np.load(path)
    part=parts[int(data['iid'])]
    v=world(part,data['v'])
    f=data['f']
    n=(data['n']/vector(part,'scale',1.))@rotation(part.find('rotation')).T
    tint=list(bytes.fromhex(part.find('color').get('hex')[:6]))
    g['Sail']=(v[f],np.broadcast_to(tint,(len(f),3)),n.mean(1))
    return build,p,parts,groups,g,v,f


def seam_checks(parts):
    plan=np.load(HERE/'Planned701.npz')
    expected=dict(zip(plan['ids'],plan['vertices']))
    old,_=read(HERE.parent/'955A_v3'/'955A_V3.na')
    pairs=defaultdict(list)
    actual=[]
    for i,part in parts.items():
        if part.get('id')!='701':
            continue
        v=unity_vertices(part)
        actual.append(v)
        target=expected[i] if i in expected else mesh(old[i])[0]
        assert np.linalg.norm(target-v,axis=1).max()<.001
        for a,b in zip(target,v):
            pairs[tuple(a.round(6))].append(b)
    rows=np.array(actual)
    f=rows[:,F[:2]]
    normals=np.cross(f[:,:,1]-f[:,:,0],f[:,:,2]-f[:,:,0])[:,:,2]
    advance=rows[:,:4,2].mean(1)-rows[:,4:,2].mean(1)
    jac=check_hexes(rows)
    assert (normals>0).all() and (advance>0).all() and (jac>0).all(), jac.min()
    assert all(volume(v,F)>1e-10 for v in rows)
    shared=[np.asarray(v) for v in pairs.values() if len(v)>1]
    mismatch=max(np.linalg.norm(v[:,None]-v[None,:],axis=2).max() for v in shared)
    assert mismatch<=.001
    return {'checked_701':len(rows),'minimum_701_forward_m':float(advance.min()),
            'shared_701_positions':len(shared),'shared_701_max_mm':float(1000*mismatch)}


def curvature(v,f,geom,previous,reference):
    _,weld=np.unique(np.round(v,6),axis=0,return_inverse=True)
    edges=np.sort(weld[f[:,[0,1,1,2,2,0]]].reshape(-1,2),axis=1)
    unique,hits=np.unique(edges,axis=0,return_counts=True)
    solid=volume(v,f)
    nz=np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)>1e-11
    assert (hits==2).all() and solid>0 and nz.all(), (Counter(hits),solid,nz.sum(),len(f))
    hull=np.concatenate([geom[g][0] for g in ('Round hull','Main hull')])
    d=Surface(hull)
    s=Surface(geom['Sail'][0])
    depths=[]
    for z in np.linspace(v[:,2].min()+.0005,v[:,2].max()-.0005,87):
        cut=s.cut(float(z))
        x,y=cut.reshape(-1,2)[np.argmin(cut[...,1])]
        depths.append(d.outward(float(z),float(x))-y)
    assert min(depths)>.05,min(depths)
    metrics=visible_sail(Source(reference).components('Sail_Submerged')[0],geom['Sail'][0],
                         previous['Sail'][0],hull)
    return {'v3':metrics['v2'],'v4':metrics['v3'],'evaluated_triangles':len(f),
            'mesh_closed':True,'minimum_foot_embed_m':float(min(depths))}


def checks():
    build,candidate,parts,groups,model,v,f=load()
    baseline=Path(build['baseline'])
    reference=Path(build['reference'])
    old,_=read(baseline)
    assert len(parts)==len(ET.parse(candidate).findall('./ship/part'))<=2800
    assert set(p.get('id') for p in parts.values())=={'0','701','717','1148','1669'}
    assert groups['Sail']==[i for i,p in parts.items() if p.get('id')=='1669']
    assert sorted(sum(groups.values(),[]))==sorted(parts)
    assert digest(candidate)==build['candidate_sha256'] and digest(baseline)==build['baseline_sha256']
    assert digest(reference)==build['reference_sha256']
    kept=set(old)-set(build['removed_ids'])
    assert all(ET.tostring(parts[i])==ET.tostring(old[i]) for i in kept)
    assert len(build['bow_closed_covers'])==6 and len(build['hatches'])==16
    assert sorted(sum(build['bow_closed_covers'].values(),[]))==sorted(groups['Bow fairings'])
    assert sorted(i for h in build['hatches'].values() for i in h['cover_parts'])==sorted(groups['Deck hatches'])
    paint_ids=sum((groups[g] for g in ('White waterline','Walkway trim','Draft marks','Hatch ears')),[])
    assert all(parts[i].get('ignorePhysics')=='true' for i in paint_ids)
    old_geom=geometry(Path(build['grouped_v3']))
    seams=seam_checks(parts)
    sail=curvature(v,f,model,old_geom,reference)
    report={'candidate_sha256':digest(candidate),'baseline_sha256':digest(baseline),
            'reference_sha256':digest(reference),'parts':len(parts),'retained_parts':len(kept),
            'types':dict(Counter(p.get('id') for p in parts.values())),
            **seams,'sail':sail,'verified_nonphysical_details':len(paint_ids),
            'waterline':{k:build[k] for k in ('elevation_m','width_m','span_z_m',
                         'maximum_chord_error_m','atlas_waterline_samples','walkway_parts')},
            'closed_deck_covers':len(build['hatches']),
            'closed_bow_covers':len(build['bow_closed_covers']),'game_runtime_test':False}
    (HERE/'Verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
    print(json.dumps(report,indent=2))


def render():
    b,_,_,_,geom,_,_=load()
    models=[obj_geometry(Path(b['reference'])),combine(geometry(Path(b['grouped_v3']))),combine(geom)]
    views=[
        ('SAIL PROFILE',(1,.15,.04),([-2.4,7.55,23.2],[2.4,12,47])),
        ('AFT SAIL TRANSITION',(1,.52,-.64),([-2,7.95,23],[2,10.6,27.9])),
        ('FORWARD SAIL TRANSITION',(1,.44,.62),([-2,7.8,41.6],[2,11.8,46.6])),
        ('CLOSED DECK COVERS',(0,1,0),([-5.4,6,-12.5],[5.4,8.6,15.8])),
        ('CLOSED BOW COVERS',(0,.52,.92),([-4.25,1.2,80],[4.25,5.5,84.9])),
        ('WHITE LINE AND WALKWAY',(1,.44,.20),([-6.5,1,60],[6.5,7,85.1])),
    ]
    w,h=740,265
    sheet=Image.new('RGB',(w*3,58+len(views)*(h+27)),(19,32,43))
    draw=ImageDraw.Draw(sheet)
    large=ImageFont.truetype('arial.ttf',25)
    small=ImageFont.truetype('arial.ttf',17)
    for j,name in enumerate(('SUBMERGED OBJ ×68.81','NAVALART V3','NAVALART V4')):
        draw.text((j*w+20,14),name,font=large,fill='white')
    for i,(label,cam,(lo,hi)) in enumerate(views):
        y=58+i*(h+27)
        bounds=np.array(list(product(*zip(lo,hi))))
        for j,m in enumerate(models):
            draw.text((j*w+20,y),label,font=small,fill='white')
            sheet.paste(view(m,cam,(w,h),bounds),(j*w,y+23))
    sheet.save(HERE/'955A_V4_Details.png')


if __name__=='__main__':
    (render if len(sys.argv)>1 and sys.argv[1]=='--render' else checks)()
