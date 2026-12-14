from pathlib import Path
import sys,json,hashlib,collections,xml.etree.ElementTree as E
import numpy as np
sys.path.insert(0,str(Path(__file__).parents[1]/'tools'))
import native_io as N
D=Path(__file__).parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
oldroot=E.parse(D/'input.na');newroot=E.parse(D/'candidate.na')
old={int(p.get('instanceId')):p for p in oldroot.findall('./ship/part')};new={int(p.get('instanceId')):p for p in newroot.findall('./ship/part')}
r=json.loads((D/'reduction.json').read_text('utf-8'));f=json.loads((D/'final_geometry.json').read_text('utf-8'))
assert sha(D/'input.na')==r['input_sha256'] and sha(D/'candidate.na')==f['sha256']
mapping={i:i for i in old}
for c in r['components']:
 for i in c['original_ids']:mapping[i]=c['kept']
last={int(k):v for k,v in f['mapping'].items()}
mapping={i:last.get(j,j) for i,j in mapping.items()}
def content(n):return n.tag,tuple(sorted(n.attrib.items())),(n.text or '').strip(),tuple(content(c) for c in n)
def props(e):return (tuple(sorted((k,v) for k,v in e.attrib.items() if k!='instanceId')),tuple(content(c) for c in e if c.tag not in ['vertexData','position','rotation','scale']))
changed=[i for i in new if content(old[i])!=content(new[i])]
for i,j in mapping.items():
 assert j in new
 assert props(old[i])==props(new[j]),(i,j)
for i in changed:
 assert new[i].get('id')=='701'
 v=N.read701(new[i]);assert np.isfinite(v).all() and N.volume(v)>1e-10
 for n in new[i]:
  if n.tag not in ['vertexData','position','rotation','scale']:continue
  for k,value in n.attrib.items():
   try:x=float(value)
   except ValueError:continue
   assert abs(x-round(x,5))<1e-10,(i,n.tag,k,value)
protected=[i for i,e in old.items() if e.get('id')!='701' or any(abs(float(e.find('rotation').get(a)))>1e-7 for a in 'xyz')]
for i in protected:assert i in new and content(old[i])==content(new[i])
og=oldroot.findall('./ship/partGroups/group');ng=newroot.findall('./ship/partGroups/group');assert len(og)==len(ng)
for a,b in zip(og,ng):
 expected=list(dict.fromkeys(mapping[int(i)] for i in a.get('ids').split(',') if i))
 assert list(map(int,b.get('ids').split(',')))==expected
 assert int(b.get('primary'))==mapping[int(a.get('primary'))]
 assert {k:v for k,v in a.attrib.items() if k not in ['ids','primary']}=={k:v for k,v in b.attrib.items() if k not in ['ids','primary']}
assert len(new)==len(newroot.findall('./ship/part'))==4484
assert newroot.getroot().attrib==oldroot.getroot().attrib
for k,v in oldroot.find('ship').attrib.items():
 if k!='alwaysgeneratenewthumbnail':assert newroot.find('ship').get(k)==v
proof=json.loads((D/'audit/final_validation.json').read_text('utf-8'))
assert proof['passed'] and proof['sha256']==sha(D/'candidate.na')
out=dict(passed=True,input_sha256=sha(D/'input.na'),sha256=sha(D/'candidate.na'),before_parts=len(old),after_parts=len(new),saved=len(old)-len(new),reduction_percent=100*(len(old)-len(new))/len(old),retained_xml_exact=len(new)-len(changed),rewritten_parts=len(changed),protected_native_and_rotated_parts_xml_exact=len(protected),material_physics_armor_and_all_group_memberships_preserved=True,original_instance_ids_preserved=True,rewritten_geometry_decimal_places=5,waterline_group_count=sum(g.get('name')=='Waterline' for g in ng),groups=len(ng),game_runtime_test=False)
(D/'validation.json').write_text(json.dumps(out,indent=2),'utf-8');print(json.dumps(out,indent=2))
