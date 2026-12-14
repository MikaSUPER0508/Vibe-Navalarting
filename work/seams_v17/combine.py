from pathlib import Path
import json,hashlib,copy,sys,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sys.path.insert(0,str(R/'work/tools'))
from native_io import read701,F,volume
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
tree=E.parse(D/'input.na');ship=tree.find('ship');original={int(e.get('instanceId')):e for e in ship.findall('part')};meta={p['instanceId']:p for p in json.loads((D/'input_parts.json').read_text('utf-8'))}
removes=set();replacements={};additions=[];claimed={};mapping={i:[i] for i in original};operations=[]
for scope in ['upper','lower']:
 p=json.loads((D/scope/'patch.json').read_text('utf-8'))
 removed=set(map(int,p.get('remove_ids',[])));replaced={int(i):s for i,s in p.get('replacements',{}).items()}
 assert not(removed&set(replaced)),(scope,'remove and replace conflict')
 for i in removed|set(replaced):
  assert i in original and i not in claimed,(scope,i,'conflicting scope')
  claimed[i]=scope
 removes|=removed;replacements.update(replaced)
 for a in p.get('additions',[]):
  e=E.fromstring(a['xml']);i=int(e.get('instanceId'));assert i==int(a['id']) and i not in original and all(int(x['id'])!=i for x in additions)
  a['scope']=scope;additions.append(a)
 operations.append(dict(scope=scope,removed=len(removed),replaced=len(replaced),added=len(p.get('additions',[]))))
for i in removes:
 mapping[i]=[int(a['id']) for a in additions if i in list(map(int,a.get('source_ids',[])))]
for e in list(ship.findall('part')):
 i=int(e.get('instanceId'))
 if i in removes or i in replacements:ship.remove(e)
for i,s in replacements.items():
 e=E.fromstring(s);assert int(e.get('instanceId'))==i;ship.insert(len(ship)-1,e)
for a in additions:ship.insert(len(ship)-1,E.fromstring(a['xml']))
groups=ship.find('partGroups');pruned=[]
for g in list(groups):
 ids=list(dict.fromkeys(j for text in g.get('ids').split(',') for j in mapping[int(text)]))
 if not ids:pruned.append(g.get('name'));groups.remove(g);continue
 oldprimary=int(g.get('primary'));primary=next(iter(mapping[oldprimary]),ids[0]);g.set('primary',str(primary));g.set('ids',','.join(map(str,ids)))
valid={int(e.get('instanceId')) for e in ship.findall('part')}
assigned={int(i) for g in groups for i in g.get('ids').split(',')}
for a in additions:
 if int(a['id']) not in assigned:
  g=next(g for g in groups if g.get('hotkey')=='8');g.set('ids',g.get('ids')+','+str(a['id']));assigned.add(int(a['id']))
assert assigned==valid and len(valid)<=1500
ship.set('description','V17 | matched original OBJ planes and slopes | merged clean exterior joins');ship.set('alwaysgeneratenewthumbnail','True')
E.indent(tree,space='  ');path=R/'outputs/HMS St Vincent V17 - Aligned Seamless Bridge No Mast.na';tree.write(path,encoding='utf-8',xml_declaration=True)
lookup={int(e.get('instanceId')):e for e in ship.findall('part')};newmeta={int(a['id']):a for a in additions};parts=[]
for i,e in lookup.items():
 p=copy.deepcopy(meta.get(i,newmeta.get(i,{})));p.pop('xml',None);p['instanceId']=i;p['id']=int(e.get('id'))
 if e.get('id')=='701':p.update(v=read701(e).tolist(),faces=F.tolist())
 parts.append(p)
summary=dict(file=str(path),sha256=sha(path),input_sha256=sha(D/'input.na'),parts=len(valid),input_parts=len(original),saved_parts=len(original)-len(valid),removed_ids=sorted(removes),replaced_ids=sorted(replacements),added_ids=sorted(newmeta),unchanged_original_parts=len(original)-len(removes)-len(replacements),operations=operations,pruned_empty_groups=pruned,game_runtime_test=False)
for name,data in [('summary',summary),('parts',parts),('mapping',mapping),('merged_patch',dict(remove_ids=sorted(removes),replacements=replacements,additions=additions))]:
 (D/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf-8')
print(json.dumps({k:v for k,v in summary.items() if k not in ['removed_ids','replaced_ids','added_ids']},ensure_ascii=False,indent=2))
