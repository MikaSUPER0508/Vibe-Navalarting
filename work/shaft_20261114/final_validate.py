from pathlib import Path
import json,hashlib,xml.etree.ElementTree as E
import numpy as np
from native_geometry import mesh,volume
D=Path(__file__).parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def content(n):return n.tag,tuple(sorted(n.attrib.items())),(n.text or '').strip(),tuple(content(c) for c in n)
root=E.parse(D/'final_candidate.na');oldroot=E.parse(D/'input.na');old={int(p.get('instanceId')):p for p in oldroot.findall('./ship/part')};new={int(p.get('instanceId')):p for p in root.findall('./ship/part')}
r=json.loads((D/'final_build_report.json').read_text('utf-8'));assert sha(D/'final_candidate.na')==r['sha256'] and sha(D/'input.na')==r['input_sha256']
added=set(new)-set(old);removed=set(old)-set(new)
assert removed==set(r['deleted_existing_ids'])=={4581,4583,170,171,172,173,174}
assert len(added)==r['total_added'] and r['propulsion_total']<=40 and r['rudder']<=10
assert len(new)==len(root.findall('./ship/part'))==r['output_parts']
for i in old.keys()&new.keys():assert content(old[i])==content(new[i]),i
base={int(p.get('instanceId')):p for p in E.parse(D/'checkpoints/shafts20/candidate.na').findall('./ship/part')}
for i in r['shaft_ids']:assert content(new[i])==content(base[i])
mapping={int(k):v for k,v in r['template_to_final_instanceId'].items()}
for path in [D/'reference/support_additions.xml',D/'rudder/additions.xml']:
 for p in E.parse(path).getroot().findall('part'):
  i=mapping[int(p.get('instanceId'))];p.set('instanceId',str(i))
  for k in ['mirroredPartId','customPartId']:
   if p.get(k) is not None and int(p.get(k)) in mapping:p.set(k,str(mapping[int(p.get(k))]))
  assert content(new[i])==content(p)
minimum=1e9;newtypes={}
for i in added:
 e=new[i];assert e.get('id') in ['0','701'];newtypes[e.get('id')]=newtypes.get(e.get('id'),0)+1
 v,f=mesh(e);vol=volume(v,f);assert np.isfinite(v).all() and vol>1e-10;minimum=min(minimum,vol)
 for n in e:
  if n.tag not in ['position','rotation','scale','data','vertexData']:continue
  for value in n.attrib.values():
   try:x=float(value)
   except ValueError:continue
   assert np.isfinite(x) and abs(x-round(x,5))<1e-10
og=oldroot.findall('./ship/partGroups/group');ng=root.findall('./ship/partGroups/group');assert len(ng)==len(og)+2<=10
for a,b in zip(og,ng):
 assert {k:v for k,v in a.attrib.items() if k not in ['ids','primary']}=={k:v for k,v in b.attrib.items() if k not in ['ids','primary']}
 ids=[int(i) for i in a.get('ids').split(',') if i and int(i) not in removed]
 assert list(map(int,b.get('ids').split(',')))==ids
 assert int(b.get('primary'))==(int(a.get('primary')) if int(a.get('primary')) not in removed else ids[0])
assert set(map(int,ng[-2].get('ids').split(',')))==set(r['shaft_ids']+r['support_ids'])
assert set(map(int,ng[-1].get('ids').split(',')))==set(r['rudder_ids'])
assert len({g.get('hotkey') for g in ng})==len(ng)
for k,v in oldroot.find('ship').attrib.items():
 if k!='alwaysgeneratenewthumbnail':assert root.find('ship').get(k)==v
supportproof=json.loads((D/'reference/support_validation.json').read_text('utf-8'));rudderproof=json.loads((D/'rudder/validation.json').read_text('utf-8'))
assert supportproof['passed'] and supportproof['support_xml_sha256']==sha(D/'reference/support_additions.xml')==r['support_file_sha256']
assert rudderproof['passed'] and rudderproof['sha256']==sha(D/'rudder/additions.xml')==r['rudder_file_sha256']
assert rudderproof['stock_leaf_overlap_m']>.05
assert supportproof['minimum_hull_root_cap_embedding_m']>.05 and supportproof['maximum_sleeve_base_cap_outside_distance_m']<0
render=json.loads((D/'final_after/after_render.json').read_text('utf-8'));assert render['sha256']==r['sha256']
out=dict(passed=True,input_sha256=r['input_sha256'],sha256=r['sha256'],input_parts=len(old),output_parts=len(new),propulsion_shaft_parts=r['shafts'],support_parts=r['supports'],propulsion_total=r['propulsion_total'],propulsion_limit=40,rudder_parts=r['rudder'],rudder_limit=10,deleted_existing_ids=sorted(removed),original_parts_xml_exact=len(old)-len(removed),added_type_counts=newtypes,all_new_template_geometry_preserved_exact=True,groups=len(ng),propulsion_hotkey=r['propulsion_hotkey'],rudder_hotkey=r['rudder_hotkey'],new_geometry_decimal_places=5,minimum_new_native_volume_m3=minimum,maximum_new_vertex_difference_vs_blender_m=render['maximum_new_part_vertex_difference_vs_blender_m'],support_minimum_hull_embedding_m=supportproof['minimum_hull_root_cap_embedding_m'],rudder_stock_leaf_overlap_m=rudderproof['stock_leaf_overlap_m'],rudder_side_profile_approximation_maximum_m=rudderproof['maximum_side_profile_approximation_distance_m'],source_obj_sha256='a121daeeae604aff1d8fd8404c991bd5274044a2ad1c1ef7cab985afddf02129',source_scale=15,game_runtime_test=False)
(D/'final_validation.json').write_text(json.dumps(out,indent=2),'utf-8');print(json.dumps(out,indent=2))
