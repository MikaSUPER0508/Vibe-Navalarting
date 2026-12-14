from base import *
import json,itertools
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
from shapely.geometry import Polygon,box
from shapely.ops import unary_union
from shapely import set_precision,constrained_delaunay_triangles
from shapely.affinity import rotate
data=json.load(open('work/v24/components.json'))
removed=set()
for ids,dim,area,c,k in data:
 if max(dim)<=.50 and area<=.30 and not any(p[i].find('color').get('hex')!='89949B' for i in ids if i in p):
  removed.update(i for i in ids if i in p)
for i in removed:s.remove(p[i])
groups=s.find('partGroups');original={g: list(map(int,g.get('ids').split(','))) for g in groups}
def update():
 for g,L in original.items():
  L=list(dict.fromkeys(j for i in L if i not in removed for j in replacements.get(i,[i])))
  g.set('ids',','.join(map(str,L)))
  if int(g.get('primary')) not in L:g.set('primary',str(L[0]))
replacements={};update()
tree.write('work/v24/details_checkpoint.na',encoding='utf-8')
src={};exec(Path('work/v23/build.py').read_text().split("base=Path(")[0],src)
qmap={};seen=set();nid=10000
for f in src['faces']:
 if f in seen:continue
 if f in src['pairs']:j,q=src['pairs'][f];seen.add(j)
 else:q=src['tr'][f]
 qmap[nid]=(q,src['norm'][f]);nid+=1
bins=collections.defaultdict(list)
for i in p.keys()-removed:
 if i not in qmap:continue
 q,n=qmap[i];e=p[i]
 props=(tuple(sorted(e.find('color').attrib.items())),e.find('armor').get('value'),tuple(g.get('hotkey') for g,L in original.items() if i in L))
 bins[(tuple(np.round(n,4)),round(float(n@q[0]),4),props)].append(i)
def quad(poly):
 return poly.geom_type=='Polygon' and not poly.interiors and 3<=len(poly.exterior.coords)-1<=4 and poly.convex_hull.area-poly.area<1e-10
def partition(poly):
 if quad(poly):return [poly]
 cells=list(constrained_delaunay_triangles(poly).geoms)
 while len(cells)>1:
  options=[]
  for j,a in enumerate(cells):
   for k,b in enumerate(cells[:j]):
    if not a.touches(b):continue
    u=a.union(b).simplify(.000001)
    if quad(u):options.append((u.area,j,k,u))
  if not options:break
  _,j,k,u=max(options,key=lambda t:t[0]);cells[k]=u;cells.pop(j)
 return cells
def rectangular_strips(poly):
 ring=np.array(poly.exterior.coords);d=np.diff(ring,axis=0);long=d[np.linalg.norm(d,axis=1).argmax()];angle=np.degrees(np.arctan2(long[1],long[0]))
 best=None
 for ang in [angle,angle+90]:
  a=rotate(poly,-ang,origin=(0,0));xx=[]
  for rr in [a.exterior,*a.interiors]:
   vv=np.array(rr.coords);dd=np.abs(np.diff(vv,axis=0))
   if np.any(dd.min(1)>.00003):break
   xx.extend(vv[:,0])
  else:
   steps=[]
   for x in sorted(xx):
    if not steps or x-steps[-1]>.00002:steps.append(x)
   low,high=a.bounds[1],a.bounds[3];tiles=[]
   for l,r in zip(steps,steps[1:]):
    c=a.intersection(box(l,low-1,r,high+1))
    for z in getattr(c,'geoms',[c]):
     if z.geom_type=='Polygon' and z.area>1e-8:tiles.append(rotate(box(*z.bounds),ang,origin=(0,0)))
   if tiles and (best is None or len(tiles)<len(best)) and unary_union(tiles).symmetric_difference(poly).area<.000025:best=tiles
 return best
countrect=0;newcount=0;oldcount=0;maxgap=0;areaerr=0;maxreaderr=0;gid=30000
for L in bins.values():
 if len(L)<2:continue
 q,n=qmap[L[0]];o=q[0];u=q[1]-o;u=u/np.linalg.norm(u);w=np.cross(n,u);basis=np.array([u,w])
 if max(np.abs((qmap[i][0]-o)@n).max() for i in L)>.000025:continue
 polys={i:set_precision(Polygon((qmap[i][0]-o)@basis.T),1e-7) for i in L}
 region=unary_union(list(polys.values()))
 for geom in getattr(region,'geoms',[region]):
  ids=[i for i,poly in polys.items() if geom.covers(poly.representative_point())]
  if len(ids)<2:continue
  raw=unary_union([polys[i] for i in ids]);geom=geom.simplify(.000002)
  if geom.geom_type!='Polygon' or not geom.is_valid:continue
  tiles=rectangular_strips(geom)
  if tiles is None or len(tiles)>=len(ids):tiles=partition(geom)
  if len(tiles)>=len(ids):continue
  diff=raw.symmetric_difference(unary_union(tiles)).area
  if diff>.00003 or any(not quad(z) for z in tiles):continue
  made=[];exact={};rct=0
  for z in tiles:
   xy=np.array(z.exterior.coords[:-1]);q=xy@basis+o
   if len(q)==4 and z.minimum_rotated_rectangle.symmetric_difference(z).area<.000015:rct+=1
   if len(q)==3:q=np.r_[q,q[-1:]]
   b=q-n*.002
   try:e=element(dict(v=[q[0],q[1],b[0],b[1],q[3],q[2],b[3],b[2]],label='plane',color=p[ids[0]].find('color').get('hex')),gid)
   except AssertionError:break
   e.find('armor').attrib.update(p[ids[0]].find('armor').attrib);e.find('color').attrib.update(p[ids[0]].find('color').attrib)
   exact[gid]=q;gid+=1;made.append(e)
  if len(made)!=len(tiles):continue
  for i in ids:s.remove(p[i]);replacements[i]=[]
  replacements[ids[0]]=list(exact);countrect+=rct;oldcount+=len(ids);newcount+=len(made);areaerr+=diff
  for e in made:
   s.insert(0,e);vv=read701(e);qq=exact[int(e.get('instanceId'))]
   maxreaderr=max(maxreaderr,np.linalg.norm(vv[None,:]-qq[:,None],axis=2).min(1).max())
update();out=Path('outputs/St_Vincent_V24_Optimized.na');tree.write(out,encoding='utf-8')
rs=E.parse(out).find('ship');ids=[int(e.get('instanceId')) for e in rs.findall('part')]
assert len(ids)==len(set(ids))==len(p)-len(removed)-oldcount+newcount
assert all(set(map(int,g.get('ids').split(',')))<=set(ids) for g in rs.find('partGroups'))
print('final,removed,old,new,rect,areaerr,maxreaderr',len(ids),len(removed),oldcount,newcount,countrect,areaerr,maxreaderr)
# Fold a closed 3/4-sided OBJ prism (often six separately plated faces) into a single editable native solid.
finaltree=E.parse(out);rs=finaltree.find('ship');start_count=len(ids);alive={int(e.get('instanceId')):e for e in rs.findall('part')};solidmap={};solidcount=0;folded=0
for seq,dim,area,c,k in data:
 if len(seq)<4 or not all(i in alive for i in seq):continue
 if len({tuple(alive[i].find('color').attrib.items()) for i in seq})!=1:continue
 pts=np.unique(np.round(np.concatenate([qmap[i][0] for i in seq]),6),axis=0)
 if len(pts) not in (6,8):continue
 built=None
 for i in seq:
  q,n=qmap[i];dist=pts@n;h=dist.max()-dist.min()
  if h<.001:continue
  a=pts[abs(dist-dist.min())<.00001];b=pts[abs(dist-dist.max())<.00001]
  if len(a)!=len(b) or len(a)*2!=len(pts):continue
  u=q[1]-q[0];u/=np.linalg.norm(u);w=np.cross(n,u);mid=a.mean(0);a=a[np.argsort(np.arctan2((a-mid)@w,(a-mid)@u))]
  closest=np.linalg.norm((a-a.mean(0))[:,None]-(b-b.mean(0))[None,:],axis=2);idx=closest.argmin(1)
  if len(set(idx))!=len(a) or closest.min(1).max()>.00002:continue
  b=b[idx]
  if len(a)==3:a=np.r_[a,a[-1:]];b=np.r_[b,b[-1:]]
  try:e=element(dict(v=[a[0],a[1],b[0],b[1],a[3],a[2],b[3],b[2]],label='prism',color=alive[i].find('color').get('hex')),gid)
  except AssertionError:continue
  from native_io import F
  triangles=read701(e)[F];surf=.5*np.linalg.norm(np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]),axis=1).sum()
  if abs(surf-area)>.00004:continue
  built=e;break
 if built is None:continue
 for i in seq:rs.remove(alive[i]);solidmap[i]=gid
 rs.insert(0,built);gid+=1;solidcount+=1;folded+=len(seq)
for g in rs.find('partGroups'):
 a=list(dict.fromkeys(solidmap.get(int(i),int(i)) for i in g.get('ids').split(',')))
 g.set('ids',','.join(map(str,a)));g.set('primary',str(solidmap.get(int(g.get('primary')),int(g.get('primary')))))
finaltree.write(out,encoding='utf-8')
rs=E.parse(out).find('ship');ids=[int(e.get('instanceId')) for e in rs.findall('part')]
assert len(ids)==len(set(ids))==start_count-folded+solidcount and all(set(map(int,g.get('ids').split(',')))<=set(ids) for g in rs.find('partGroups'))
print('solid,count_before,count_final',solidcount,folded,len(ids))

# Fit six-faced blocks to tapered closed components as well as constant-section prisms.
# Require both mesh closure and agreement of every original facet with an output boundary plane.
from native_io import F
alive={int(e.get('instanceId')):e for e in rs.findall('part')};extra={};converted=0;was=0
for seq,dim,area,c,k in data:
 if len(seq)<4 or not all(i in alive and i in qmap for i in seq):continue
 if len({tuple(alive[i].find('color').attrib.items()) for i in seq})!=1:continue
 qs=[qmap[i][0] for i in seq];pts=np.unique(np.round(np.concatenate(qs),5),axis=0)
 if len(pts)!=8:continue
 edges=collections.Counter(tuple(sorted([tuple(a),tuple(b)])) for q in qs for a,b in zip(np.round(q,5),np.roll(np.round(q,5),-1,axis=0)))
 if set(edges.values())!={2}:continue
 normals=[];caps=[]
 for q in qs:
  n=np.cross(q[1]-q[0],q[2]-q[0]);n/=np.linalg.norm(n)
  on=abs((pts-q[0])@n)<.000035
  if sum(on)!=4:continue
  poly=pts[on];u=q[1]-q[0];u/=np.linalg.norm(u);v0=np.cross(n,u);delta=poly-poly.mean(0)
  ordered=poly[np.argsort(np.arctan2(delta@v0,delta@u))]
  if not any(np.array_equal(on,a) for a,b in caps):caps.append((on,ordered))
 win=None
 for (x,a),(y,b) in itertools.combinations(caps,2):
  if np.any(x&y):continue
  for bb in (b,b[::-1]):
   for j in range(4):
    z=np.roll(bb,j,axis=0);native=np.array([a[0],a[1],z[0],z[1],a[3],a[2],z[3],z[2]])
    ts=native[F];nn=np.cross(ts[:,1]-ts[:,0],ts[:,2]-ts[:,0]);ar=np.linalg.norm(nn,axis=1)
    if min(ar)<1e-10 or abs(ar.sum()/2-area)>.0001:continue
    nn/=ar[:,None]
    if any(min(np.max(abs((q-t0[0])@n0)) for t0,n0 in zip(ts,nn))>.000035 for q in qs):continue
    if any(min(np.min((pts-t0[0])@n0)*-1,np.max((pts-t0[0])@n0))>.00005 for t0,n0 in zip(ts,nn)):continue
    win=native;break
   if win is not None:break
  if win is not None:break
 if win is None:continue
 e=element(dict(v=win,color=alive[seq[0]].find('color').get('hex'),label='tapered block'),gid);rs.insert(0,e)
 for i in seq:rs.remove(alive[i]);extra[i]=gid
 converted+=1;was+=len(seq);gid+=1
for g in rs.find('partGroups'):
 a=list(dict.fromkeys(extra.get(int(i),int(i)) for i in g.get('ids').split(',')))
 g.set('ids',','.join(map(str,a)));g.set('primary',str(extra.get(int(g.get('primary')),int(g.get('primary')))))
ft=E.parse(out);ft.getroot().remove(ft.find('ship'));ft.getroot().append(rs);ft.write(out,encoding='utf-8')
s=E.parse(out).find('ship');ids=[int(e.get('instanceId')) for e in s.findall('part')]
assert len(ids)==len(set(ids)) and all(set(map(int,g.get('ids').split(',')))<=set(ids) for g in s.find('partGroups'))
print('tapered,was,final',converted,was,len(ids))
