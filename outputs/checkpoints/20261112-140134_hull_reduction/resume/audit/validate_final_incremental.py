from pathlib import Path
import sys,json,hashlib,collections,xml.etree.ElementTree as E
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
import numpy as np
from scipy.spatial import ConvexHull
sys.path.insert(0,str(Path(__file__).parents[2]/'tools'))
import native_io as N
D=Path(__file__).parent;P=D.parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
basepath=P/'first_candidate.na';finalpath=P/'candidate.na';base=E.parse(basepath);final=E.parse(finalpath)
old={int(e.get('instanceId')):e for e in base.findall('./ship/part')};new={int(e.get('instanceId')):e for e in final.findall('./ship/part')}
full=json.loads((D/'independent_validation.json').read_text('utf-8'));step=json.loads((P/'final_geometry.json').read_text('utf-8'));contain=json.loads((D/'current_contained.json').read_text('utf-8'));overlap=json.loads((D/'overlap_prisms.json').read_text('utf-8'))
assert full['passed'] and sha(basepath)==full['candidate_sha256']==step['base_sha256']==contain['candidate_sha256']==overlap['candidate_sha256']
assert sha(finalpath)==step['sha256']
mapping={int(k):v for k,v in step['mapping'].items()}
removed=set(mapping);changed={x['kept'] for x in step['overlap_merges']}
assert set(old)-set(new)==removed and not set(new)-set(old)
assert len(old)==4490 and len(new)==4484
def structure(e):return e.tag,tuple(sorted(e.attrib.items())),(e.text or '').strip(),tuple(structure(c) for c in e)
def metadata(e):return tuple(sorted((k,v) for k,v in e.attrib.items() if k!='instanceId')),tuple(structure(c) for c in e if c.tag not in ['position','rotation','scale','vertexData'])
unchanged=[]
for i in new:
 if i not in changed:assert structure(old[i])==structure(new[i]);unchanged.append(i)
oldgroups=base.findall('./ship/partGroups/group');newgroups=final.findall('./ship/partGroups/group');assert len(oldgroups)==len(newgroups)
members=collections.defaultdict(list)
for j,(g,h) in enumerate(zip(oldgroups,newgroups)):
 for i in g.get('ids').split(','):members[int(i)].append(j)
 expected=list(dict.fromkeys(mapping.get(int(i),int(i)) for i in g.get('ids').split(',')))
 assert list(map(int,h.get('ids').split(',')))==expected
 assert int(h.get('primary'))==mapping.get(int(g.get('primary')),int(g.get('primary')))
 assert {k:v for k,v in g.attrib.items() if k not in ['ids','primary']}=={k:v for k,v in h.attrib.items() if k not in ['ids','primary']}
contained=[]
for rec in contain['deletable']:
 i=rec['remove'];j=rec['retained_container'];assert mapping[i]==j and metadata(old[i])==metadata(old[j]);assert members[i]==members[j]
 assert structure(old[j])==structure(new[j])
 a=N.read701(old[i]);b=N.read701(new[j]);worst=-float('inf')
 for t in b[N.F]:
  n=np.cross(t[1]-t[0],t[2]-t[0]);length=np.linalg.norm(n)
  if length>1e-12:worst=max(worst,float(((a-t[0])@(n/length)).max()))
 assert worst<=1e-7
 contained.append(dict(removed=i,retained_container=j,maximum_actual_F_halfspace_distance_m=worst,same_complete_metadata_and_groups=True))
merged=[]
for rec in overlap['items']:
 i=rec['kept'];j=rec['remove'];assert mapping[j]==i
 assert metadata(old[i])==metadata(old[j])==metadata(new[i]);assert members[i]==members[j]
 v=N.read701(new[i]);expected=np.array(rec['new_vertices']);maxdiff=float(abs(v-expected).max());assert maxdiff<1.1e-5
 # Direct native F supporting-plane check of final serialized coordinates.
 actualerror=0.
 for t in v[N.F]:
  n=np.cross(t[1]-t[0],t[2]-t[0]);length=np.linalg.norm(n)
  if length>1e-12:actualerror=max(actualerror,float(((v-t[0])@(n/length)).max()))
 assert actualerror<1e-7 and N.volume(v)>0
 h=ConvexHull(v);before=np.concatenate([N.read701(old[i]),N.read701(old[j])]);outside=float((before@h.equations[:,:3].T+h.equations[:,3]).max());assert outside<1e-7
 volumeerror=abs(N.volume(v)-rec['proof']['expected_exact_union_volume_m3']);assert volumeerror<1e-8
 merged.append(dict(kept=i,removed=j,same_complete_metadata_and_groups=True,maximum_serialized_vertex_to_proposal_difference_m=maxdiff,maximum_actual_F_convex_error_m=actualerror,maximum_previous_vertex_outside_final_m=outside,actual_F_volume_m3=N.volume(v),analytic_union_volume_error_m3=volumeerror,exact_same_footprint_height_interval_union=rec['proof']))
opaque=[i for i,e in old.items() if e.get('id') not in ['0','701']];assert all(structure(old[i])==structure(new[i]) for i in opaque)
report=dict(passed=True,input_sha256=full['input_sha256'],base_sha256=sha(basepath),sha256=sha(finalpath),initial_parts=4804,output_parts=len(new),saved=4804-len(new),previous_full_audit=dict(file='independent_validation.json',passed=full['passed'],sha256=full['candidate_sha256'],surface_samples=full['surface_samples'],maximum_candidate_to_original_actual_triangle_distance_m=full['maximum_candidate_to_original_actual_triangle_distance_m']),incremental_unchanged_xml_exact=len(unchanged),removed_ids=sorted(removed),changed_ids=sorted(changed),contained_details=contained,overlap_details=merged,groups_preserved_with_mapping=True,group_count=len(newgroups),unknown_native_parts_xml_unchanged=opaque,game_runtime_test=False)
(D/'final_validation.json').write_text(json.dumps(report,indent=2),'utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ['contained_details','overlap_details']},indent=2))
