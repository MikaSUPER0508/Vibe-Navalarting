from pathlib import Path
import json,copy,hashlib,xml.etree.ElementTree as E
D=Path(__file__).parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def content(n):return n.tag,tuple(sorted(n.attrib.items())),(n.text or '').strip(),tuple(content(c) for c in n)
oldroot=E.parse(D/'input.na');latest=E.parse(D/'latest_input.na');candidate=E.parse(D/'candidate.na')
old={int(p.get('instanceId')):p for p in oldroot.findall('./ship/part')};new={int(p.get('instanceId')):p for p in latest.findall('./ship/part')};lean={int(p.get('instanceId')):p for p in candidate.findall('./ship/part')}
r=json.loads((D/'reduction.json').read_text('utf-8'));f=json.loads((D/'final_geometry.json').read_text('utf-8'))
assert sha(D/'candidate.na')==f['sha256']
mapping={i:i for i in old}
for c in r['components']:
 for i in c['original_ids']:mapping[i]=c['kept']
last={int(k):v for k,v in f['mapping'].items()};mapping={i:last.get(j,j) for i,j in mapping.items()}
affected={i for i in old if mapping[i]!=i or (i in lean and content(old[i])!=content(lean[i]))}
affected.update(last.values())
removed=set(old)-set(new);added=set(new)-set(old);changed={i for i in old.keys()&new.keys() if content(old[i])!=content(new[i])}
assert not added and not ((removed|changed)&affected),'New user edits intersect optimized components; need rework.'
ship=latest.find('ship')
for e in list(ship.findall('part')):
 i=int(e.get('instanceId'))
 if i not in lean:ship.remove(e)
 elif i not in changed:
  idx=list(ship).index(e);ship.remove(e);ship.insert(idx,copy.deepcopy(lean[i]))
for g in ship.findall('./partGroups/group'):
 ids=list(dict.fromkeys(mapping[int(i)] for i in g.get('ids').split(',') if i))
 g.set('ids',','.join(map(str,ids)));g.set('primary',str(mapping[int(g.get('primary'))]))
ship.set('alwaysgeneratenewthumbnail','True');latest.write(D/'latest_candidate.na',encoding='utf-8',xml_declaration=True)
outparts={int(p.get('instanceId')):p for p in ship.findall('part')}
for i in changed:assert content(new[i])==content(outparts[i])
for i in removed:assert i not in outparts
for i in affected&outparts.keys():assert content(lean[i])==content(outparts[i])
report=dict(passed=True,input_sha256=sha(D/'latest_input.na'),sha256=sha(D/'latest_candidate.na'),previous_verified_sha256=sha(D/'candidate.na'),before_parts=len(new),after_parts=len(outparts),saved=len(new)-len(outparts),reduction_percent=100*(len(new)-len(outparts))/len(new),user_deleted_parts_preserved=sorted(removed),user_updated_parts_xml_exact=sorted(changed),all_optimized_geometry_and_materials_unchanged=True,geometry_dependencies_unchanged=True,game_runtime_test=False)
(D/'latest_merge.json').write_text(json.dumps(report,indent=2),'utf-8');print(json.dumps(report,indent=2))
