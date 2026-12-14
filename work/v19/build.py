from pathlib import Path
import sys,json,collections,itertools,xml.etree.ElementTree as ET
import numpy as np
sys.path.insert(0,'work/tools')
from native_io import read701,element,volume
out=Path('outputs/St_Vincent_V19_Bridge.na')
tree=ET.parse(next(Path('outputs').glob('*V18*.na')))
ship=tree.find('ship')
old=ET.parse(next(Path('outputs').glob('*V17*.na'))).find('ship')
parts={int(e.get('instanceId')):e for e in ship.findall('part')}
meta=json.load(open('work/seams_v17/parts.json',encoding='utf8'))
src=np.array([list(map(float,l.split()[1:4])) for l in open('work/group8_v15/reference.obj',encoding='utf-8-sig') if l.startswith('v ')])+[0,-5.808002,.7892512]
def key(v):return tuple(np.round(v,4))
panels=collections.defaultdict(list)
inner=collections.defaultdict(list)
exact={}
for p in meta:
 if p['category']!='v17_source_deflector_facet':continue
 i=p['instanceId']; verts=np.unique(np.round(read701(parts[i]),5),axis=0)
 matched=[]
 for v in verts:
  d=np.linalg.norm(src-v,axis=1); k=d.argmin()
  if d[k]<.0001:
   matched.append(v);exact[key(v)]=src[k]
 assert len(matched)==3,(i,matched,verts)
 for v in matched:
  candidates=[w for w in verts if key(w) not in [key(u) for u in matched]]
  inner[key(v)].append(min(candidates,key=lambda w:np.linalg.norm(v-w)))
 panels[p['label'].split()[-2]].append((i,[key(v) for v in matched]))
# Pair complete end edges only; keep intentional openings between panels.
edges=[]
for pair in panels.values():
 ks=set(pair[0][1]+pair[1][1])
 for k in sorted(ks,key=lambda k:k[1])[:2]:
  h=min(sorted(ks,key=lambda k:k[1])[2:],key=lambda q:np.linalg.norm(exact[q]-exact[k]))
  edges.append((k,h))
welds=[]
for (a,b),(c,d) in itertools.combinations(edges,2):
 gap=max(np.linalg.norm(exact[a]-exact[c]),np.linalg.norm(exact[b]-exact[d]))
 if gap<.04:
  for k,h in [(a,c),(b,d)]:
   center=(exact[k]+exact[h])/2
   offset=(np.mean(inner[k],axis=0)-exact[k]+np.mean(inner[h],axis=0)-exact[h])/2
   exact[k]=exact[h]=center
   inner[k]=inner[h]=[center+offset]
   welds.append((k,h,gap))
removed={}
for pair in panels.values():
 (i,a),(j,b)=pair
 common=set(a)&set(b); assert len(common)==2
 # Native quad diagonal connects corners 1 and 2.
 corners=[next(iter(set(a)-common)),*sorted(common),next(iter(set(b)-common))]
 v=np.array([exact[k] for k in corners]+[np.mean(inner[k],axis=0) for k in corners])
 # Native opposite face 4..7 corresponds to outer face 0..3.
 q=element(dict(v=v,label='OBJ deflector',color=parts[i].find('color').get('hex')),i)
 for tag in ['color','armor']:
  q.find(tag).attrib.update(parts[i].find(tag).attrib)
 ship.remove(parts[i]);ship.insert(0,q);ship.remove(parts[j]);removed[j]=i
rest=[p['instanceId'] for p in meta if 'major underfloor triangular' in p['label'] or 'underfloor V crossbeam' in p['label'] or 'longitudinal stiff' in p['label']]
rest=rest[:len(removed)+2]
for g in ship.find('partGroups'):
 og=next(h for h in old.find('partGroups') if h.get('hotkey')==g.get('hotkey'))
 ids=list(dict.fromkeys(removed.get(int(i),int(i)) for i in g.get('ids').split(',')))
 ids.extend(i for i in rest if str(i) in og.get('ids').split(','))
 g.set('ids',','.join(map(str,ids))); g.set('primary',str(removed.get(int(g.get('primary')),int(g.get('primary')))))
for i in rest:ship.insert(0,old.find(f"part[@instanceId='{i}']"))
tree.write(out,encoding='utf-8')
s=ET.parse(out).find('ship');ids=[e.get('instanceId') for e in s.findall('part')]
assert len(set(ids))==len(ids)<=1000
for g in s.find('partGroups'): assert set(g.get('ids').split(','))<=set(ids) and g.get('primary') in g.get('ids').split(',')
print(len(ids),len(rest),len(removed),len(exact))

for a,b,gap in welds:
 for pt in (exact[a],inner[a][0]):
  touching=sum(np.linalg.norm(read701(s.find(f"part[@instanceId='{pair[0][0]}']"))-pt,axis=1).min()<.00003 for pair in panels.values())
  assert touching==2,(a,b,touching)
print("welded edges",len(welds)//2,"max original offset",max(w[2] for w in welds))
