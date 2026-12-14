from pathlib import Path
import copy, json, xml.etree.ElementTree as E
import numpy as np
from contact import D,G,xyz,local_vertices,parts,digest,footprint_of,hull_skin,skin_height,gap_proof,shifted_skin

ROOT,BYID=parts(D/'input.na')
sources=json.loads((D/'input_sources.json').read_text('utf8'))
assert digest(D/'input.na')==sources['ship']['sha256']
assert digest(D/'star.napart')==sources['star']['sha256']
ship=ROOT.find('ship')
original_count=len(BYID)
source_children=[BYID[i] for i in range(26,31)]
source_wrapper=BYID[31]
assert all(e.get('customPartId')=='31' for e in source_children)
origin=xyz(source_children[0].find('position'))
source_rotation=G.rotation(source_children[0].find('rotation'))
source_vertices=[local_vertices(e) for e in source_children]
asset=E.parse(D/'star.napart').findall('./customPart/part')
assert len(asset)==5
assert max(np.max(abs(local_vertices(a)-v)) for a,v in zip(asset,source_vertices))<1e-7
for e in source_children:
    assert np.max(abs(xyz(e.find('position'))-origin))<1e-10
    assert np.max(abs(G.rotation(e.find('rotation'))-source_rotation))<1e-10
    assert np.all(xyz(e.find('scale'))==1)

def fmt(x):
    return format(float(np.float32(x)),'.9g') if abs(x)>1e-12 else '0'

def setxyz(e,q):
    for k,x in zip('xyz',q):
        e.set(k,fmt(x))

def write_vertices(e,v):
    for p,q in zip(G.PRE,v):
        for k,x in zip('xyz',q):
            e.find('vertexData').set(p+k,fmt(x))

nextid=max(BYID)+1
port_ids=list(range(nextid,nextid+5));port_parent=nextid+5
report=[]
for side in ['starboard','port']:
    children=source_children if side=='starboard' else [copy.deepcopy(e) for e in source_children]
    wrapper=source_wrapper if side=='starboard' else copy.deepcopy(source_wrapper)
    o=origin.copy();vertices=[v.copy() for v in source_vertices]
    angles=xyz(source_children[0].find('rotation'))
    if side=='port':
        o[0]*=-1;angles[[1,2]]*=-1
        for j,e in enumerate(children):
            e.set('instanceId',str(port_ids[j]));e.set('customPartId',str(port_parent))
        wrapper.set('instanceId',str(port_parent))
        for j,v in enumerate(vertices):
            v[:,0]*=-1
            vertices[j]=v[[1,0,3,2,5,4,7,6]]
        for e in children+[wrapper]:
            setxyz(e.find('rotation'),angles)
    r=G.rotation(children[0].find('rotation'))
    fp=footprint_of(vertices)
    skin=hull_skin(ROOT,BYID,o,r,fp)
    h0=skin_height(skin,[0,0])
    new_origin=o+r[:,2]*h0
    fit=[]
    for v in vertices:
        q=v.copy()
        for j,p in enumerate(q):
            if p[2]<.01:
                q[j,2]=skin_height(skin,p[:2])-h0
        fit.append(q)
    relative_skin=shifted_skin(skin,h0)
    proof=gap_proof(fit,relative_skin)
    embed=max(0,proof['maximum_back_minus_hull_m'])+.0003
    assert embed<.002, ('unexpected local fitting error',side,embed)
    for e,v in zip(children,fit):
        v[v[:,2]<.06,2]-=embed
        write_vertices(e,v);setxyz(e.find('position'),new_origin)
    actual=[local_vertices(e) for e in children]
    cloud=np.concatenate(actual);size=cloud.max(0)-cloud.min(0);center=(cloud.max(0)+cloud.min(0))*.5
    setxyz(wrapper.find('position'),xyz(children[0].find('position'))+r@center)
    for prefix,q in [('s',size),('c',center)]:
        for k,x in zip('xyz',q):
            wrapper.find('customPart').set(prefix+k,fmt(x))
    if side=='port':
        # Keep the existing hierarchy representation, with world-space child poses.
        ship.insert(len(ship.findall('part')),wrapper)
        for e in children:
            ship.insert(len(ship.findall('part')),e)
    report.append(dict(side=side,child_ids=[int(e.get('instanceId')) for e in children],
        wrapper_id=int(wrapper.get('instanceId')),source_origin=o.tolist(),fitted_origin=xyz(children[0].find('position')).tolist(),
        rotation_degrees=xyz(children[0].find('rotation')).tolist(),normal=r[:,2].tolist(),
        inward_center_shift_m=-h0,hidden_embed_m=embed,contact_hull_ids=sorted(set(t['id'] for t in skin)),
        local_size_m=size.tolist(),local_center_m=center.tolist()))

ship.set('alwaysgeneratenewthumbnail','True')
E.ElementTree(ROOT).write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
manifest=dict(input_sha256=digest(D/'input.na'),candidate_sha256=digest(D/'candidate.na'),
    input_count=original_count,result_count=len(ship.findall('part')),removed=[],merged=[],
    modified=[26,27,28,29,30,31],added=port_ids+[port_parent],stars=report,
    user_instruction='不用合并；全部原有零件保留。两侧各5件原生701五棱立体星，沿用V9标记位置，底面适配现有船壳。',
    unchanged_custom_part_asset=sources['star'],game_runtime_test=False)
assert manifest['result_count']==original_count+6==3006
(D/'build_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
print(json.dumps(manifest,ensure_ascii=True,indent=2))
