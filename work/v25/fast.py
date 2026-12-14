from pathlib import Path
exec(Path('work/v24/base.py').read_text().split('tree=E.parse')[0])
import json, math
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
from shapely.geometry import Polygon,MultiPoint
from shapely.ops import unary_union
from shapely import set_precision,constrained_delaunay_triangles
from native_io import F
tree=E.parse('work/v25/input.na');ship=tree.find('ship');P={int(e.get('instanceId')):e for e in ship.findall('part')};W={i:get(e) for i,e in P.items()}
G={g:list(map(int,g.get('ids').split(','))) for g in ship.find('partGroups')};membership={i:tuple(g.get('hotkey') for g,L in G.items() if i in L) for i in P}
data=json.load(open('work/v24/components.json'));ref={int(e.get('instanceId')):e for e in E.parse('outputs/St_Vincent_V23_OBJ.na').findall('./ship/part')};meta={};deleted=set();prisms=0;facades=0;nid=40000;mapping={}
for ids,dim,area,c,k in data:
 for i in ids:meta[i]=k
 # Keep actual structural panels, including low-area sheets and triangular knee plates.
 live=set(ids)&P.keys()
 if not live:continue
 slender=area/(max(dim)**2+.000001)
 is_sheet=False
 if 4<=len(ids)<=20:
  points=np.vstack([read701(ref[i])[[0,1,4,5]] for i in ids]);ev=np.linalg.svd(points-points.mean(0),compute_uv=False)
  is_sheet=ev[1]>.23*ev[0] and ev[2]<.16*ev[1] and max(dim)>.7 and area>.65
 if ((area<=2.4 and not is_sheet) or (slender<.10 and max(dim)>1.2 and area<9)) and all(P[i].find('color').get('hex')=='89949B' for i in live):
  deleted.update(live)
for i in deleted:ship.remove(P[i]);mapping[i]=[]
def save(path):
 for g,L in G.items():
  ids=list(dict.fromkeys(j for i in L for j in mapping.get(i,[i])))
  g.set('ids',','.join(map(str,ids)));g.set('primary',str(ids[0]))
 tree.write(path,encoding='utf-8')
save('work/v25/details.na')
alive=set(P)-deleted
def normal(q):
 n=np.cross(q[1]-q[0],q[2]-q[0]);return n/max(np.linalg.norm(n),1e-20)
def quad(i):
 w=W[i];a=w[[0,1,5,4]]; keep=[a[0]]
 for v in a[1:]:
  if min(np.linalg.norm(v-x) for x in keep)>.00002:keep.append(v)
 return np.array(keep)
Q={i:quad(i) for i in alive if i>=10000 and np.max(np.linalg.norm(W[i][[0,1,5,4]]-W[i][[2,3,7,6]],axis=1))<.003}
def emit(q,b,i):
 global nid
 if len(q)==3:q=np.r_[q,q[-1:]];b=np.r_[b,b[-1:]]
 e=element(dict(v=[q[0],q[1],b[0],b[1],q[3],q[2],b[3],b[2]],label='panel',color=P[i].find('color').get('hex')),nid)
 e.find('color').attrib.update(P[i].find('color').attrib);e.find('armor').attrib.update(P[i].find('armor').attrib)
 ship.insert(0,e);nid+=1;return nid-1
def replace(ids,new):
 for i in ids:ship.remove(P[i]);alive.remove(i);mapping[i]=new
# Find opposed matching panel faces, including tapered faces; require original sidewall coverage.
for ids,dim,area,c,k in data:
 L=[i for i in ids if i in Q and i in alive]
 if len(L)<2:continue
 centers=np.array([Q[h].mean(0) for h in L]); norms=np.array([normal(Q[h]) for h in L]); coords=np.array([np.r_[Q[h],Q[h][-1:]] if len(Q[h])==3 else Q[h] for h in L]); lens=np.array([len(Q[h]) for h in L])
 for ai,i in enumerate(L):
  if i not in alive:continue
  a=Q[i];n=normal(a)
  if len(a)<3:continue
  eligible=np.where((np.arange(len(L))>ai)&(lens==len(a))&(abs(norms@n)>.995)&(np.linalg.norm(centers-centers[ai],axis=1)<1.6))[0]
  for jj in eligible:
   j=L[jj]
   if j not in alive or len(Q[j])!=len(a):continue
   b=Q[j];cen=b.mean(0)-a.mean(0);th=abs(cen@n)
   if th<.002 or th>.8 or abs(normal(b)@n)<.995:continue
   diff=np.linalg.norm((a-a.mean(0))[:,None]-(b-b.mean(0))[None,:],axis=2);ix=diff.argmin(1)
   if len(set(ix))!=len(a) or diff.min(1).max()>.035:continue
   b=b[ix];sides=[];valid=True
   for t in range(len(a)):
    k2=(t+1)%len(a);side=np.array([a[t],a[k2],b[k2],b[t]])
    nn=normal(side);u=a[k2]-a[t];u=u/np.linalg.norm(u);basis=np.array([u,np.cross(nn,u)]);sp=Polygon((side-side[0])@basis.T)
    if not sp.is_valid or sp.area<1e-7:valid=False;break
    candidates=[h for h in [L[ix] for ix in np.where(np.max(np.abs((coords-side[0])@nn),axis=1)<.00008)[0]] if h in alive and h not in [i,j] and all(sp.buffer(.00008).covers(MultiPoint((Q[h]-side[0])@basis.T)) for _ in [0])]
    if not candidates or abs(unary_union([Polygon((Q[h]-side[0])@basis.T) for h in candidates]).area-sp.area)>max(.000025,sp.area*.001):valid=False;break
    sides+=candidates
   if valid:
    ident=emit(a,b,i);replace(set([i,j]+sides),[ident]);prisms+=1;break
bins=collections.defaultdict(list)
for i,q in Q.items():
 if i not in alive or len(q)<3:continue
 n=normal(q);n=n if n[np.argmax(abs(n))]>0 else -n
 bins[(tuple(np.round(n,3)),round(float(q.mean(0)@n),2),P[i].find('color').get('hex'),membership[i])].append(i)
for L in bins.values():
 if len(L)<2:continue
 a=Q[L[0]];n=normal(a);o=a[0];u=a[1]-o;u/=np.linalg.norm(u);basis=np.array([u,np.cross(n,u)])
 polys={i:set_precision(Polygon((Q[i]-o)@basis.T),.00005) for i in L if max(abs((Q[i]-o)@n))<.001}
 union=unary_union(list(polys.values()))
 for geom in getattr(union,'geoms',[union]):
  ids=[i for i,p in polys.items() if not p.is_empty and geom.covers(p.representative_point()) and i in alive]
  if len(ids)<2:continue
  simple=geom.simplify(.002,preserve_topology=True)
  if simple.geom_type!='Polygon' or not simple.is_valid:continue
  def valid(p):return p.geom_type=='Polygon' and not p.interiors and len(p.exterior.coords)<=5 and p.convex_hull.area-p.area<1e-9
  cells=[simple] if valid(simple) else list(constrained_delaunay_triangles(simple).geoms)
  while len(cells)>1:
   best=None
   for j,p in enumerate(cells):
    for k,r in enumerate(cells[:j]):
     if not p.touches(r):continue
     z=p.union(r).simplify(.00002)
     if valid(z) and (best is None or z.area>best[0]):best=z.area,j,k,z
   if not best:break
   _,j,k,z=best;cells[k]=z;cells.pop(j)
  if len(cells)>=len(ids) or geom.symmetric_difference(unary_union(cells)).area>max(.00005,geom.area*.0004):continue
  if any(p.area<.000002 for p in cells):continue
  new=[]
  for cell in cells:
   q=np.array(cell.exterior.coords[:-1])@basis+o;new.append(emit(q,q-n*.002,ids[0]))
  replace(ids,new);facades+=len(ids)-len(new)
out=Path('outputs/St_Vincent_V25_Lite.na');save(out)
s=E.parse(out).find('ship');I=[int(e.get('instanceId')) for e in s.findall('part')];assert len(I)==len(set(I)) and all(set(map(int,g.get('ids').split(',')))<=set(I) for g in s.find('partGroups'))
print(len(P),len(deleted),prisms,facades,len(I))

