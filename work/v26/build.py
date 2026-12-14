exec(open('work/v26/info.py').read().split('for s in [A,B]')[0])
from native_io import F
import copy
tree=E.parse('work/v26/input.na');ship=tree.find('ship');base={int(e.get('instanceId')):e for e in ship.findall('part')}
groups=ship.find('partGroups');old={int(i):g.get('name') for g in groups for i in g.get('ids').split(',')}
D=json.load(open('work/v24/components.json'));comp={i:k for ids,dim,area,c,k in D for i in ids};used={};nid=60000
for e in list(ship.findall('part')):ship.remove(e)
def append(e,group,src):
 global nid
 q=copy.deepcopy(e);q.set('instanceId',str(nid));ship.insert(0,q);used[nid]=(group,src);nid+=1
# Keep full components at the transition, with the original installation coordinates.
for i,e in base.items():
 v=get(e);y=v[:,1].mean();k=comp.get(i)
 if old[i]=='Window details' or k in (4,18,429,644,1379,1365) or (v[:,1].min()>=23.89 and y<30.70) or old[i]=='Mast' and y>32.20:
  append(e,old[i],'V25')
for e in A.findall('part'):
 i=int(e.get('instanceId'));k=M.get(i,{}).get('category','')
 if e.get('id')!='701':continue
 v=get(e);y=v[:,1].mean()
 if i in base and old.get(i)=='Window details':continue
 if k=='bridge_director':continue
 if y>=23.89 and y<30.70:continue
 if y>=30.70 and k not in ('bridge_top_baffle_completion','bridge_top_platform_bulwark','bridge_top_platform_underplate','platform_floor','bridge_platform_trim','structure_shell'):continue
 g='Upper platform' if y>=23.89 else 'Upper bridge' if y>=20.13 else 'Middle bridge' if y>=14.9 else 'Lower deck' if y>=10.12 else 'Base'
 append(e,g,'compact')
def save(path):
 for g in list(groups):
  ids=[i for i,(name,src) in used.items() if name==g.get('name')]
  if not ids:groups.remove(g);continue
  g.set('ids',','.join(map(str,ids)));g.set('primary',str(ids[0]))
 tree.write(path,encoding='utf-8')
save('work/v26/assembly.na')
print(len(used),collections.Counter(src for name,src in used.values()))
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
from shapely.geometry import Polygon
from shapely import set_precision
from native_io import element,volume
def sides(w):
 for a,b in [([0,1,3,2],[4,5,7,6]),([0,1,5,4],[2,3,7,6]),([0,2,6,4],[1,3,7,5])]:
  qa=w[a];qb=w[b];edge=qb-qa
  if np.max(abs(edge-edge.mean(0)))>.000015:continue
  q=[]
  for a0 in qa:
   if all(np.linalg.norm(a0-z)>.00002 for z in q):q.append(a0)
  if len(q)<3:continue
  q=np.array(q);n=np.cross(q[1]-q[0],q[2]-q[0]);l=np.linalg.norm(n)
  if l<1e-8:continue
  n/=l
  if np.max(abs((q-q[0])@n))>.00002:continue
  if edge.mean(0)@n<0:n=-n
  yield q,n,edge.mean(0)
bins=collections.defaultdict(list);nodes={int(e.get('instanceId')):e for e in ship.findall('part')}
for i,e in nodes.items():
 if used[i][0]=='Window details':continue
 for q,n,edge in sides(get(e)):
  bins[(used[i][0],e.find('color').get('hex'),tuple(np.round(n,4)),round(float(q[0]@n),4),tuple(np.round(edge,4)))].append((i,q,n,edge))
merges=0
for rows in bins.values():
 if len(rows)<2:continue
 a0=rows[0][1];o=a0[0];u=a0[1]-o;u/=np.linalg.norm(u);basis=np.array([u,np.cross(rows[0][2],u)])
 cells=[]
 for i,q,n,edge in rows:
  if i not in used or max(abs((q-o)@n))>.00005:continue
  p=set_precision(Polygon((q-o)@basis.T),.00002)
  if p.is_valid and p.area>.00005:cells.append(([i],p))
 changed=True
 while changed:
  changed=False
  for t,(aa,p) in enumerate(cells):
   for j,(bb,r) in enumerate(cells[:t]):
    if p.distance(r)>.00001 or not p.touches(r):continue
    z=p.union(r).simplify(.00004)
    if z.geom_type!='Polygon' or z.interiors or len(z.exterior.coords)>5 or z.convex_hull.area-z.area>.000001:continue
    if abs(z.area-p.area-r.area)>.00005:continue
    cells.pop(t);cells[j]=(aa+bb,z);changed=True;break
   if changed:break
 for ids,z in cells:
  if len(ids)<2:continue
  q=np.array(z.exterior.coords[:-1])@basis+o;b=q+rows[0][3]
  if len(q)==3:q=np.r_[q,q[-1:]];b=np.r_[b,b[-1:]]
  i=ids[0];e=nodes[i]
  native=[q[0],q[1],b[0],b[1],q[3],q[2],b[3],b[2]]
  if abs(abs(volume(np.array(native)))-sum(abs(volume(get(nodes[j]))) for j in ids))>.0002:continue
  new=element(dict(v=native,label='Merged facade',color=e.find('color').get('hex')),nid);new.find('armor').attrib.update(e.find('armor').attrib)
  ship.insert(0,new);used[nid]=used[i];nid+=1
  for j in ids:ship.remove(nodes[j]);del used[j]
  merges+=len(ids)-1
out=Path('outputs/St_Vincent_V26_Compact.na');save(out)
rs=E.parse(out).find('ship');parts=rs.findall('part');ids={e.get('instanceId') for e in parts}
assert len(ids)==len(parts)<=1200 and all(set(g.get('ids').split(','))<=ids for g in rs.find('partGroups'))
print('final',len(ids),'merged',merges)
d=dict(source=np.load('work/v23/compare.npz')['source'],result=np.concatenate([get(e)[F] for e in parts]))
exec(Path('work/v23/render.py').read_text().replace("d=np.load('work/v23/compare.npz')","").replace('V23 NavalArt save','V26 NavalArt save').replace('outputs/St_Vincent_V23_comparison.png','work/v26/compare.png'))
