from pathlib import Path
import copy,json,hashlib,xml.etree.ElementTree as E
D=Path(__file__).parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
base=D/'checkpoints/shafts20/candidate.na';root=E.parse(base);ship=root.find('ship');source=E.parse(D/'input.na');old={int(p.get('instanceId')):p for p in source.findall('./ship/part')}
core=json.loads((D/'checkpoints/shafts20/build_report.json').read_text('utf-8'));assert sha(base)==core['sha256']
supportpath=D/'reference/support_additions.xml';rudderpath=D/'rudder/additions.xml'
supportroot=E.parse(supportpath).getroot();rudderroot=E.parse(rudderpath).getroot()
support=list(supportroot.findall('part'));rudder=list(rudderroot.findall('part'))
assert 0<len(support)<=20 and 0<len(rudder)<=10 and len(support)+core['added']<=40
removed=json.loads((D/'rudder/removed_ids.json').read_text('utf-8'))
if isinstance(removed,dict):removed=removed.get('removed_ids',removed.get('ids'))
assert set(removed)=={170,171,172,173,174},removed
for e in list(ship.findall('part')):
 if int(e.get('instanceId')) in removed:ship.remove(e)
for g in ship.findall('./partGroups/group'):
 ids=[int(i) for i in g.get('ids').split(',') if i and int(i) not in removed];g.set('ids',','.join(map(str,ids)))
 if int(g.get('primary')) in removed:g.set('primary',str(ids[0]))
nextid=max(int(e.get('instanceId')) for e in ship.findall('part'))+1
mapping={};sets={};appended=[]
for name,parts in [('supports',support),('rudder',rudder)]:
 ids=[]
 for e in parts:
  q=copy.deepcopy(e);sid=int(q.get('instanceId'));mapping[sid]=nextid;q.set('instanceId',str(nextid));ids.append(nextid);nextid+=1
  index=list(ship).index(ship.find('partGroups'));ship.insert(index,q);appended.append(q)
 sets[name]=ids
for e in appended:
 for k in ['mirroredPartId','customPartId']:
  if e.get(k) is not None and int(e.get(k)) in mapping:e.set(k,str(mapping[int(e.get(k))]))
pg=ship.find('partGroups');shaftgroup=next(g for g in pg if g.get('name')=='Propulsion shafts')
shaftgroup.set('ids',shaftgroup.get('ids')+','+','.join(map(str,sets['supports'])))
used={g.get('hotkey') for g in pg};hotkey=next(str(i) for i in range(10) if str(i) not in used)
E.SubElement(pg,'group',name='Rudder',hotkey=hotkey,primary=str(sets['rudder'][0]),ids=','.join(map(str,sets['rudder'])))
assert len(pg)<=10
ship.set('alwaysgeneratenewthumbnail','True');E.indent(root,space='  ');root.write(D/'final_candidate.na',encoding='utf-8',xml_declaration=True)
out=dict(input_sha256=sha(D/'input.na'),shaft_stage_sha256=core['sha256'],sha256=sha(D/'final_candidate.na'),input_parts=len(old),output_parts=len(ship.findall('part')),shafts=core['added'],supports=len(support),propulsion_total=core['added']+len(support),rudder=len(rudder),total_added=core['added']+len(support)+len(rudder),deleted_existing_ids=core['removed']+removed,support_file_sha256=sha(supportpath),rudder_file_sha256=sha(rudderpath),template_to_final_instanceId=mapping,shaft_ids=[p['instanceId'] for p in core['parts']],support_ids=sets['supports'],rudder_ids=sets['rudder'],propulsion_hotkey=shaftgroup.get('hotkey'),rudder_hotkey=hotkey,game_runtime_test=False)
(D/'final_build_report.json').write_text(json.dumps(out,indent=2),'utf-8');print(json.dumps(out,indent=2))
