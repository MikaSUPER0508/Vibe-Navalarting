import copy, json, collections, xml.etree.ElementTree as E
import numpy as np
from shapely.geometry import Polygon,Point
from shapely.ops import unary_union
from contact import *

def canon(e):
    return (e.tag,tuple(sorted(e.attrib.items())),e.text.strip() if e.text else '',tuple(canon(n) for n in e))

before,old=parts(D/'input.na');after,new=parts(D/'candidate.na')
manifest=json.loads((D/'build_manifest.json').read_text('utf8'))
assert len(old)==3000 and len(new)==3006
assert set(old)<=set(new)
assert sorted(set(new)-set(old))==manifest['added']
changed=sorted(i for i in old if canon(old[i])!=canon(new[i]))
assert changed==manifest['modified'],changed
for i in range(26,31):
    a=copy.deepcopy(old[i]);b=copy.deepcopy(new[i])
    for tag in ['vertexData','position']:
        a.remove(a.find(tag));b.remove(b.find(tag))
    assert canon(a)==canon(b)
a=copy.deepcopy(old[31]);b=copy.deepcopy(new[31])
for tag in ['position','customPart']:
    a.remove(a.find(tag));b.remove(b.find(tag))
assert canon(a)==canon(b)
assert canon(before.find('./ship/partGroups'))==canon(after.find('./ship/partGroups'))
for k,v in before.find('ship').attrib.items():
    if k!='alwaysgeneratenewthumbnail':assert after.find('ship').get(k)==v
for g in after.findall('./ship/partGroups/group'):
    assert all(int(i) in new for i in g.get('ids').split(','))
assert len(new)==len(after.findall('./ship/part'))

def heights_at(points,triangles):
    h=np.full(len(points),-np.inf)
    for t in triangles:
        if abs(np.cross(t[1]-t[0],t[2]-t[0])[2])<1e-12:continue
        u=np.linalg.solve(np.column_stack([t[1,:2]-t[0,:2],t[2,:2]-t[0,:2]]),(points-t[0,:2]).T).T
        ok=(u[:,0]>=-1e-9)&(u[:,1]>=-1e-9)&(u.sum(1)<=1+1e-9)
        h[ok]=np.maximum(h[ok],np.c_[points[ok],np.ones(ok.sum())]@plane(t))
    return h

star_proofs=[];clouds=[]
for spec in manifest['stars']:
    es=[new[i] for i in spec['child_ids']];o=xyz(es[0].find('position'));r=G.rotation(es[0].find('rotation'))
    vv=[local_vertices(e) for e in es];fp=footprint_of(vv)
    skin=hull_skin(after,new,o,r,fp);proof=gap_proof(vv,skin);coverage=coverage_proof(vv,skin,.00015)
    assert proof['maximum_back_minus_hull_m']<-.0002,proof
    assert coverage['uncovered_projected_area_m2']<1e-12,coverage
    assert coverage['worst_uncovered_boundary_gap_m']<.00001,coverage
    assert len(es)==5
    volumes=[];roofs=[];backs=[];ridge_angles=[];outline=[];apexes=[]
    for e,v in zip(es,vv):
        assert e.get('id')=='701' and e.get('customPartId')==str(spec['wrapper_id'])
        assert e.find('color').get('hex')=='FF0000'
        assert np.all(xyz(e.find('scale'))==1)
        assert np.max(abs(xyz(e.find('position'))-o))<1e-12
        vol=G.volume(v,G.F);assert vol>0;volumes.append(vol)
        tris=v[G.F];normal=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
        roof=tris[normal[:,2]>1e-12];back=tris[normal[:,2]<-1e-12]
        assert len(roof)==len(back)==2
        roofs.extend(roof);backs.extend(back)
        nn=normal[normal[:,2]>1e-12];nn/=np.linalg.norm(nn,axis=1)[:,None]
        ridge_angles.append(float(np.degrees(np.arccos(np.clip(nn[0]@nn[1],-1,1)))))
        apexes.extend(v[v[:,2]>.1])
        outline.extend(v[np.linalg.norm(v[:,:2],axis=1)>.5])
    assert min(ridge_angles)>30
    apexes=np.array(apexes);assert np.max(np.linalg.norm(apexes-apexes[0],axis=1))<1e-9
    center_relief=float(apexes[0,2]-skin_height(skin,[0,0]));assert .1199<center_relief<.1201
    assert len(fp.interiors)==0
    assert abs(sum(Polygon(t[:,:2]).area for t in backs)-fp.area)<1e-10
    xx=np.linspace(fp.bounds[0],fp.bounds[2],201);yy=np.linspace(fp.bounds[1],fp.bounds[3],201)
    sample=np.array([[x,y] for x in xx for y in yy if fp.covers(Point(x,y))])
    bt=heights_at(sample,np.array(backs));rt=heights_at(sample,np.array(roofs))
    # Independent direct projected native triangle queries (not the visible-cell overlay).
    hull_tris=[]
    for i in spec['contact_hull_ids']:
        v,f=G.mesh(new[i]);hull_tris.extend(((v-o)@r)[f])
    ht=heights_at(sample,np.array(hull_tris))
    assert np.all(np.isfinite(bt)) and np.all(np.isfinite(ht)) and np.all(np.isfinite(rt))
    sample_gap=float((bt-ht).max());assert sample_gap<-.0002
    visible_fraction=float(np.mean(rt>ht));assert visible_fraction>.99
    wrapper=new[spec['wrapper_id']];link=[i for i,e in new.items() if e.get('customPartId')==str(spec['wrapper_id'])]
    assert sorted(link)==sorted(spec['child_ids'])
    cloud=np.concatenate(vv);size=cloud.max(0)-cloud.min(0);center=(cloud.max(0)+cloud.min(0))*.5
    meta=wrapper.find('customPart')
    assert max(abs(float(meta.get('s'+k))-x) for k,x in zip('xyz',size))<1e-7
    assert max(abs(float(meta.get('c'+k))-x) for k,x in zip('xyz',center))<1e-7
    assert np.linalg.norm(xyz(wrapper.find('position'))-(o+r@center))<.00002
    worlds=np.concatenate([G.mesh(e)[0] for e in es]);clouds.append(worlds)
    star_proofs.append(dict(side=spec['side'],native_parts=5,volumes_m3=volumes,
        roof_facets=10,raised_ridges=5,ridge_dihedral_degrees=ridge_angles,
        center_relief_m=center_relief,base_contact=proof,full_footprint_coverage=coverage,
        direct_native_triangle_samples=len(sample),sample_maximum_base_gap_m=sample_gap,
        projected_visible_star_fraction=visible_fraction,metadata_matches_actual_mesh=True))

from scipy.spatial import cKDTree
a=clouds[0].copy();a[:,0]*=-1
symmetry=float(max(cKDTree(clouds[1]).query(a)[0].max(),cKDTree(a).query(clouds[1])[0].max()))
assert symmetry<.00001,symmetry
sources=json.loads((D/'input_sources.json').read_text('utf8'))
assert digest(sources['star']['path'])==sources['star']['sha256']
report=dict(passed=True,input_sha256=digest(D/'input.na'),candidate_sha256=digest(D/'candidate.na'),
    input_parts=3000,result_parts=3006,removed=[],merged=[],added=manifest['added'],modified=changed,
    original_parts_preserved_exactly=3000-len(changed),all_original_groups_identical=True,
    unrelated_hull_rails_superstructure_turrets_unchanged=True,star_asset_unchanged=True,
    mirrored_mesh_maximum_difference_m=symmetry,stars=star_proofs,game_runtime_test=False)
(D/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
print(json.dumps(report,ensure_ascii=True,indent=2))
