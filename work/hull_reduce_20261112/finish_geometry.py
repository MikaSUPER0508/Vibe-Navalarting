from pathlib import Path
import sys,copy,json,hashlib,collections,shutil,xml.etree.ElementTree as E
import numpy as np
sys.path.insert(0,str(Path(__file__).parents[1]/'tools'))
import native_io as N
D=Path(__file__).parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
source=D/'candidate.na';first=D/'first_candidate.na'
if not first.exists():shutil.copy2(source,first)
basehash=sha(first);proof=json.loads((D/'audit/independent_validation.json').read_text('utf-8'))
assert proof['passed'] and proof['candidate_sha256']==basehash
contains=json.loads((D/'audit/current_contained.json').read_text('utf-8'))
overlaps=json.loads((D/'audit/overlap_prisms.json').read_text('utf-8'))
assert contains['candidate_sha256']==overlaps['candidate_sha256']==basehash
root=E.parse(first);ship=root.find('ship');parts={int(e.get('instanceId')):e for e in ship.findall('part')}
member=collections.defaultdict(list)
for j,g in enumerate(ship.findall('./partGroups/group')):
 for i in g.get('ids','').split(','):
  if i:member[int(i)].append(j)
def content(n):return n.tag,tuple(sorted(n.attrib.items())),(n.text or '').strip(),tuple(content(c) for c in n)
def props(e):return (tuple(sorted((k,v) for k,v in e.attrib.items() if k!='instanceId')),tuple(content(c) for c in e if c.tag not in ['vertexData','position','rotation','scale']))
def planes(v):
 eq=[]
 for f in N.F:
  t=v[f];normal=np.cross(t[1]-t[0],t[2]-t[0]);length=np.linalg.norm(normal)
  if length>1e-10:
   n=normal/length;eq.append(np.r_[n,-np.dot(n,t[0])])
 return np.array(eq)
def inside(v,eq):return float(np.max(v@eq[:,:3].T+eq[:,3]))
mapping={};deleted=[];rewritten=[]
for p in contains['deletable']:
 i,j=p['remove'],p['retained_container'];a,b=parts[i],parts[j]
 assert props(a)==props(b) and member[i]==member[j]
 va,vb=N.read701(a),N.read701(b);eq=planes(vb)
 assert inside(vb,eq)<1e-7 and inside(va,eq)<1e-7
 ship.remove(a);mapping[i]=j;deleted.append(i)
for p in overlaps['items']:
 i,j=p['kept'],p['remove'];a,b=parts[i],parts[j]
 assert props(a)==props(b) and member[i]==member[j]
 va,vb=N.read701(a),N.read701(b);v=np.array(p['new_vertices']);c=np.round(v.mean(0),5);local=np.round(v-c,5)
 new=copy.deepcopy(a)
 new.find('vertexData').attrib={k+ax:N.fmt(local[t,q]) for t,k in enumerate(N.PRE) for q,ax in enumerate('xyz')}|{'sym':'None'}
 new.find('position').attrib={ax:N.fmt(c[q]) for q,ax in enumerate('xyz')}
 new.find('rotation').attrib={ax:'0' for ax in 'xyz'};new.find('scale').attrib={ax:'1' for ax in 'xyz'}
 actual=N.read701(new);eq=planes(actual)
 assert N.volume(actual)>0 and inside(actual,eq)<1e-7
 assert inside(va,eq)<1e-7 and inside(vb,eq)<1e-7
 # Same exact X/Z footprint, straight Y extrusion, overlapping Y intervals.
 def footprint(v):return sorted(set(map(tuple,np.round(v[:,[0,2]],5))))
 assert footprint(va)==footprint(vb)==footprint(actual)
 assert min(va[:,1].max(),vb[:,1].max())>=max(va[:,1].min(),vb[:,1].min())
 assert abs(actual[:,1].min()-min(va[:,1].min(),vb[:,1].min()))<1e-7
 assert abs(actual[:,1].max()-max(va[:,1].max(),vb[:,1].max()))<1e-7
 index=list(ship).index(a);ship.remove(a);ship.insert(index,new);ship.remove(b)
 mapping[j]=i;deleted.append(j);rewritten.append(i)
for g in ship.findall('./partGroups/group'):
 ids=list(dict.fromkeys(mapping.get(int(i),int(i)) for i in g.get('ids').split(',') if i))
 g.set('ids',','.join(map(str,ids)));g.set('primary',str(mapping.get(int(g.get('primary')),int(g.get('primary')))))
root.write(source,encoding='utf-8',xml_declaration=True)
out=dict(passed=True,base_sha256=basehash,sha256=sha(source),contained_removed=[p['remove'] for p in contains['deletable']],overlap_merges=[dict(kept=p['kept'],removed=p['remove']) for p in overlaps['items']],mapping=mapping,output_parts=len(ship.findall('part')),initial_parts=4804,saved=4804-len(ship.findall('part')),group_count=len(ship.findall('./partGroups/group')),game_runtime_test=False)
(D/'final_geometry.json').write_text(json.dumps(out,indent=2),'utf-8');print(json.dumps(out,indent=2))
