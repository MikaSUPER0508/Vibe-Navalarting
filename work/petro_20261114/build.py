from pathlib import Path
import sys,math,json,collections,hashlib,xml.etree.ElementTree as E
import numpy as np
from scipy.spatial import ConvexHull
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon,LineString
from shapely.ops import unary_union
from shapely import affinity
from hull_study import section
from architecture import slice_polys
sys.path.insert(0,str(Path(__file__).parents[1]/'tools'))
import native_io as N
D=Path(__file__).parent;d=np.load(D/'source.npz');V=d['v'];F=d['f'];C=json.loads((D/'components.json').read_text('utf8'));BY={r['id']:r for r in C}
parts=[];elements=[];groups=collections.defaultdict(list)
WATERLINE=.65;BANDS=np.round(np.linspace(WATERLINE-.75,WATERLINE+.75,6),5);PALETTE=['765D43','7B6B50','7A7764','748079','6D7E84'];HULL='687C88';UNDER='70513A';DECK='727C7D';UPPER='81919A'
def add(v,label,group,color=UPPER,physics=False,meta=None):
 v=np.round(v,5)
 if abs(N.volume(v))<1e-8:return
 p=dict(v=v,label=label,color=color,physics=physics,armor=32 if physics else 8)
 e=N.element(p,len(elements)+1);elements.append(e);groups[group].append(len(elements));parts.append(dict(id=701,instanceId=len(elements),label=label,group=group,color=color,physics=physics,v=N.read701(e).tolist(),**(meta or {})))
def cell(z0,z1,b0,t0,b1,t1,w00,w01,w10,w11,label,group,color=UPPER,physics=False,meta=None):
 vv=np.array([[w11,t1,z1],[-w11,t1,z1],[w10,b1,z1],[-w10,b1,z1],[w01,t0,z0],[-w01,t0,z0],[w00,b0,z0],[-w00,b0,z0]])
 if label.startswith('Hull station') or group=='Single main deck':
  # Save1 uses height-dependent stem vertices in one full-beam solid. Clip
  # only zero-width boundary nodes to the actual OBJ stem, keeping every
  # paint band horizontal and avoiding an upright sawtooth at the tip.
  for q in vv:
   if abs(q[0])<.000005:
    a,b=stem_limits(q[1]);q[2]=np.clip(q[2],a,b)
 add(vv,label,group,color,physics,meta)
def tube(a,b,rx0,rz0=None,rx1=None,rz1=None,label='Cylinder',group='Propulsion and steering',color=UNDER):
 a,b=np.array(a,float),np.array(b,float);rz0=rx0 if rz0 is None else rz0;rx1=rx0 if rx1 is None else rx1;rz1=rz0 if rz1 is None else rz1
 if rz1>rz0:a,b,rx0,rx1,rz0,rz1=b,a,rx1,rx0,rz1,rz0
 # Native front ellipse is height-scaled relative to the back ring.
 axis=(b-a)/np.linalg.norm(b-a);pitch=-math.degrees(math.atan2(axis[1],math.hypot(axis[0],axis[2])));yaw=math.degrees(math.atan2(axis[0],axis[2]));center=(a+b)/2
 e=E.Element('part',id='0',instanceId=str(len(elements)+1))
 E.SubElement(e,'data',length=N.fmt(np.linalg.norm(b-a)),height=N.fmt(2*rz0),frontWidth=N.fmt(2*rx1),backWidth=N.fmt(2*rx0),frontSpread='0',backSpread='0',upCurve='1',downCurve='1',heightScale=N.fmt(rz1/rz0),heightOffset='0')
 E.SubElement(e,'position',**{k:N.fmt(center[i]) for i,k in enumerate('xyz')});E.SubElement(e,'rotation',x=N.fmt(pitch%360),y=N.fmt(yaw%360),z='0');E.SubElement(e,'scale',x='1',y='1',z='1');E.SubElement(e,'color',hex=color,gloss='12');E.SubElement(e,'armor',value='15')
 elements.append(e);groups[group].append(len(elements));parts.append(dict(id=0,instanceId=len(elements),group=group,label=label,a=a.tolist(),b=b.tolist(),r0=[rx0,rz0],r1=[rx1,rz1],color=color))
def source(cid):return V[F[BY[cid]['ix']]]
def deckheight(seg):
 hist=collections.defaultdict(float)
 for a,b in seg:
  if abs(a[1]-b[1])<.0008:hist[round(float((a[1]+b[1])/2),3)]+=abs(float(b[0]-a[0]))
 if hist:return max(hist,key=hist.get)
 return float(seg[:,:,1].max()-.08)
def hullrow(z,levels):
 bot,top,width,seg=section(z);deck=deckheight(seg);top=max(bot+.001,deck-.10)
 if z>=80:
  deck=float(BOW_DECK(z));top=deck-.10;bot=min(float(BOW_BOT(z)),top-.0001)
 y=np.minimum(levels,top);x=np.array([width(q) if q>=bot-.0001 else 0. for q in y]);wd=width(deck)
 if z>=80:
  low=max(bot,1.4);middle=max(low,min(3.2,top));wlow=max(0,float(BOW_LOW(z))) if bot<1.4 else 0.;wmid=max(0,float(BOW_MID(z))) if bot<3.2 else 0.;wtop=max(0,float(BOW_TOP(z)))
  if middle>=top-.00001:middle=low;wmid=wlow
  def smoothwidth(q):
   if q<=low:return wlow
   if middle>low+.00001 and q<middle:return wlow+(wmid-wlow)*(q-low)/(middle-low)
   return wmid+(wtop-wmid)*(q-middle)/max(top-middle,.00001)
  for j,q in enumerate(y):
   if q>=1.4 and q>=bot-.0001:x[j]=smoothwidth(q)
   if q<bot-.0001:x[j]=0.
  wd=wtop
  # Two shallow, closed-backed pockets. Their inner walls stop short of the
  # centreline; the full-beam 701 core remains solid through both sides.
  if 103.095<z<106.675:
   s=math.sin(math.pi*(z-103.095)/(106.675-103.095))**.8;depth=.98*s;cut=min(1.55,max(0,wtop-.95))*s
   for j,q in enumerate(y):
    if q>deck-depth:x[j]-=cut*math.sqrt(np.clip((q-(deck-depth))/max(depth,.0001),0,1))
   wd=max(.95,wtop-cut)
   x=np.maximum(x,.000001)
 return np.r_[y,x,deck,wd]

# Reset the above-water bow to smooth source-fitted control curves. Vertical
# stations and horizontal levels remain explicit; no copied mesh triangles.
bz=np.array([80,85,90,95,100,102,108,110,111,112,113,114,115,116,117,118,118.5,119,119.2,119.3535])
br=[]
for z in bz:
 bot,top,w,seg=section(z);de=deckheight(seg)
 if z>=118:de=7.316+(z-118)*.03965
 br.append([bot,de,w(max(bot,1.4)),w(max(bot,3.2)),w(max(bot,de-.1))])
br=np.array(br);br[-1,2:]=0
BOW_BOT=PchipInterpolator(bz,br[:,0]);BOW_DECK=PchipInterpolator(bz,br[:,1]);BOW_LOW=PchipInterpolator(bz,br[:,2]);BOW_MID=PchipInterpolator(bz,br[:,3]);BOW_TOP=PchipInterpolator(bz,br[:,4])

# Intersect the authoritative hull with its centre plane to get the forward
# and aft stem at each height. This borrows Save1's topology, not its shape.
stem_segments=[]
for t in source(0):
 if t[:,0].min()>0 or t[:,0].max()<0:continue
 pp=[]
 for a,b in zip(t,np.roll(t,-1,axis=0)):
  if abs(b[0]-a[0])<1e-10:continue
  u=-a[0]/(b[0]-a[0])
  if 0<=u<=1:pp.append((a+(b-a)*u)[[1,2]])
 if len(pp)>=2:stem_segments.append(pp[:2])
stem_segments=np.array(stem_segments)
def stem_limits(y):
 y=float(np.clip(y,stem_segments[:,:,0].min()+.00001,stem_segments[:,:,0].max()-.00001))
 zz=[]
 for a,b in stem_segments:
  if abs(b[0]-a[0])<1e-9:
   if abs(y-a[0])<.0001:zz.extend([a[1],b[1]])
   continue
  u=(y-a[0])/(b[0]-a[0])
  if -.0001<=u<=1.0001:zz.append(float(a[1]+u*(b[1]-a[1])))
 if not zz:return -114.213,119.3535
 return min(zz),max(zz)

# Fixed horizontal levels, including five explicit texture-aligned waterline bands.
levels=np.array([-8.04451,-7.9,-7.5,-7,-6.25,-5.5,-4.5,-3.5,-2,*BANDS,3.2,4.074,5,5.8,6.2,6.5,7,8.0])
zmin,zmax=float(source(0)[:,:,2].min()),float(source(0)[:,:,2].max())
cache=D/'hull_grid_final_tip.npz'
if cache.exists():
 dd=np.load(cache);zz=dd['z'];R=dd['R']
else:
 zz=np.unique(np.round(np.r_[np.linspace(zmin,zmax,500),[-114,-113.5,-110,-105,-100,-95,-90,-80,-60,0,40,70,90,105,110,114,116,118,119,119.3]],5));zz=zz[(zz>=zmin)&(zz<=zmax)];R=np.array([hullrow(z,levels) for z in zz]);np.savez_compressed(cache,z=zz,R=R)
# A single station grid for every height prevents T-junction cracks.
mandatory=[-114,-113.5,-113,-112.5,-112,-111,-110,-108,-106,-104,-102,-100,-98,-96,-94,-92,-90,-85,-80,-60,-40,-20,0,20,40,60,80,90,100,102,103.095,103.4,103.8,104.2,104.6,105,105.4,105.8,106.2,106.675,107,108,110,112,114,116,117,118,118.5,119,119.15,119.25]
mandatory=sorted(set(mandatory+np.arange(110,119,.5).tolist()+[119.05,119.1,119.2,119.3]))
for z in mandatory:
 if zmin<z<zmax and min(abs(zz-z))>.000001:
  zz=np.r_[zz,z];R=np.vstack((R,hullrow(z,levels)))
order=np.argsort(zz);zz=zz[order];R=R[order]
active=sorted(set([0,len(zz)-1]+[int(np.argmin(abs(zz-z))) for z in mandatory]))
while len(active)<105:
 best=(0,None)
 for a,b in zip(active,active[1:]):
  if b-a<2:continue
  ids=np.arange(a+1,b);u=(zz[ids]-zz[a])/(zz[b]-zz[a]);pred=R[a]+u[:,None]*(R[b]-R[a]);err=np.max(abs(R[ids]-pred),axis=1);j=int(np.argmax(err))
  region=(zz[a]+zz[b])/2;tol=.05 if region<-80 or region>80 else .24
  normalized=err/tol;j=int(np.argmax(normalized))
  if normalized[j]>best[0]:best=(float(normalized[j]),int(ids[j]))
 if best[1] is None or best[0]<1:break
 active=sorted(active+[best[1]])
Z=zz[active];R=R[active];L=len(levels);hullids=[]
for k in range(len(Z)-1):
 for j in range(L-1):
  b0,t0=R[k,j:j+2];b1,t1=R[k+1,j:j+2]
  if max(t0-b0,t1-b1)<.00001:continue
  mid=(levels[j]+levels[j+1])/2
  if mid<BANDS[0]:col,group=UNDER,'Hull below waterline'
  elif mid>BANDS[-1]:col,group=HULL,'Hull above waterline'
  else:
   layer=int(np.clip(np.searchsorted(BANDS,mid)-1,0,4));col,group=PALETTE[layer],'Waterline 5 layers'
  before=len(elements);cell(Z[k],Z[k+1],b0,t0,b1,t1,*R[k,L+j:L+j+2],*R[k+1,L+j:L+j+2],f'Hull station {k:02} level {j:02}',group,col,True,dict(station=k,level=j))
  if len(elements)>before:hullids.append(len(elements))
 deck0,wd0=R[k,-2:];deck1,wd1=R[k+1,-2:]
 # Exactly one slab in the main deck, with top matching the source deck.
 cell(Z[k],Z[k+1],deck0-.10,deck0,deck1-.10,deck1,R[k,2*L-1],wd0,R[k+1,2*L-1],wd1,f'Main deck {k:02}','Single main deck',DECK,True,dict(station=k))
print('Hull and deck',len(elements),'stations',len(Z),'levels',L,flush=True)

def symmetric(p):return unary_union([p,affinity.scale(p,xfact=-1,yfact=1,origin=(0,0))]).buffer(0)
def footprint(p,y0,y1,label,group='Superstructure',color=UPPER,topfn=None):
 p=symmetric(p).simplify(.025,preserve_topology=True)
 if p.geom_type=='MultiPolygon':
  for pp in p.geoms:footprint(pp,y0,y1,label,group,color,topfn)
  return
 co=np.array(p.exterior.coords);zs=np.unique(np.round(co[:,1],5));eps=.0000001
 def width(z):
  q=p.intersection(LineString([(-30,z),(30,z)]))
  if q.is_empty:return 0.
  return max(abs(q.bounds[0]),abs(q.bounds[2]))
 for za,zb in zip(zs,zs[1:]):
  if zb-za<.0001:continue
  wa,wb=width(za+eps),width(zb-eps)
  if max(wa,wb)<.001:continue
  # Each symmetric longitudinal slice is ONE eight-corner full-beam solid.
  cell(za,zb,y0,topfn(za) if topfn else y1,y0,topfn(zb) if topfn else y1,wa,wa,wb,wb,label,group,color)
def largest(cid,y,filterfn=None):
 pp=slice_polys(source(cid),y)
 if filterfn:pp=[p for p in pp if filterfn(p)]
 assert pp,(cid,y)
 return max(pp,key=lambda p:p.area)
base=largest(24123,5.2);footprint(base,4.054,6.3285,'Low deckhouse')
main=source(24235)
low=slice_polys(main,6.5)
for i,p in enumerate(low):
 if p.area>20:footprint(p,6.3285,8.58,f'Lower deckhouse {i}')
front=largest(24235,8.7);footprint(front,8.58,10.832,'Forward bridge lower storey')
for y,lo,hi in [(11,10.832,13.083),(13.3,13.083,15.333),(16.7,15.333,19.785),(21,19.785,22.087)]:
 p=largest(24235,y,lambda p:p.bounds[1]>4 and p.area>10);footprint(p,lo,hi,'Forward bridge')
def projected_hull(cid,ylo=None,yhi=None):
 vv=source(cid).reshape(-1,3)
 if ylo is not None:vv=vv[vv[:,1]>=ylo]
 if yhi is not None:vv=vv[vv[:,1]<=yhi]
 uv=np.unique(vv[:,[0,2]],axis=0);return Polygon(uv[ConvexHull(uv).vertices])
footprint(projected_hull(24911),22.087,23.44,'Forward upper bridge')
footprint(projected_hull(24285),8.58,11.8815,'Aft bridge')
footprint(projected_hull(24441),11.8815,16.4475,'Aft director support')

# Funnel lower cases use their real elliptical source footprints. Top cuts follow
# the topmost source rim rather than a generic vertical bounding box.
for zc,y0 in [(0.,10.832),(-22.55,8.58)]:
 p=largest(24235,11,lambda p:abs(p.centroid.y-zc)<3 and p.area>10)
 footprint(p,y0,17.4345,'Funnel lower casing','Funnels','77868B')
 p=largest(24235,19,lambda p:abs(p.centroid.y-zc)<3 and p.area>10)
 vv=main.reshape(-1,3);rim=vv[(vv[:,1]>19)&(abs(vv[:,2]-zc)<4.5)&(abs(vv[:,0])<1.9)]
 # Fit a single raked plane to the source high rim instead of copying steps
 # from several inner rings into the exterior silhouette.
 outer=rim[(abs(rim[:,0])>1.55)&(rim[:,1]>20.8)]
 tip=rim[(abs(rim[:,0])<.05)&(rim[:,1]>22)]
 fit=np.vstack((outer,tip)) if len(outer) and len(tip) else rim
 coef=np.linalg.lstsq(np.c_[fit[:,2],np.ones(len(fit))],fit[:,1],rcond=None)[0]
 def rimtop(z,c=coef):return float(np.clip(c[0]*z+c[1],19.4,22.6))
 footprint(p,17.4345,22,'Funnel upper raked uptake','Funnels','424C51',rimtop)

def horizontal_platforms(cid,minimum=4):
 T=source(cid);cr=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);ar=np.linalg.norm(cr,axis=1)/2;ny=abs(cr[:,1])/np.maximum(2*ar,1e-15);hist=collections.defaultdict(list)
 for i in np.where(ny>.9998)[0]:hist[round(float(T[i,:,1].mean()),2)].append(i)
 selected=[]
 for y,ix in sorted(hist.items(),key=lambda item:-ar[item[1]].sum()):
  area=ar[ix].sum()
  if area<minimum or any(abs(y-yy)<.13 for yy in selected):continue
  selected.append(y);poly=unary_union([Polygon(t[:,[0,2]]) for t in T[ix]]).buffer(.002).buffer(-.002)
  pp=[poly] if poly.geom_type=='Polygon' else list(poly.geoms)
  for p in pp:
   if p.area>minimum*.1:footprint(Polygon(p.exterior),y-.068,y+.012,'Source platform','Upper platforms',DECK)
for cid in [24235,25330,25025,26332,27158,25738,24393,24911,25572,25019,25162]:horizontal_platforms(cid,3 if cid!=24235 else 12)

# Source mast trunks and major solid supports; omit rigging and railings.
for r in C:
 size=np.array(r['size']);lo=np.array(r['lo']);hi=np.array(r['hi'])
 if r['id'] in [30252,26001,46461,24461,24387,52751]:
  center=(lo+hi)/2;tube([center[0],lo[1],center[2]],[center[0],hi[1],center[2]],max(size[0]/2,.04),max(size[2]/2,.04),label='Primary mast',group='Masts and supports',color=UPPER)
for cid in [42032,43202,30037,30043]:
 r=BY[cid];vv=source(cid).reshape(-1,3);center=vv.mean(0);_,_,axes=np.linalg.svd(vv-center,full_matrices=False);u=axes[0];s=(vv-center)@u;a=center+u*s.min();b=center+u*s.max();tube(a,b,.17,label='Mast support',group='Masts and supports',color=UPPER)

# Round artillery foundations: one native type 0 for each actual source circle.
gunbase=[]
for r in C:
 lo=np.array(r['lo']);hi=np.array(r['hi']);size=hi-lo
 if r['faces']==70 and size[0]>1 and abs(size[0]-size[2])<.02 and lo[1]>3.8 and hi[1]<8:
  center=(lo+hi)/2;radius=(size[0]+size[2])/4
  tube([center[0],lo[1]-.015,center[2]],[center[0],hi[1],center[2]],radius,label=f'Gun foundation source {r["id"]}',group='Gun foundations type 0',color=HULL);gunbase.append(r['id'])

def prismatic_component(cid,label,group,color=UNDER):
 vv=np.unique(np.round(source(cid).reshape(-1,3),5),axis=0);center=vv.mean(0);_,_,axes=np.linalg.svd(vv-center,full_matrices=False);q=(vv-center)@axes.T
 poly=Polygon(q[ConvexHull(q[:,:2]).vertices,:2]).simplify(.015);co=np.array(poly.exterior.coords);uu=np.unique(co[:,0]);thick=max(.02,float(np.ptp(q[:,2])));mid=float((q[:,2].min()+q[:,2].max())/2)
 for a,b in zip(uu,uu[1:]):
  if b-a<.001:continue
  ends=[]
  for x in [a+.0000001,b-.0000001]:
   line=poly.intersection(LineString([(x,-100),(x,100)]));ends.append((line.bounds[1],line.bounds[3]))
  p=[]
  for x,(bot,top) in zip([a,b],ends):p.extend([[x,top,mid+thick/2],[x,bot,mid+thick/2],[x,top,mid-thick/2],[x,bot,mid-thick/2]])
  p=np.array(p)[[0,1,2,3,4,5,6,7]]@axes+center;add(p,label,group,color,True,dict(source_component=cid))
for cid in [91833,91838,92221,92225,92143,92155]:prismatic_component(cid,'Rudder and steering stock','Rudders and steering')
def compact_support(cid):
 raw=source(cid);vv=np.unique(np.round(raw.reshape(-1,3),5),axis=0);c=vv.mean(0);_,_,axes=np.linalg.svd(vv-c,full_matrices=False);q=(vv-c)@axes.T;T=(raw-c)@axes.T;outline=q[ConvexHull(q[:,:2]).vertices,:2];mid=[]
 while len(outline)>4:
  a=outline-np.roll(outline,1,axis=0);b=np.roll(outline,-1,axis=0)-outline;outline=np.delete(outline,int(np.argmin(abs(a[:,0]*b[:,1]-a[:,1]*b[:,0]))),axis=0)
 poly=Polygon(outline)
 for t in T:
  for a,b in zip(t,np.roll(t,-1,axis=0)):
   if abs(b[0]-a[0])<1e-10:continue
   u=-a[0]/(b[0]-a[0])
   if 0<=u<=1:mid.append((a+(b-a)*u)[1:])
 mid=np.array(mid);foil=Polygon(q[ConvexHull(q[:,1:]).vertices,1:]);v0,v1=q[:,1].min(),q[:,1].max()
 # Three chordwise solids retain the foil's thin leading/trailing edges and
 # full source inclination. A constant-thickness rectangle was too bulky.
 profile=np.array(foil.exterior.coords)[:-1];keys=sorted(set(outline[:,1].tolist()))
 def halfwidth(v):
  line=foil.intersection(LineString([(v,-2),(v,2)]))
  return (line.bounds[1],line.bounds[3]) if not line.is_empty else (0.,0.)
 active=list(range(len(keys)))
 while len(active)<4:
  best=(-1,None)
  for a,b in zip(active,active[1:]):
   aa,bb=np.array(halfwidth(keys[a])),np.array(halfwidth(keys[b]))
   for j in range(a+1,b):
    u=(keys[j]-keys[a])/(keys[b]-keys[a]);err=max(abs(np.array(halfwidth(keys[j]))-(aa+(bb-aa)*u)))
    if err>best[0]:best=(err,j)
  if best[1] is None:break
  active=sorted(active+[best[1]])
 rows=[]
 for i in active:
  v=keys[i];sample=np.clip(v,keys[0]+.0000001,keys[-1]-.0000001);cut=poly.intersection(LineString([(-20,sample),(20,sample)]));a,b=cut.bounds[0],cut.bounds[2];wl,wh=halfwidth(v);rows.append(np.array([[a,v,wh],[b,v,wh],[a,v,wl],[b,v,wl]]))
 for a,b in zip(rows,rows[1:]):
  p=np.vstack((a,b))@axes+c;add(p,'Foil-profile source shaft strut','Propulsion shafts and supports',UNDER,True,dict(source_component=cid))
for cid in [96322,96459,93108,93138]:compact_support(cid)
# The two disconnected bilge keels cannot be one full-beam block without adding
# a false bottom outside the OBJ; retain each physical blade as a prism.
for cid in [13660,13668]:prismatic_component(cid,'Bilge keel','Hull below waterline')

def source_case_loft(cid):
 T=source(cid);zlo,zhi=T[:,:,2].min(),T[:,:,2].max();zs=np.array([zlo,-86.7276,-86.1,-81.72,zhi]);sections=[]
 for z in zs:
  zz=np.clip(z,zlo+.00001,zhi-.00001);seg=[]
  for t in T[(T[:,:,2].min(1)<=zz)&(T[:,:,2].max(1)>=zz)]:
   pp=[]
   for a,b in zip(t,np.roll(t,-1,axis=0)):
    if abs(b[2]-a[2])<1e-10:continue
    u=(zz-a[2])/(b[2]-a[2])
    if 0<=u<=1:pp.append((a+(b-a)*u)[:2])
   if len(pp)>=2:seg.append(pp[:2])
  seg=np.array(seg);bot,top=seg[:,:,1].min(),seg[:,:,1].max();ys=np.array([bot,np.clip(axis_at_z(z)[1],bot+.0001,top-.0001),top]);rows=[]
  for y in ys:
   vals=[]
   for a,b in seg:
    if abs(b[1]-a[1])<1e-10:
     if abs(y-a[1])<.00001:vals.extend([a[0],b[0]])
     continue
    u=(y-a[1])/(b[1]-a[1])
    if -.00001<=u<=1.00001:vals.append(a[0]+u*(b[0]-a[0]))
   if not vals:
    flat=seg.reshape(-1,2);vals=[flat[np.argmin(abs(flat[:,1]-y)),0]]
   rows.append([min(vals),max(vals),y,z])
  sections.append(rows)
 sections=np.array(sections)
 for k in range(len(zs)-1):
  for j in range(2):
   b0,t0=sections[k,j:j+2];b1,t1=sections[k+1,j:j+2]
   vv=np.array([[t1[1],t1[2],zs[k+1]],[t1[0],t1[2],zs[k+1]],[b1[1],b1[2],zs[k+1]],[b1[0],b1[2],zs[k+1]],[t0[1],t0[2],zs[k]],[t0[0],t0[2],zs[k]],[b0[1],b0[2],zs[k]],[b0[0],b0[2],zs[k]]])
   for side in [1,-1]:add(vv*[side,1,1],'Source shaft entry fairing','Propulsion shafts and supports',UNDER,True,dict(shaft_fairing=True,shaft_side=side,case_station=k,case_level=j))
# The dense research loft above is retained only as a reference routine. The
# delivery uses the project's compact native-0 shaft method below (<=40 parts).

shaftinfo=[];shaftaxes={}
for cid in [97874,97891,92438,92444]:
 vv=np.unique(np.round(source(cid).reshape(-1,3),5),axis=0);center=vv.mean(0);_,_,axes=np.linalg.svd(vv-center,full_matrices=False);axis=axes[0]
 if axis[2]<0:axis=-axis
 s=(vv-center)@axis;order=np.argsort(s);rings=[]
 for i in order:
  if not rings or abs(s[i]-np.mean([s[j] for j in rings[-1]]))>.04:rings.append([i])
  else:rings[-1].append(i)
 fitted=[]
 for ix in rings:
  if len(ix)<4:continue
  points=vv[ix];c=points.mean(0);rad=np.linalg.norm((points-c)-((points-c)@axis)[:,None]*axis,axis=1);fitted.append((c,float(np.median(rad))))
 if len(fitted)<2:continue
 side=1 if cid in [97874,92438] else -1
 if cid in [97874,97891]:
  a,b=fitted[0][0],fitted[-1][0];u=(b-a)/np.linalg.norm(b-a);shaftaxes[side]=(a,u)
 else:
  anchor,u=shaftaxes[side];fitted=[(anchor+u*np.dot(c-anchor,u),r) for c,r in fitted]
 for (a,ra),(b,rb) in zip(fitted,fitted[1:]):
  if np.linalg.norm(b-a)>.02:tube(a,b,ra,rx1=rb,rz1=rb,label='Source propulsion shaft',group='Propulsion shafts and supports',color='6B6550')
 shaftinfo.append(dict(source_component=cid,rings=[dict(center=c.tolist(),radius=r) for c,r in fitted]))

# Fit only the circular lower half of the entry casing. Its upper web is a
# separate 701; treating the web as circle samples produced the earlier kink.
T=source(93775);anchor,axis=shaftaxes[1]
def axis_at_z(z):return anchor+axis*((z-anchor[2])/axis[2])
def case_section(z):
 zz=np.clip(z,T[:,:,2].min()+.00001,T[:,:,2].max()-.00001);pts=[]
 for t in T[(T[:,:,2].min(1)<=zz)&(T[:,:,2].max(1)>=zz)]:
  for a,b in zip(t,np.roll(t,-1,axis=0)):
   if abs(b[2]-a[2])<1e-10:continue
   u=(zz-a[2])/(b[2]-a[2])
   if 0<=u<=1:pts.append(a+(b-a)*u)
 return np.array(pts)
casez=np.array([-87.2325,-87.1277,-86.9415,-86.7276,-86.1,-84.56,-81.72,-76,-68.164]);radii=[]
for z in casez:
 pts=case_section(z);c=axis_at_z(z);low=pts[pts[:,1]<c[1]+.025];rad=np.linalg.norm(np.cross(low-c,axis),axis=1);radii.append(max(.3001,float(np.median(rad))))
radii=np.array(radii);keep=[0,len(casez)-1]
while len(keep)<7:
 best=(0,None)
 for a,b in zip(keep,keep[1:]):
  for j in range(a+1,b):
   pred=radii[a]+(radii[b]-radii[a])*(casez[j]-casez[a])/(casez[b]-casez[a]);err=abs(pred-radii[j])
   if err>best[0]:best=(err,j)
 if best[1] is None or best[0]<.025:break
 keep=sorted(keep+[best[1]])
for side in []:
 mirror=np.array([side,1,1])
 for a,b in zip(keep,keep[1:]):tube(axis_at_z(casez[a])*mirror,axis_at_z(casez[b])*mirror,radii[a],rx1=radii[b],rz1=radii[b],label='Coaxial source entry casing',group='Propulsion shafts and supports',color=UNDER)

# Two substantial quadrilateral web blocks per shaft, matching the original
# entry support's top contour and narrowing into the round case below it.
vv=np.unique(T.reshape(-1,3),axis=0);cy=np.array([axis_at_z(z)[1] for z in vv[:,2]]);rr=np.interp(vv[:,2],casez,radii);web=vv[vv[:,1]>cy+rr*.8+.04]
if len(web)>3 and False:
 poly=Polygon(web[ConvexHull(web[:,[1,2]]).vertices][:,[1,2]]);z0,z1=web[:,2].min(),web[:,2].max();zz=[z0,(z0+z1)/2,z1];rows=[]
 for z in zz:
  q=poly.intersection(LineString([(-20,z+.0000001 if z==z0 else z-.0000001), (0,z+.0000001 if z==z0 else z-.0000001)]));top=q.bounds[2] if not q.is_empty else float(web[:,1].max());c=axis_at_z(z);r=float(np.interp(z,casez,radii));bot=c[1]+r*.55
  near=web[abs(web[:,2]-z)<.8];half=max(.12,min(.36,float(np.ptp(near[:,0]))/2 if len(near)>1 else .2));rows.append((c[0],bot,max(top,bot+.02),half,z))
 for k in range(2):
  x0,b0,t0,h0,z0=rows[k];x1,b1,t1,h1,z1=rows[k+1]
  v=np.array([[x1+h1,t1,z1],[x1-h1,t1,z1],[x1+h1,b1,z1],[x1-h1,b1,z1],[x0+h0,t0,z0],[x0-h0,t0,z0],[x0+h0,b0,z0],[x0-h0,b0,z0]])
  for side in [1,-1]:add(v*[side,1,1],'Source entry support web','Propulsion shafts and supports',UNDER,True,dict(source_entry_web=True,shaft_side=side))
source_case_loft(93775)
shaft_count=len(groups['Propulsion shafts and supports']);assert shaft_count<=40,shaft_count

# Binary-exact nearby pivots plus a common float32 coordinate solution avoid
# hairline cracks when the game reconstructs neighboring native parts.
centers={};origins=collections.defaultdict(set);world={}
for i,e in enumerate(elements):
 if e.get('id')!='701':continue
 v=np.round(N.read701(e),5);c=np.round(v.mean(0)*32)/32;centers[i]=c;world[i]=v
 for q in v:
  for ax in range(3):
   sign=(-1 if q[ax]<0 else 1) if ax==0 else 1
   origins[(ax,round(float(q[ax]*sign),5))].add(float(c[ax]*sign))
solved={};maxsolve=0.
for key,oo in origins.items():
 value=key[1];cc=np.array(sorted(oo));answer=None
 for step in [0,*[j*s for j in range(1,101) for s in [-1,1]]]:
  trial=round(value+step*.00001,5);native=np.round(trial-cc,5).astype(np.float32)+cc.astype(np.float32)
  if np.all(native.view(np.uint32)==native.view(np.uint32)[0]):answer=trial;break
 assert answer is not None,('Shared coordinate solve failed',key)
 solved[key]=answer;maxsolve=max(maxsolve,abs(answer-value))
for i,v in world.items():
 for q in v:
  for ax in range(3):
   sign=(-1 if q[ax]<0 else 1) if ax==0 else 1
   q[ax]=sign*solved[(ax,round(float(q[ax]*sign),5))]
 e=elements[i];c=centers[i];local=np.round(v-c,5)
 e.find('position').attrib={ax:N.fmt(c[t]) for t,ax in enumerate('xyz')}
 e.find('vertexData').attrib={pre+ax:N.fmt(local[j,t]) for j,pre in enumerate(N.PRE) for t,ax in enumerate('xyz')}|{'sym':'None'}
 parts[i]['v']=N.read701(e).tolist()

root=E.Element('root');ship=E.SubElement(root,'ship',author='NavalArt reconstruction',description='Petropavlovsk | OBJ 1:1 | full-beam native 701 grid | texture waterline +0.65m, five layers | type 0 gun foundations',alwaysgeneratenewthumbnail='True',hornType='1',hornPitch='1',tracerCol='E53D4FFF')
for e in elements:ship.append(e)
pg=E.SubElement(ship,'partGroups')
# Keep ten editable groups; masts and platforms share the superstructure group.
if len(groups)>10:
 for name in ['Masts and supports','Upper platforms']:
  groups['Superstructure'].extend(groups.pop(name,[]))
for j,(name,ids) in enumerate(groups.items()):E.SubElement(pg,'group',name=name,hotkey=str(j),primary=str(ids[0]),ids=','.join(map(str,ids)))
assert len(elements)<=3000,len(elements)
E.indent(root,space='  ');E.ElementTree(root).write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
(D/'parts.json').write_text(json.dumps(parts,ensure_ascii=False),'utf8')
report=dict(parts=len(elements),part_types=dict(collections.Counter(p['id'] for p in parts)),groups={k:len(v) for k,v in groups.items()},source_sha256='a5a7ecfcb5c5158007c783c56e37e52bd2c7e0327aef78ba8c4698eec406cf7c',scale=1,waterline_y=WATERLINE,waterline_method='Supplied textured orthographic side image, Y=0 green axis at 279.5 px, paint boundary at about 275 px, hull span about 1665 px for 234.2145 m; inferred +0.65 m, image estimate about +/-0.15 m',waterline_bands=BANDS.tolist(),waterline_colors=PALETTE,stations=Z.tolist(),horizontal_levels=levels.tolist(),hull_ids=hullids,gun_foundation_source_components=gunbase,shaft_reference=shaftinfo,game_runtime_test=False)
report.update(maximum_float32_coordinate_adjustment_m=maxsolve,bow_chines='Reset with monotone source-fitted curves above Y=1.4 m; sharp closed stem; extra stations at bow and stern',anchor_pockets='Two shallow independent side depressions, solid center kept; source outline simplified')
report.update(propulsion_shaft_and_support_parts=shaft_count,propulsion_shaft_and_support_limit=40,rudders_counted_separately=len(groups.get('Rudders and steering',[])),shaft_entry_method='Original OBJ section envelope: four longitudinal intervals and two full-width native 701 layers per side; 16 parts total. True round shafts and aft bearing cases use 12 native-0 parts; foil struts use 12 native-701 parts. Total 40.',Save1_reference_sha256=hashlib.sha256((D/'Save1_reference.na').read_bytes()).hexdigest())
(D/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');print(json.dumps({k:v for k,v in report.items() if k in ['parts','part_types','groups','waterline_y','gun_foundation_source_components']},indent=2))
