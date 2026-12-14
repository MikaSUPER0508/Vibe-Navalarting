from pathlib import Path
import json,hashlib,collections,xml.etree.ElementTree as E
D=Path(__file__).parent;P=D.parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def structure(e):return e.tag,tuple(sorted(e.attrib.items())),(e.text or '').strip(),tuple(structure(c) for c in e)
oldroot=E.parse(P/'input.na');latroot=E.parse(P/'latest_input.na')
old={int(e.get('instanceId')):e for e in oldroot.findall('./ship/part')};lat={int(e.get('instanceId')):e for e in latroot.findall('./ship/part')}
red=json.loads((P/'reduction.json').read_text('utf-8'));final=json.loads((D/'final_validation.json').read_text('utf-8'));step=json.loads((P/'final_geometry.json').read_text('utf-8'))
deleted=set(old)-set(lat);added=set(lat)-set(old);changed={i for i in old.keys()&lat.keys() if structure(old[i])!=structure(lat[i])}
assert deleted=={104,105} and not added and len(changed)==10
dependencies={i for c in red['components'] for i in c['original_ids']}
dependencies|={int(i) for i in step['mapping']}|set(step['mapping'].values())
assert not (deleted|changed)&dependencies
assert oldroot.getroot().attrib==latroot.getroot().attrib
assert oldroot.find('ship').attrib==latroot.find('ship').attrib
gchanges=[]
for j,(a,b) in enumerate(zip(oldroot.findall('./ship/partGroups/group'),latroot.findall('./ship/partGroups/group'))):
 assert {k:v for k,v in a.attrib.items() if k!='ids'}=={k:v for k,v in b.attrib.items() if k!='ids'}
 before=list(map(int,a.get('ids').split(',')));after=list(map(int,b.get('ids').split(',')))
 assert after==[i for i in before if i not in deleted]
 if before!=after:gchanges.append(dict(group_index=j,name=a.get('name'),deleted_ids=sorted(set(before)-set(after))))
changes=[]
for i in sorted(changed):
 a,b=old[i],lat[i];delta=[]
 for k in a.attrib.keys()|b.attrib.keys():
  if a.get(k)!=b.get(k):delta.append(dict(node='part',attribute=k,before=a.get(k),after=b.get(k)))
 assert len(a)==len(b)
 for x,y in zip(a,b):
  assert x.tag==y.tag
  for k in x.attrib.keys()|y.attrib.keys():
   if x.get(k)!=y.get(k):delta.append(dict(node=x.tag,attribute=k,before=x.get(k),after=y.get(k)))
 assert all(x['node'] in ['rotation','scale'] or (x['node']=='part' and x['attribute']=='mirroredPartId') for x in delta)
 changes.append(dict(instanceId=i,attribute_changes=delta))
delta_report=dict(passed=True,original_input_sha256=sha(P/'input.na'),latest_input_sha256=sha(P/'latest_input.na'),latest_input_parts=len(lat),deleted_user_ids=sorted(deleted),changed_user_ids=sorted(changed),merge_dependency_count=len(dependencies),user_delta_intersects_geometry_dependencies=False,group_changes=gchanges,attribute_changes=changes)
(D/'latest_delta_validation.json').write_text(json.dumps(delta_report,indent=2),'utf-8')
path=P/'latest_candidate.na'
if not path.exists():print(json.dumps(delta_report,indent=2));raise SystemExit
result=E.parse(path);new={int(e.get('instanceId')):e for e in result.findall('./ship/part')};previous=E.parse(P/'candidate.na');prev={int(e.get('instanceId')):e for e in previous.findall('./ship/part')}
assert len(new)==4482 and set(prev)-set(new)==deleted and not set(new)-set(prev)
for i in new:
 assert structure(new[i])==structure(lat[i] if i in changed else prev[i]),i
# Previously proved 320-piece reduction is identical on all dependencies.
assert all(i not in changed for i in dependencies)
for i in changed:assert structure(new[i])==structure(lat[i])
finalmap={j:c['kept'] for c in red['components'] for j in c['original_ids']}
for k,v in step['mapping'].items():
 k=int(k)
 for i in list(finalmap):
  if finalmap[i]==k:finalmap[i]=v
 finalmap[k]=v
for a,b in zip(latroot.findall('./ship/partGroups/group'),result.findall('./ship/partGroups/group')):
 expected=list(dict.fromkeys(finalmap.get(int(i),int(i)) for i in a.get('ids').split(',')))
 assert list(map(int,b.get('ids').split(',')))==expected
 assert int(b.get('primary'))==finalmap.get(int(a.get('primary')),int(a.get('primary')))
 assert {k:v for k,v in a.attrib.items() if k not in ['ids','primary']}=={k:v for k,v in b.attrib.items() if k not in ['ids','primary']}
opaque=[i for i,e in lat.items() if e.get('id') not in ['0','701']];assert all(structure(lat[i])==structure(new[i]) for i in opaque)
report=dict(passed=True,latest_input_sha256=sha(P/'latest_input.na'),sha256=sha(path),initial_parts=len(lat),output_parts=len(new),saved=len(lat)-len(new),previous_proved_candidate_sha256=final['sha256'],previous_proof_remains_applicable=True,previous_full_surface_samples=final['previous_full_audit']['surface_samples'],maximum_previous_surface_deviation_m=final['previous_full_audit']['maximum_candidate_to_original_actual_triangle_distance_m'],source_delta_proof=delta_report,all_latest_user_changes_preserved=True,all_other_parts_xml_match_proved_candidate=True,groups_match_latest_source_after_same_reduction_mapping=True,unknown_native_parts_xml_exact=opaque,game_runtime_test=False)
(D/'latest_validation.json').write_text(json.dumps(report,indent=2),'utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='source_delta_proof'},indent=2))
