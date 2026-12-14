from inspect_upper import *
import copy,hashlib,math,statistics,itertools
from shapely import set_precision
from shapely.geometry import Polygon,Point,LineString,box
from shapely.ops import unary_union
from shapely.affinity import scale
from shapely.geometry.polygon import orient as ccw

base=D.parent/'input_V23.na'
if not base.exists():base=BASE
tree=E.parse(base); ship=tree.find('ship'); ps=pmap(ship); original=ps.copy(); before={i:copy.deepcopy(p) for i,p in ps.items()}; oldgroups={g:set(map(int,g.get('ids').strip(',').split(','))) for g in ship.findall('partGroups/group')};group=next(g for g in oldgroups if g.get('name')=='上层建筑');membership={g:ids.copy() for g,ids in oldgroups.items()};next_id=62000;roles=collections.defaultdict(list); removed=set(); recenters=[]; pairs=[]; seams=[];jobs=[]; circles=[];hatches=[]
stockmesh=np.load(D/'stock.npz');
def add(p,role,parents=(),id=None):
 global next_id
 i=next_id if id is None else id
 if id is None:next_id+=1
 p.set('instanceId',str(i)); ps[i]=p;roles[role].append(i)
 for g,ids in oldgroups.items():
  if any(a in ids for a in parents):membership[g].add(i)
 if not any(i in ids for ids in membership.values()):membership[group].add(i)
 return i
def drop(ids):
 for i in ids:
  if i in ps:del ps[i];removed.add(i)
  for mem in membership.values():mem.discard(i)
def setvec(p,tag,vec):p.find(tag).attrib={k:ng.fmt(q,7) for k,q in zip('xyz',vec)}
def match_mtl(p,src):
 for tag in ('color','armor'):p.find(tag).attrib=src.find(tag).attrib.copy()
 if src.get('ignorePhysics') is not None:p.set('ignorePhysics',src.get('ignorePhysics'))
 else:p.attrib.pop('ignorePhysics',None)
def make701(raw,src,role,parents=(),reuse=None):
 raw=np.asarray(raw,float);v=raw[orient(raw)];p=ng.make_vertex_hull(1,v,decimals=7);match_mtl(p,src);return add(p,role,parents,reuse)
def floor(q,lo,hi,src,role,parents=(),reuse=None):
 q=np.asarray(q,float);q=q[[0,1,3,2]];layer=lambda y:np.c_[q[:,0],np.full(4,y),q[:,1]]
 return make701(np.r_[layer(lo),layer(hi)],src,role,parents,reuse)
def stock(pid,point,angles,size,src,role,parents=()):
 p=E.Element('part',id=str(pid));[E.SubElement(p,tag) for tag in ['position','rotation','scale','color','armor']];match_mtl(p,src);setvec(p,'position',point);setvec(p,'rotation',angles);setvec(p,'scale',size);return add(p,role,parents)
def footprint(p):return MultiPoint(vert(p)[:,[0,2]]).convex_hull
def union(gs):return unary_union(list(gs)).buffer(.000017,join_style=2).buffer(-.000017,join_style=2).simplify(.000025)
def oldfoot(ids):return union(footprint(before[i]) for i in ids)
def polygons(region):return [p for p in getattr(region,'geoms',[region]) if p.geom_type=='Polygon' and p.area>1e-7]
def quads(region):
 out=[]
 for p in polygons(region):
  p=p.simplify(.0003);coords=list(p.exterior.coords)[:-1]
  if len(coords)==4 and not p.interiors and p.convex_hull.area-p.area<1e-7:out.append(coords);continue
  zs=sorted(set(round(z,6) for ring in [p.exterior,*p.interiors] for x,z in ring.coords))
  for z0,z1 in zip(zs,zs[1:]):
   if z1-z0<.000002:continue
   def spans(z):
    g=p.intersection(LineString([(-60,z),(60,z)]));return sorted((ln.bounds[0],ln.bounds[2]) for ln in getattr(g,'geoms',[g]) if ln.geom_type=='LineString' and ln.length>1e-10)
   # Interior samples preserve the branch on either side of a horizontal opening edge.
   eps=(z1-z0)*.05;a=spans(z0+eps);b=spans(z1-eps)
   if len(a)!=len(b):raise ValueError((p.wkt,z0,z1,a,b))
   for left,right in zip(a,b):
    aw,bw=np.asarray(left),np.asarray(right);delta=(bw-aw)*(.05/.9);xa,xb=aw-delta;xc,xd=bw+delta
    if (xb-xa+xd-xc)*(z1-z0)*.5<2e-7:continue
    if xb-xa<.0001:xa,xb=(xa+xb)/2-.00005,(xa+xb)/2+.00005
    if xd-xc<.0001:xc,xd=(xc+xd)/2-.00005,(xc+xd)/2+.00005
    out.append([(xa,z0),(xb,z0),(xd,z1),(xc,z1)])
 return out
def replace_floor(ids,region,lo,hi,role,template=None):
 src=before[ids[0]] if template is None else template; qs=quads(region);drop(ids)
 result=[floor(q,lo,hi,src,role,ids) for q in qs];return result

def ellipse(ids,role,cx,cz,rx,rz):
 old=oldfoot(ids); vv=np.concatenate([vert(before[i]) for i in ids]);lo,hi=vv[:,1].min(),vv[:,1].max();p=ng.make_round_hull(1,[cx,lo,cz],rx,[cx,hi,cz],rx,decimals=7);p.find('data').set('height',ng.fmt(2*rz,7));match_mtl(p,before[ids[0]]);drop(ids);new=add(p,role,ids);circles.append((ids,new,old.hausdorff_distance(footprint(p))));return new
for ids,center,rx,rz in [(list(range(11996,12005)),35.67975,1.45125,1.45125),(list(range(12005,12020)),26.178,3.0,4.5),(list(range(12356,12366)),26.17875,1.564,1.564),(list(range(12366,12376)),26.17875,1.564,1.564),(list(range(12449,12457)),-25.317,1.46,1.46),(list(range(12457,12466)),-32.3175,1.45125,1.45125)]:ellipse(ids,'圆形平台及椭圆塔座',0,center,rx,rz)
# The source upper wing has two circular lobes, partially merged into the adjoining inclined walls.
for side in (-1,1):
 ids=[i for i in range(12040,12076) if i in ps and np.sign(pos(ps[i])[0])==side];old=oldfoot(ids);cx=side*5.236;cz=26.177;rx=1.426;rz=1.425
 # Inspect footprint first. Asymmetric open noses are kept as native station geometry.
 err=old.symmetric_difference(scale(Point(cx,cz).buffer(1,quad_segs=6),xfact=rx,yfact=rz,origin=(cx,cz))).area/old.area
 if err<.16:ellipse(ids,'翼台圆座',cx,cz,rx,rz)
# Recenter sections whose two ends span the centre plane. Use each end's own beam so adjoining stations stay shared.
for i,p in list(ps.items()):
 if p.get('id')!='701' or i not in membership[group] and i!=41:continue
 x,y,z=pos(p)
 if not (18.6<z<56 or -72<z<-21) or y<7.65 or abs(x)>.7:continue
 v=vert(p);groups=collections.defaultdict(list)
 for j,row in enumerate(v):groups[tuple(np.round(row[[1,2]],5))].append(j)
 if len(groups)!=4 or any(len(js)!=2 for js in groups.values()):continue
 if not all(v[js,0].min()<0<v[js,0].max() for js in groups.values()):continue
 if all(abs(v[js,0].sum())<.0000001 for js in groups.values()) and x==0:continue
 for js in groups.values():
  a,b=sorted(js,key=lambda j:v[j,0]);w=(v[b,0]-v[a,0])/2;v[[a,b],0]=[-w,w]
 orig=copy.deepcopy(p);new=make701(v,p,'中轴对称分段',[i],i);recenters.append(i)
# A shared physical contour from the actual blue cabin and its base. Reuse cabin glass and exact its seating line.
blue=list(range(30091,30099));foot=oldfoot(blue+[30090]);s0=31.695;zmax=foot.bounds[3];v=vert(ps[12030]);seating_beam=foot.intersection(LineString([(-10,s0),(10,s0)])).bounds[2]
for js in [[j for j in range(8) if abs(v[j,2]-s0)<.0002]]:
 for j in js:v[j,0]=np.sign(v[j,0])*seating_beam
make701(v,ps[12030],'指挥室底缘',[12030],12030)
lowbase=foot.intersection(box(-10,s0,10,40));template=copy.deepcopy(before[12030]);lower_ids=replace_floor([12031,12032],lowbase,22.179,22.378,'蓝黑共边底座',template)
for i in blue:ps[i].find('color').set('hex','6B777B')
upperbase=list(range(12347,12350));topformer=oldfoot(upperbase);upper_ids=replace_floor([12355],topformer,27.778,30.177,'蓝黑共边塔面',before[12354]);
for i in upperbase:ps[i].find('color').set('hex','6B777B')
# Full mitered parapet, flared outer lip at the same heights as the original upper platform.
wall_old=list(range(12292,12334));deckids=list(range(12334,12350));deck=union(footprint(ps[i]) for i in deckids);edge=ccw(max(polygons(deck),key=lambda p:p.area),sign=1).simplify(.024);coords=np.asarray(edge.exterior.coords)[:-1];
# The prow at the cabin is shared by the deck and cabin itself, and the side enclosure ends flush with its exterior.
ends=[]
for k,(a,b) in enumerate(zip(coords,np.roll(coords,-1,axis=0))):
 if min(a[1],b[1])>=29.8095-.001:continue
 ends.append(k)
def offset_points(coords,w):
 ans=[]
 for i,p in enumerate(coords):
  va=p-coords[i-1];vb=coords[(i+1)%len(coords)]-p;va=va/np.linalg.norm(va);vb=vb/np.linalg.norm(vb);na=np.array([-va[1],va[0]]);nb=np.array([-vb[1],vb[0]]);vec=(na+nb)/max(.04,1+na@nb);ans.append(p+w*vec)
 return np.array(ans)
outer=offset_points(coords,-.006);inner=offset_points(coords,.065);topout=offset_points(coords,-.118);topin=offset_points(coords,-.056);drop(wall_old);ring={};
for k in ends:
 def section(j,y0,y1,ol,il,ou,iu):return [[ol[j,0],y0,ol[j,1]],[il[j,0],y0,il[j,1]],[ou[j,0],y1,ou[j,1]],[iu[j,0],y1,iu[j,1]]]
 k1=(k+1)%len(coords)
 for n,(yl,yh,ol,il,ou,iu) in enumerate([(27.579,29.054,outer,inner,outer,inner),(29.054,29.194,outer,inner,topout,topin)]):
  a,b=section(k,yl,yh,ol,il,ou,iu),section(k1,yl,yh,ol,il,ou,iu);ring[k,n]=make701(a+b,before[12292],'顶部平台闭合围板',wall_old)
  if (k-1,n) in ring:seams.append((ring[k-1,n],ring[k,n],a));
  if n:seams.append((ring[k,0],ring[k,1],a[:2]+b[:2]))
 if k1 in ends and k1==0:
  for n,args in enumerate([(27.579,29.054,outer,inner,outer,inner),(29.054,29.194,outer,inner,topout,topin)]):seams.append((ring[k,n],ring[0,n],section(0,*args)))
# Original solid triangular cantilevers are replaced by the perforated native support of matching length.
for i in list(range(30002,30014))+list(range(30182,30188)):
 if i not in ps:continue
 v=vert(ps[i]);lo,hi=v.min(0),v.max(0);length=hi[0]-lo[0];dep=hi[1]-lo[1];width=hi[2]-lo[2]
 if width>.2 or length<1 or dep<.3:continue
 sign=np.sign(v[:,0].mean());pid=972 if length<1.6 else 970 if length<3 else 969;m=stockmesh[str(pid)].reshape(-1,3);dims=np.ptp(m,axis=0);start=lo[0] if sign==1 else hi[0];point=[start,(hi[1]+lo[1])/2,(lo[2]+hi[2])/2];stock(pid,point,[0,90*sign,0],[width/dims[0],dep/dims[1],length/dims[2]],ps[i],'原版穿孔加强筋',[i]);drop([i])

# Stair exits are the first supported edge at the correct height in the live save. The 318 top step spans local z=-2.01..-1.646 at y=3.
# Two sides share the OBJ stair centres. The bridge-to-funnel route runs aft, toward the forward rim of the receiving deck.
flights=[]
for side in (-1,1):
 for pid,x,lo,hi,entry,exit_z in [(318,4.94,7.958,10.406,30.18,31.68),(318,4.94,10.406,12.806,27.18,28.68),(318,4.94,12.806,15.206,24.72,26.58),(318,1.613,15.206,18.334,20.77,19.10),(1245,0.38,17.275,18.369,33.34,34.2285)]:
  sign=np.sign(exit_z-entry);cx=side*x
  if lo==7.958:
   # Project the first tread feet onto the actual cambered deck top, using the authored 701 triangles.
   covers=[]
   for i,p in ps.items():
    if p.get('id')!='701' or abs(pos(p)[2]-entry)>12 or abs(pos(p)[1]-lo)>1:continue
    vs,fs=ng.mesh(p); hits=ng.ray_hits([cx,9.,entry],[0,-1,0],vs[fs]); covers.extend(9.-hits[(hits>.7)&(hits<1.3)])
   if covers:lo=max(covers)
  sz=abs(exit_z-entry)/(1.86 if pid==318 else .565);sy=(hi-lo)/(3 if pid==318 else 1.09025);sz=round(sz,7);base_z=entry if pid==318 else entry+sign*.225*sz;base_y=lo if pid==318 else lo+.0751763*sy
  num=stock(pid,[cx,base_y,base_z],[0,180 if sign>0 else 0,0],[.92,sy,sz],before[30002],'原版楼梯',[30002]);flights.append((num,pid,cx,lo,hi,entry,exit_z,int(sign)))
  if pid==1245:
   # A narrow landing takes the chord of the circular pedestal out to the flat nosing. Its far edge follows the native 24-sided cap.
   xa,xb=cx-.323,cx+.323;circle=footprint(ps[62000]);landing=box(xa,exit_z,xb,35.5).difference(circle)
   for q in quads(landing):floor(q,hi-.055,hi,before[11996],'圆台梯口接板',[11996])
  interior=box(cx-.36,min(entry-.13*sign,exit_z),cx+.36,max(entry-.13*sign,exit_z));hatches.append((num,lo,hi,interior))
# Use each actual substrate's external contour; the exposed wood border is 55–65 mm wide. The cut goes through planking and structural panels.
ys=[10.406,12.806,15.206,17.275,20.006,20.757,22.406,23.434,24.806,27.806]; wood_ids={i for i,p in ps.items() if p.get('id')=='701' and 30189<=i<=30598 and p.find('color').get('deckType')=='Wooden'}
woodsets=collections.defaultdict(list)
for i in sorted(wood_ids):
 hi=vert(ps[i])[:,1].max();woodsets[min(ys,key=lambda y:abs(y-hi))].append(i)
# Some forward V23 planks were deleted by the owner next to the yellow exemplar. Prefer the shared walking footprint when it is one per side.
for h,ids in sorted(woodsets.items()):
 vv=np.concatenate([vert(ps[i]) for i in ids]);lo=vv[:,1].min();hi=vv[:,1].max();x0,z0,x1,z1=oldfoot(ids).bounds
 if h==23.434:
  # Two elliptical wooden lids on the native circular wing bodies.
  for side in (-1,1):
   half=[i for i in ids if pos(before[i])[0]*side>0]
   ellipse(half,'翼台圆形木地板',side*5.236,26.177,1.367,1.366)
  jobs.append((h,len(ids),2,[x0,z0,x1,z1],round(2*np.pi*1.367*1.366,2)));continue
 potential=[]
 for i,p in ps.items():
  if p.get('id') not in ('701','0') or i in ids:continue
  c=pos(p)
  if not 17<c[2]<56 or c[1]<7 or c[1]>hi+.02:continue
  v=vert(p);top=v[:,1].max();bottom=v[:,1].min()
  if abs(top-lo)<.0051 and bottom<top-.032:
   pts=v[abs(v[:,1]-top)<.00002][:,[0,2]];poly=MultiPoint(pts).convex_hull
   if poly.area>.008:potential.append(poly)
 support=union(potential);old=oldfoot(ids)
 if not support.is_empty:
  target=[]
  for comp in polygons(support):
   ov=comp.intersection(old).area
   if ov<.02:continue
   # Keep real perimeter recesses. The receiver's enclosed cabin is spanned by continuous planks.
   comp=comp.simplify(.03,preserve_topology=True)
   target.append(comp.buffer(-.058,join_style=2))
  shape=union(target).simplify(.023,preserve_topology=True)
 else:shape=old.simplify(.025)
 if h in (12.806,20.006,20.757):
  # The paired galleries meet the enclosed centre cabin along their inner edges. A continuous plank may pass directly through its base.
  clipped=shape.intersection(box(.01,-90,50,90));bridge=[]
  for comp in polygons(clipped):
   for quad in quads(comp):
    vv=np.asarray(quad);zs=sorted(set(vv[:,1].round(6)))
    if len(zs)!=2:continue
    width=[vv[np.abs(vv[:,1]-z)<.000001,0].max() for z in zs]
    bridge.append(Polygon([[-width[0],zs[0]],[width[0],zs[0]],[width[1],zs[1]],[-width[1],zs[1]]]))
  if bridge:
   hidden=[];ytest=hi+.025
   for piece in ps.values():
    x_c,y_c,z_c=pos(piece)
    if piece.get('id') not in ('0','701') or not 17<z_c<50 or abs(y_c-ytest)>6:continue
    vs,fs=ng.mesh(piece)
    if not vs[:,1].min()<ytest<vs[:,1].max():continue
    tr=vs[fs];a=tr.reshape(-1,3);b=np.roll(tr,-1,axis=1).reshape(-1,3);cut=(a[:,1]<=ytest)!=(b[:,1]<=ytest);a,b=a[cut],b[cut]
    if len(a):
     xy=a+(b-a)*((ytest-a[:,1])/(b[:,1]-a[:,1]))[:,None];g=MultiPoint(xy[:,[0,2]]).convex_hull
     if g.area>.15:hidden.append(g)
   visible_and_hidden=union([*hidden,shape.buffer(.0601,join_style=2)]);shape=union(bridge).intersection(visible_and_hidden).simplify(.018)
   shape=union(Polygon(p.exterior,[r for r in p.interiors if Polygon(r).area>.025]) for p in polygons(shape))
 # A wood covering may extend beneath a closed cabin but must not protrude or cap an open hatch.
 if h==15.206:
  # Reserve the forward trapezoid for the owner's original single-piece example.
  shape=shape.intersection(box(-50,-80,50,39.66))
 for _,flight_lo,flight_hi,hole in hatches:
  if abs(h-flight_hi)<.06:shape=shape.difference(hole)
 affected_holes=[p for _,_,hh,p in hatches if abs(hh-h)<.06];shape=union(polygons(shape))
 # Discard micro-islands from overlapping native floor tolerances.
 shape=unary_union([p for p in polygons(shape) if p.area>.04]);q=quads(shape)
 oldnum=len(ids);new=replace_floor(ids,shape,lo,hi,'整跨木地板');jobs.append((h,oldnum,len(new),list(np.round(shape.bounds,3)),round(shape.area,2)))
# Center the ample trapezoidal example in place, with the same wood finish as the other bridge walkways.
v41=vert(ps[30024]);v41[:,1]=np.where(v41[:,1]>15.,15.206,15.178)
for z in np.unique(v41[:,2].round(5)):
 jj=np.where(abs(v41[:,2]-z)<.00001)[0];w=max(abs(v41[jj,0]))-.058;v41[jj,0]=np.sign(v41[jj,0])*w
make701(v41,before[30257],'黄色样件整块廊桥地板',[30024],41);membership[group].add(41)
# Hull and skin at the landing must be cut even if they were present before this pass.
for fi,lo,hi,hole in hatches:
 for i,p in list(ps.items()):
  if p.get('id')!='701' or i in (fl[0] for fl in flights):continue
  cen=pos(p);cx,cz=hole.centroid.x,hole.centroid.y
  if abs(cen[1]-hi)>1 or abs(cen[2]-cz)>14 or abs(cen[0]-cx)>12:continue
  v=vert(p);yl,yh=v[:,1].min(),v[:,1].max()
  if yh-yl>.41 or not (hi-.205<yh<=hi+.035) or len(np.unique(v[:,1].round(5)))!=2:continue
  foot=footprint(p);cut=foot.intersection(hole)
  if cut.area<1e-6:continue
  keep=foot.difference(hole);src=copy.deepcopy(p);drop([i]);
  for q in quads(keep):floor(q,yl,yh,src,'贯通梯口周边',[i])
# The source yellow platform was a separate sheet. Restore a continuous landing to its outer edge where earlier layers stop short.
# Clearance above the lowest stair is geometric. Keep the guards and steps of the stock model as authored.

def save():
 oldparts=ship.findall('part');pg=ship.find('partGroups')
 for p in oldparts:ship.remove(p)
 idx=list(ship).index(pg)
 for j,p in enumerate(ps.values()):ship.insert(idx+j,p)
 for g,ids in membership.items():
  ids=ids.intersection(ps);oldseq=list(map(int,g.get('ids').strip(',').split(',')));g.set('ids',','.join(map(str,[i for i in oldseq if i in ids]+sorted(ids-set(oldseq)))))
  if int(g.get('primary')) not in ids:g.set('primary',str(min(ids)))
 E.indent(tree,space='  ');out=D/'upper.na';out.write_bytes(E.tostring(tree.getroot(),encoding='utf-8').replace(bytes([10]),bytes([13,10]))+bytes([13,10]));return out

def verify(out):
 result=pmap(E.parse(out).find('ship'));low=1.e10;gap=0
 for i in set(itertools.chain.from_iterable(roles.values())) & result.keys():
  p=result[i];m=ng.mesh(p)
  if m is None:continue
  v,f=m;assert ng.volume(v,f)>0,(i,ng.volume(v,f));
  if p.get('id')=='701':
   n,d=forward_score(v);assert n>0 and d>0,(i,n,d);low=min(low,d)
 for a,b,points in seams:
  if a not in result or b not in result:continue
  va,vb=vert(result[a]),vert(result[b]);
  for pt in points:
   pa=va[np.linalg.norm(va-pt,axis=1).argmin()];pb=vb[np.linalg.norm(vb-pt,axis=1).argmin()];gap=max(gap,float(np.linalg.norm(pa-pb)))
 assert gap<.001,gap
 for i in recenters:
  if i in result:assert pos(result[i])[0]==0,(i,pos(result[i]))
 bluepoly=union(footprint(result[i]) for i in blue+[30090]).intersection(box(-10,s0,10,40));supportpoly=union(footprint(result[i]) for i in lower_ids); upperpoly=union(footprint(result[i]) for i in upper_ids);upbase=union(footprint(result[i]) for i in upperbase)
 assert bluepoly.symmetric_difference(supportpoly).area<.0001 and upbase.symmetric_difference(upperpoly).area<.0001
 hatchdata=[]
 for (num,pid,cx,lo,hi,entry,exit_z,sn),(_,_,_,hole) in zip(flights,hatches):
  p=result[num];ycheck=hi-.06; clips=[];mask=hole.buffer(-.003,join_style=2)
  for i,part in result.items():
   if part.get('id') not in ('701','0'):continue
   vctr=pos(part)
   if abs(vctr[2]-exit_z)>20 or abs(vctr[1]-hi)>5 or abs(vctr[0]-cx)>16:continue
   m=ng.mesh(part);v,f=m
   if (v[:,1].max()<ycheck or v[:,1].min()>ycheck):continue
   tri=v[f];a=tri.reshape(-1,3);b=np.roll(tri,-1,axis=1).reshape(-1,3);ok=(a[:,1]<=ycheck)!=(b[:,1]<=ycheck);a,b=a[ok],b[ok];
   if len(a):
    cut=a+(b-a)*((ycheck-a[:,1])/(b[:,1]-a[:,1]))[:,None];q=MultiPoint(cut[:,[0,2]]).convex_hull.intersection(mask)
    if q.area>.0005:clips.append((i,round(q.area,5)))
  hatchdata.append(dict(instance=num,type=pid,run=abs(exit_z-entry),rise=hi-lo,clips=clips))
 report=dict(input_hash=hashlib.sha256(base.read_bytes()).hexdigest(),sha256=hashlib.sha256(out.read_bytes()).hexdigest(),count=len(result),net=len(result)-len(original),minimum_forward=low,max_seam_m=gap,centered=recenters,round_parts=circles,deck_jobs=jobs,deck_parts_removed=sum(len(q) for q in woodsets.values()),seating_m2=[bluepoly.symmetric_difference(supportpoly).area,upbase.symmetric_difference(upperpoly).area],stairs=hatchdata,roles={role:[i for i in ids if i in result] for role,ids in roles.items()});(D/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),'utf8');print('net',report['net'],'deck jobs',jobs,'stairs',hatchdata,'seams',gap)
if __name__=='__main__':verify(save())


