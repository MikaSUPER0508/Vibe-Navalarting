from pathlib import Path
exec(Path('work/v24/base.py').read_text().split('tree=E.parse')[0])
import json
A=E.parse('outputs/St_Vincent_V22_OBJ.na').find('ship');M={p['instanceId']:p for p in json.load(open('work/seams_v17/parts.json',encoding='utf8'))};comp={i:k for ids,dim,area,c,k in json.load(open('work/v24/components.json')) for i in ids}
from native_io import F,element
from pathlib import Path
import copy
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
from shapely.geometry import Polygon,MultiPoint
from shapely.ops import unary_union
from shapely import constrained_delaunay_triangles
tree=E.parse('work/v28/facades.na');s=tree.find('ship');base={int(e.get('instanceId')):e for e in s.findall('part')};gg=s.find('partGroups');group={int(i):g.get('name') for g in gg for i in g.get('ids').split(',')}
for e in list(base.values()):s.remove(e)
members=collections.defaultdict(list);nid=60000
def add(e,name):
 global nid
 e=copy.deepcopy(e);e.set('instanceId',str(nid));s.insert(0,e);members[name].append(nid);nid+=1;return e
def zone(y):return 'Base' if y<10.12 else 'Lower deck' if y<14.9 else 'Middle bridge' if y<20.13 else 'Upper bridge' if y<23.89 else 'Upper platform'
def part(v,name):
 return add(element(dict(v=v,color='89949B',label=name),nid),name)
def slab(a,b,name):
 if len(a)==3:a=np.r_[a,a[-1:]];b=np.r_[b,b[-1:]]
 return part([a[0],a[1],b[0],b[1],a[3],a[2],b[3],b[2]],name)
def cells(p):
 result=[]
 for g in getattr(p,'geoms',[p]):
  if g.area<1e-8:continue
  cs=list(constrained_delaunay_triangles(g.simplify(.00005)).geoms)
  while True:
   choice=None
   for j,z in enumerate(cs):
    for k,w in enumerate(cs[:j]):
     if not w.touches(z):continue
     u=w.union(z).simplify(.00005)
     if u.geom_type=='Polygon' and not u.interiors and len(u.exterior.coords)<=5 and u.convex_hull.area-u.area<1e-7 and (choice is None or u.area>choice[0]):choice=(u.area,j,k,u)
   if choice is None:break
   _,j,k,z=choice;cs.pop(j);cs[k]=z
  result.extend(cs)
 return result
def tile(p,y0,y1,name):
 for c in cells(p):
  if c.area<.000005:continue
  coords=np.array(c.exterior.coords[:-1]);top=np.c_[coords[:,0],np.full(len(coords),y1),coords[:,1]];slab(top,top-[0,y1-y0,0],name)
def save(path):
 for g in gg:
  ids=members[g.get('name')];assert ids;g.set('ids',','.join(map(str,ids)));g.set('primary',str(ids[0]))
 tree.write(path,encoding='utf-8')
for i,e in base.items():
 v=get(e);y=v[:,1].mean();k=comp.get(i)
 bottom=v[:,1].min()<9.75 and v[:,1].max()<18
 # Preserve the complete source masthead and the curved lower gallery shell.
 detailed_top=y>=30.70
 detailed_lower=(10.14<=y<14.9 and v[:,1].min()>10.28 and v[:,2].mean()>4)
 aft=(14.9<=y<22.30 and v[:,2].max()<-4.40 and v[:,2].min()>-8.35)
 if bottom or detailed_top or detailed_lower or aft or group[i]=='Window details' or k in (4,18,429,644,1379,1365,1821) or (v[:,1].min()>=23.89 and y<30.70) or group[i]=='Mast' and y>32.20:
  add(e,group[i])
deflector={};roof={};rear={};roof_deck=[];rear_deck=[];lower_floor=[];lower_walls=[];panel_ids=[]
for e in A.findall('part'):
 i=int(e.get('instanceId'));k=M.get(i,{}).get('category','')
 if e.get('id')!='701':continue
 v=get(e);y=v[:,1].mean()
 if group.get(i)=='Window details' or k in ('bridge_director','solid_building','v17_lower_whole_base') or 4000<=i<4069:continue
 if y>=23.89:continue
 if 10.14<=y<14.9 and v[:,1].min()>10.28 and v[:,2].mean()>4:continue
 if 14.9<=y<22.30 and v[:,2].max()<-4.40 and v[:,2].min()>-8.35:continue
 if y>=30.70 and k not in ('bridge_top_baffle_completion','bridge_top_platform_bulwark','bridge_top_platform_underplate','platform_floor','bridge_platform_trim','structure_shell'):continue
 if 6000<=i<6011:
  lower_floor.append(MultiPoint(v[:,[0,2]]).convex_hull);continue
 if (174<=i<=183 or k=='v15_obj_full_return_wall'):
  v[v[:,1]<10.19,1]=10.102
  part(v,'Lower deck');lower_walls.append(MultiPoint(v[:,[0,2]]).convex_hull);continue
 if 750<=i<=762:roof[i]=v;continue
 if 54<=i<=58:rear_deck.append(MultiPoint(v[:,[0,2]]).convex_hull);continue
 if 59<=i<=67:rear[i]=v;continue
 if k=='v17_highest_shared_ring_platform':roof_deck.append(MultiPoint(v[:,[0,2]]).convex_hull);continue
 if k in ('v17_source_deflector_facet','v17_open_uppermost_deflector','bridge_sill_outer_panel'):deflector[i]=v;continue
 add(e,zone(y))
# Shared outline for solid roof wall and deck. Terminate deck on inside surface; outer face extends to underside.
tile(unary_union(lower_floor).difference(unary_union(lower_walls)),10.102,10.176,'Lower deck')
for i in range(750,762):
 a=roof[i];b=roof[i+1]
 for l,r in [(1,0),(3,2),(5,4),(7,6)]:
  a[l]=b[r]=(a[l]+b[r])/2
for v in roof.values():
 v[4:,1]=22.255;part(v,'Upper bridge')
inner=[roof[750][2,[0,2]]]+[v[3,[0,2]] for v in roof.values()]
tile(unary_union(roof_deck).intersection(Polygon(inner)),22.255,22.335,'Upper bridge')
# Trim the aft balcony floor exactly to the inside of its bulwark. Extend outer wall to common underside.
floor=unary_union(rear_deck);foot=[]
for v in rear.values():
 v[v[:,1]<20.5,1]=20.042;part(v,'Middle bridge');foot.append(MultiPoint(v[:,[0,2]]).convex_hull)
tile(floor.difference(unary_union(foot)),20.042,20.151,'Middle bridge')
# Extract outer faces; join triangular pairs into planar four-corner spans.
faces=[]
for i,v in deflector.items():
 q=v[[0,1,3,2]] if M[i]["category"]=="v17_source_deflector_facet" else v[[0,1,5,4]];unique=[]
 for x in q:
  if all(np.linalg.norm(x-p)>.00001 for p in unique):unique.append(x)
 faces.append((i,np.array(unique)))
quads=[];pending=set(range(len(faces)))
while pending:
 ix=min(pending);pending.remove(ix);i,q=faces[ix]
 if len(q)==3:
  for j in sorted(pending):
   u=faces[j][1]
   if len(u)!=3:continue
   if np.sum(np.linalg.norm(q[:,None]-u[None,:],axis=2).min(1)<.002)!=2:continue
   pts=list(q)+[p for p in u if min(np.linalg.norm(q-p,axis=1))>.002]
   if len(pts)!=4:continue
   q=np.array(pts);pending.remove(j);break
 if len(q)==4:
  order=np.argsort(q[:,1]);a=q[order[:2]];b=q[order[2:]]
  if np.linalg.norm(b[0]-a[1])<np.linalg.norm(b[0]-a[0]):b=b[::-1]
  quads.append(np.array([a[0],a[1],b[1],b[0]]))
 else:slab(q,q-[np.sign(q[:,0].mean())*.025,0,0],zone(q[:,1].mean()))
# Weld both endpoints of adjoining segments; retain actual breaks in the OBJ gallery.
edges=[(j,l,r) for j in range(len(quads)) for l,r in [(0,3),(1,2)]]
welds=0
for t,(j,l,r) in enumerate(edges):
 for k,m,h in edges[:t]:
  if j!=k and max(np.linalg.norm(quads[j][l]-quads[k][m]),np.linalg.norm(quads[j][r]-quads[k][h]))<.045:
   quads[j][l]=quads[k][m]=(quads[j][l]+quads[k][m])/2;quads[j][r]=quads[k][h]=(quads[j][r]+quads[k][h])/2;welds+=1
# Two rectangles per span: inclined upper panel and a narrow lower strip in the same plane.
for q in quads:
 off=np.array([np.sign(q[:,0].mean())*.025,0,0]);m=q[0]+.23*(q[3]-q[0]);n=q[1]+.23*(q[2]-q[1])
 panel_ids.append(nid)
 for poly in [np.array([q[0],q[1],n,m]),np.array([m,n,q[2],q[3]])]:slab(poly,poly-off,zone(q[:,1].mean()))
out=Path('outputs/St_Vincent_V28_2000.na');save(out);print('parts',nid-60000,'welds',welds,'paired panels',len(quads))



# Verify actual written geometry, common panel edges, group integrity and window clearance.
rs=E.parse(out).find('ship');pieces={int(e.get('instanceId')):e for e in rs.findall('part')};ids=set(pieces)
assert len(ids)==len(rs.findall('part'))<=2000 and all(set(map(int,g.get('ids').split(',')))<=ids for g in rs.find('partGroups'))
gaps=[]
for pid in panel_ids:
 a=get(pieces[pid]);b=get(pieces[pid+1]);distance=np.linalg.norm(a[:,None]-b[None,:],axis=2).min(1)
 gaps.append(float(np.sort(distance)[3]))
assert max(gaps)<.000025
tris=np.concatenate([get(e)[F] for e in pieces.values()])
exec(Path('work/v26/verify.py').read_text().split('def hits(')[1].split('print([hits')[0].join(['def hits(','']))
clear=[hits(y,-.5) for y in (16.55,19.15,21.65)];print('clear',clear,'maxgap',max(gaps));assert clear==[0,0,0]
d=dict(source=np.load('work/v23/compare.npz')['source'],result=tris)
exec(Path('work/v23/render.py').read_text().replace("d=np.load('work/v23/compare.npz')","").replace('V23 NavalArt save','V28 NavalArt save').replace('outputs/St_Vincent_V23_comparison.png','work/v28/compare.png'))



