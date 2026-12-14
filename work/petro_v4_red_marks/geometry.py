from pathlib import Path
import sys,json,pickle,math,copy,collections
from functools import lru_cache
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.sparse import coo_matrix,vstack,eye
from scipy.optimize import lsq_linear
from shapely.geometry import LineString,Polygon,Point,box
from shapely.ops import unary_union,triangulate,nearest_points
from shapely.strtree import STRtree
D=Path(__file__).parent;S=D.parent/'petro_20261114';sys.path.insert(0,str(S));sys.path.insert(0,str(D.parent/'tools'));sys.path.insert(0,str(D.parent/'petro_v3_fair_ends'))
import native_io as N
from hull_study import section
from topology import deck_profile
HULL='687C88';UNDER='70513A';WOOD='675B4A';BANDS=np.array([-.1,.2,.5,.8,1.1,1.4]);PAL=['765D43','7B6B50','7A7764','748079','6D7E84'];THICK=.10
zd,yd=deck_profile()
def deck(z):
 z=float(z);v=float(np.interp(z,zd,yd));k=45.066002;r=4.;s=(4.591505-4.074004)/(56.322002-k)
 if k-r<z<k+r:v=4.074004+s*(z-k+r)**2/(4*r)
 if 102.5<=z<=107.:
  a,b=102.5,107.;va,vb=np.interp([a,b],zd,yd);v=float(va+(vb-va)*(z-a)/(b-a))
 return v
@lru_cache(None)
def sec(z):return section(float(z))
raw=pickle.load(open(D.parent/'petro_v3_fair_ends'/'envelope.pkl','rb'));domain=unary_union([p['poly'] for p in raw]);miny=domain.bounds[0]
source_tree=STRtree([r['poly'] for r in raw])
def source_x(y,z):
 p=Point(y,z);out=[]
 for i in source_tree.query(p.buffer(.00002)):
  r=raw[i]
  if r['poly'].distance(p)>.00002:continue
  q=nearest_points(r['poly'],p)[0];out.append(float(np.r_[q.x,q.y,1]@r['plane']))
 return max(0,max(out,default=0))
@lru_cache(None)
def bounds(y):
 y=float(np.clip(y,miny+.00002,7.45));q=domain.intersection(LineString([(y,-120),(y,125)]))
 return q.bounds[1],q.bounds[3]
ys=np.array([miny+.00002,-7.85,-7.4,-6.6,-5.5,-4.3,-3,-1.7,-.65,-.1,.5,1.4,2.2,3.2,4.2,5.3,6.3,7.0,7.35,7.45]);ends=np.array([bounds(float(y)) for y in ys]);aft=PchipInterpolator(ys,ends[:,0]);fore=PchipInterpolator(ys,ends[:,1])
LOW=np.array([miny,-7.7,-7.,-5.8,-4.2,-2.4,-.9,*BANDS]);UP=np.array([.2,.4,.6,.8,1.])

@lru_cache(None)
def upper_guides():
 zz=np.array([-90,-78.7425,-67.4865,-56.23,-44.98,-33.72,-22.46,-11.21,0,11.3,22.557,33.8115,45.0675,56.3235,67.5765,78.8325,90]);tt=[];ll=[]
 for z in zz:
  bot,top,w,seg=sec(round(float(z),7));ytop=float(np.interp(z,zd,yd))-.1;tt.append(w(ytop));ll.append(w(max(bot,1.4)))
 return lambda z:np.interp(z,zz,tt),PchipInterpolator(zz,ll)

def width(y,z):
 bot,top,w,seg=sec(round(float(z),7));oldtop=float(np.interp(z,zd,yd))-.10;y=float(np.clip(y,bot,oldtop))
 if y<=1.4:return max(0,w(y))
 if -90<=z<=90:
  tc,lc=upper_guides();h=deck(z)-THICK-1.4;t=float(np.clip((y-1.4)/h,0,1));wt=float(tc(z));wl=float(lc(z));return max(0,wl+(wt-wl)*t-.045*h*t*(1-t))
 # Smooth transverse interpolation removes long alternating source triangles
 # while keeping their section envelope as the reference.
 yy=np.r_[1.4,2.2,3.2,4.2,5.3,6.3,7.0,oldtop];yy=np.unique(yy[(yy>=bot)&(yy<=oldtop)])
 if len(yy)<2:return max(0,w(y))
 xx=np.array([w(float(a)) for a in yy]);val=float(PchipInterpolator(yy,xx)(y))
 return max(0,val)
def fairwidth(y,z):
 if not 102.5<z<107.0:return width(y,z)
 # A shallow, closed anchor recess. The central hull remains solid.
 a,b=102.5,107.;s=(z-a)/(b-a);base=(1-s)*width(y-(deck(z)-deck(a)),a)+s*width(y-(deck(z)-deck(b)),b)
 q=float(np.clip((y-(deck(z)-1.15))/1.05,0,1));smooth=q*q*(3-2*q);cut=1.65*math.sin(math.pi*s)**2*smooth
 return max(1.05,base-cut)

@lru_cache(None)
def row(zone,p):
 p=float(p);points=[];ll=np.unique(np.r_[LOW,[-3.8,-3.4,-3.,-2.7,-2.,-1.5]]) if zone=='aft' else LOW;uu=np.linspace(1/16,1,16) if zone=='bow' else UP
 for j in range(len(ll)+len(uu)):
  if j<len(ll):y=float(ll[j]);t=None
  else:t=float(uu[j-len(ll)]);y=1.4+t*(deck(p if zone=='mid' else (-108 if zone=='aft' else 108))-THICK-1.4)
  for it in range(16 if t is not None else 1):
   if zone=='mid':z=p
   elif zone=='aft':z=float(aft(y))*(1-p)-90*p
   else:z=90*(1-p)+float(fore(y))*p
   if t is not None:y=1.4+t*(deck(z)-THICK-1.4)
  if zone=='mid':z=p
  elif zone=='aft':z=float(aft(y))*(1-p)-90*p
  else:z=90*(1-p)+float(fore(y))*p
  if zone=='mid':y=max(y,sec(round(z,7))[0]);zs=z
  else:
   ba,bb=bounds(round(float(y),7));zs=ba*(1-p)-90*p if zone=='aft' else 90*(1-p)+bb*p
  x=fairwidth(y,zs)
  if (zone=='aft' and p==0) or (zone=='bow' and p==1):x=0.
  points.append([x,y,z])
 points=np.array(points)
 if zone=='bow' and p==0:
  join=row('mid',90.)
  points[:,0]=np.interp(points[:,1],join[:,1],join[:,0])
 return points

def native(a,b):
 # Section arrays are bottom-to-top, increasing aft-to-bow.
 v=np.array([b[1],b[1]*[-1,1,1],b[0],b[0]*[-1,1,1],a[1],a[1]*[-1,1,1],a[0],a[0]*[-1,1,1]])
 return v
def add(out,v,label,group,color,**meta):
 if N.volume(v)<=1e-8:return
 out.append(dict(v=v,label=label,group=group,color=color,physics=True,**meta))

def deckpart(za,zb,oa,ob,ia,ib,label,group,color,side=None):
 ya,yb=deck(za),deck(zb)
 v=np.array([[ob,yb,zb],[ib,yb,zb],[ob,yb-THICK,zb],[ib,yb-THICK,zb],[oa,ya,za],[ia,ya,za],[oa,ya-THICK,za],[ia,ya-THICK,za]])
 if side==-1:v=v*[-1,1,1];v=v[[1,0,3,2,5,4,7,6]]
 if side is None:
  v[:,0]=v[:,0];v[[1,3],0]=-ob;v[[5,7],0]=-oa
 return dict(v=v,label=label,group=group,color=color,physics=True,side=side,deckType='Wooden' if color==WOOD else None)

def planarize(rr,zone):
 rr=np.array(rr).copy();nx,ny=rr.shape[:2];source=rr[:,:,0].ravel();cols=[];rows=[];data=[];ri=0
 for k in range(nx-1):
  for j in range(ny-1):
   ids=[k*ny+j,(k+1)*ny+j,(k+1)*ny+j+1,k*ny+j+1];yz=rr.reshape(-1,3)[ids,1:];mat=np.c_[yz,np.ones(4)];co=np.array([(-1)**i*np.linalg.det(np.delete(mat,i,axis=0)) for i in range(4)]);ln=np.linalg.norm(co)
   if ln<1e-10:continue
   co/=ln
   for idx,c in zip(ids,co):rows.append(ri);cols.append(idx);data.append(c*25)
   ri+=1
 matrix=coo_matrix((data,(rows,cols)),shape=(ri,len(source))).tocsr();matrix=vstack([matrix,eye(len(source),format='csr')]).tocsr();rhs=np.r_[np.zeros(ri),source]
 radius=np.full_like(source,.065 if zone!='mid_upper' else .045);radius[source<.08]=.015
 if zone=='bow':radius[rr[:,:,2].ravel()>111]=.28
 if zone in ['aft','bow']:radius[rr[:,:,1].ravel()<1.4]=.45
 fixed=np.zeros((nx,ny),bool);fixed[0]=True;fixed[-1]=True;fixed[:,-1]=True
 if zone=='mid_upper':fixed[:,0]=True
 radius[fixed.ravel()]=1e-9;lower=np.maximum(0,source-radius);upper=np.maximum(source+radius,lower+1e-12)
 result=lsq_linear(matrix,rhs,bounds=(lower,upper),tol=1e-7,lsmr_tol=1e-7,max_iter=120);rr[:,:,0]=result.x.reshape(nx,ny);rr[:,:,0][source.reshape(nx,ny)==0]=0
 return list(rr)

@lru_cache(None)
def stern_rect():
 # St Vincent's coherent convex solids: clip complete rectangular cells to
 # the silhouette instead of stretching all height rows into one skewed end.
 join=row('mid',-90.);zz=np.array([-114.213005,-114.12,-113.95,-113.65,-113.2,-112.5,-111.5,-110,-108,-106,-104,-102,-100,-98,-96,-93,-90])
 yy=np.unique(np.r_[LOW,join[len(LOW):,1],[-3.7,-3.1,-2.7,-2.1,-1.5,4.6,4.8,5.0,5.2]])
 dzz=np.unique(np.r_[zz,zd[(zd>=zz[0])&(zd<=-90)]]);bodytop=Polygon([(-20,zz[0]-1),(-20,-89)]+[(deck(z)-THICK,z) for z in dzz[::-1]]);region=domain.simplify(.0005,preserve_topology=True).intersection(bodytop).intersection(box(-20,-115,10,-90));out=[];topnodes={}
 def ring(poly):
  q=list(np.array(poly.exterior.coords)[:-1])
  for _ in range(8):
   keep=[]
   for i,b in enumerate(q):
    a=q[i-1];c=q[(i+1)%len(q)];u=b-a;v=c-b
    if np.linalg.norm(u)<1e-7 or abs(u[0]*v[1]-u[1]*v[0])<1e-7*np.linalg.norm(u+v):continue
    keep.append(b)
   if len(keep)<3 or len(keep)==len(q):break
   q=keep
  return np.array(q)
 def emit(q,k,j,col,group):
  xyz=[]
  for y,z in q:
   x=float(np.interp(y,join[:,1],join[:,0])) if abs(z+90)<1e-6 else source_x(y,z);xyz.append([x,y,z])
   if abs(y-(deck(z)-THICK))<.00002:topnodes[round(float(z),9)]=[x,y,z]
  if len(xyz)==3:xyz.append(((np.array(xyz[0])+xyz[2])/2).tolist())
  q3=np.array(xyz);v=np.array([q3[0],q3[0]*[-1,1,1],q3[1],q3[1]*[-1,1,1],q3[3],q3[3]*[-1,1,1],q3[2],q3[2]*[-1,1,1]])
  if N.volume(v)<0:v=v[[6,7,2,3,4,5,0,1]]
  add(out,v,'Rectangular stern solid',group,col,zone='aft_rect',station=k,level=j)
 for k,(a,b) in enumerate(zip(zz,zz[1:])):
  for j,(lo,hi) in enumerate(zip(yy,yy[1:])):
   p=region.intersection(box(lo,a,hi,b));polys=[p] if p.geom_type=='Polygon' else [g for g in getattr(p,'geoms',[]) if g.geom_type=='Polygon']
   mid=(lo+hi)/2
   if mid<-.1-1e-6:col,group=UNDER,'Hull below waterline'
   elif mid>1.4+1e-6:col,group=HULL,'Hull above waterline'
   else:col,group=PAL[int(np.clip(np.searchsorted(BANDS,mid)-1,0,4))],'Waterline 5 layers'
   for poly in polys:
    if poly.area<1e-7:continue
    q=ring(poly)
    if len(q)<=4 and Polygon(q).convex_hull.area-Polygon(q).area<1e-8:emit(q,k,j,col,group);continue
    triangles=[t for t in triangulate(poly) if poly.covers(t.representative_point()) and t.area>1e-8]
    for _ in range(40):
     found=False
     for i in range(len(triangles)):
      for m in range(i):
       if triangles[i].intersection(triangles[m]).length<1e-7:continue
       u=triangles[i].union(triangles[m])
       if u.geom_type!='Polygon':continue
       q=ring(u)
       if len(q)<=4 and u.convex_hull.area-u.area<1e-8:triangles[m]=Polygon(q);triangles.pop(i);found=True;break
      if found:break
     if not found:break
    for t in triangles:emit(ring(t),k,j,col,group)
 tops=np.array([topnodes[z] for z in sorted(topnodes)])
 assert len(tops)>4
 return out,tops

def generate(A,opt=False):
 saved,stern_tops=stern_rect();hp=copy.deepcopy(saved);rows=[]
 for zone,pp in A.items():
  if zone=='aft':continue
  rr=[row(zone,round(float(p),10)) for p in pp]
  if zone=='mid':
   fine=np.unique(np.r_[pp,np.arange(14.,72.001,1.)]);fine=fine[(fine>=pp[0])&(fine<=pp[-1])];upper=[row(zone,round(float(p),10)).copy()[len(LOW)-1:] for p in fine];coarse=np.array(rr)
   for p,r in zip(fine,upper):r[0,0]=np.interp(p,pp,coarse[:,len(LOW)-1,0])
   if opt:upper=planarize(upper,'mid_upper')
   for k,(a,b) in enumerate(zip(upper,upper[1:])):
    for j in range(len(a)-1):add(hp,native(a[j:j+2],b[j:j+2]),'Fair full-beam hull cell','Hull above waterline',HULL,zone='mid_upper',station=k,level=j)
   mids=[np.vstack((row(zone,round(float(p),10))[:len(LOW)-1],r)) for p,r in zip(fine,upper)];rows.extend(mids if not rows else mids[1:])
   for k,(a,b) in enumerate(zip(rr,rr[1:])):
    for j in range(len(LOW)-1):
     mid=(a[j,1]+a[j+1,1]+b[j,1]+b[j+1,1])/4
     if mid<BANDS[0]-1e-5:color,group=UNDER,'Hull below waterline'
     else:color,group=PAL[int(np.clip(np.searchsorted(BANDS,mid)-1,0,4))],'Waterline 5 layers'
     add(hp,native(a[j:j+2],b[j:j+2]),'Fair full-beam hull cell',group,color,zone='mid_lower',station=k,level=j)
   continue
  if opt:rr=planarize(rr,zone)
  rows.extend(rr if not rows else rr[1:])
  for k,(a,b) in enumerate(zip(rr,rr[1:])):
   for j in range(len(a)-1):
    mid=(a[j,1]+a[j+1,1]+b[j,1]+b[j+1,1])/4
    if mid<BANDS[0]-1e-5:color,group=UNDER,'Hull below waterline'
    elif mid>BANDS[-1]+1e-5:color,group=HULL,'Hull above waterline'
    else:color,group=PAL[int(np.clip(np.searchsorted(BANDS,mid)-1,0,4))],'Waterline 5 layers'
    add(hp,native(a[j:j+2],b[j:j+2]),'Fair full-beam hull cell',group,color,zone=zone,station=k,level=j)
 tops=np.vstack((stern_tops,[r[-1] for r in rows]));tops=tops[np.r_[True,np.diff(tops[:,2])>1e-7]];dp=[]
 # Continuous wood cap; no vertical stack of coplanar finishing fragments.
 # The flat centre of the anchor recess is one independently editable solid.
 for a,b in zip(tops,tops[1:]):
  za,zb=a[2],b[2];oa,ob=a[0],b[0];ia=max(0,oa-.40);ib=max(0,ob-.40)
  if max(ia,ib)<1e-6:
   p=deckpart(za,zb,oa,ob,-oa,-ob,'Blue full-beam deck end','Deck perimeter',HULL);p['side']=None
   if N.volume(p['v'])>1e-8:dp.append(p)
   continue
  p=deckpart(za,zb,ia,ib,-ia,-ib,'Single continuous wooden deck','Single main deck',WOOD)
  if N.volume(p['v'])>1e-8:dp.append(p)
  for side in [1,-1]:
   p=deckpart(za,zb,oa,ob,ia,ib,'Hull-blue deck outer edge','Deck perimeter',HULL,side)
   if N.volume(p['v'])>1e-8:dp.append(p)
 # Merge genuinely collinear deck spans, never cut them to consume budget.
 for group,side in [('Single main deck',None),('Deck perimeter',1),('Deck perimeter',-1)]:
  candidates=sorted([p for p in dp if p['group']==group and p.get('side')==side],key=lambda p:p['v'][:,2].min());others=[p for p in dp if p not in candidates] if False else None
  merged=[]
  for p in candidates:
   if merged:
    a=merged[-1];va=a['v'];vb=p['v'];za=va[:,2].min();zb=vb[:,2].max();zm=va[:,2].max()
    if abs(zm-vb[:,2].min())<1e-6 and zb-za<18 and not (102.5<zm<107):
     v=np.vstack((vb[:4],va[4:]));pred=va[4:]+(vb[:4]-va[4:])*(zm-za)/(zb-za)
     if np.max(np.linalg.norm(pred-va[:4],axis=1))<.00002:
      a['v']=v;continue
   merged.append(copy.deepcopy(p))
  ids={id(p) for p in candidates};dp=[p for p in dp if id(p) not in ids]+merged
 # One constant-width, full-beam wood centre through the anchor recess.
 selected=[p for p in dp if p['group']=='Single main deck' and p['v'][:,2].min()>=102.5-1e-6 and p['v'][:,2].max()<=107+1e-6]
 if len(selected)>1:
  za=min(p['v'][:,2].min() for p in selected);zb=max(p['v'][:,2].max() for p in selected);w=min(abs(p['v'][:,0]).min() for p in selected)
  ids={id(p) for p in selected};dp=[p for p in dp if id(p) not in ids];p=deckpart(za,zb,w,w,-w,-w,'One-piece anchor central deck','Single main deck',WOOD);p['anchor_center']=True;dp.append(p)
  for p0 in selected:
   v=p0['v'];a,b=v[4],v[0]
   for side in [1,-1]:
    p=deckpart(a[2],b[2],a[0],b[0],w,w,'Anchor wood shoulder','Single main deck',WOOD,side)
    if N.volume(p['v'])>1e-8:dp.append(p)
 return hp,dp,tops

def initial():
 # End stations follow the height-dependent stem: no zero-width Z clipping.
 af=np.array([0,.002,.008,.02,.045,.09,.17,.3,.5,.75,1.])
 mid=np.unique(np.r_[np.arange(-90,90.01,5.),[-78.7425,-67.4865,22.557,33.811501,41.066,45.066,49.066,56.323502,67.5765,78.8325]])
 # Put a few deliberate stations around the simplified anchor pocket.
 target=[101.5,102.5,103.25,104.1,104.9,105.7,106.4,107.,108.,111.,114.,117.]
 fo=np.unique(np.r_[[0,.15,.3,.5,.7,.86,1],[(z-90)/(float(fore(deck(z)-THICK))-90) for z in target]])
 return dict(aft=af,mid=mid,bow=np.clip(fo,0,1))

def build_geometry():
 A=initial();history=[];hp,dp,tops=generate(A);fixed=870
 print('baseline',fixed+len(hp)+len(dp),'hull',len(hp),'deck',len(dp),flush=True)
 for iteration in range(150):
  count=fixed+len(hp)+len(dp);room=3000-count
  if room<8:break
  proposals=[]
  for zone,pp in A.items():
   if zone=='aft':continue
   for k,(a,b) in enumerate(zip(pp,pp[1:])):
    if zone=='mid' and b-a<1.:continue
    if zone!='mid' and b-a<.001:continue
    m=(a+b)/2;ra=row(zone,round(float(a),10));rb=row(zone,round(float(b),10));rm=row(zone,round(float(m),10));pred=(ra+rb)/2;err=np.linalg.norm(rm-pred,axis=1)
    # Fit the source curvature; keep the anchor centre deliberately simple.
    weight=1.5 if zone!='mid' else 1.
    if zone=='bow' and 102.3<rm[-1,2]<107.2:weight=.05
    score=float(max(err)*weight)
    if zone=='mid' and 20<m<60:score=max(score,.002*(b-a))
    proposals.append((score,zone,m))
  placed=False
  for score,zone,m in sorted(proposals,reverse=True)[:30]:
   B={z:v.copy() for z,v in A.items()};B[zone]=np.sort(np.r_[B[zone],m]);hh,dd,tt=generate(B);nc=fixed+len(hh)+len(dd)
   if count<nc<=3000:A=B;hp,dp,tops=hh,dd,tt;history.append(dict(zone=zone,station=m,count=nc,error_m=score));placed=True;break
  if not placed:break
 hp,dp,tops=generate(A,opt=True)
 assert fixed+len(hp)+len(dp)<=3000
 # A handful of broad underwater cells receive a half-length edit section.
 # This never subdivides the exposed deck or the marked green centre.
 while fixed+len(hp)+len(dp)<3000:
  candidates=[]
  for i,p in enumerate(hp):
   v=p['v']
   if p['group']=='Hull below waterline' and np.ptp(v[:,2])>.5 and N.volume(v)>.05:candidates.append((np.ptp(v[:,2])*np.ptp(v[:,1]),i))
  assert candidates
  _,i=max(candidates);p=hp.pop(i);v=p['v'];mid=(v[:4]+v[4:])/2;a=copy.deepcopy(p);b=copy.deepcopy(p);a['v']=np.vstack((v[:4],mid));b['v']=np.vstack((mid,v[4:]));a['local_underwater_refinement']=True;b['local_underwater_refinement']=True;hp.extend([a,b])
 print('final hull/deck',len(hp),len(dp),'total',fixed+len(hp)+len(dp),flush=True)
 return hp,dp,tops,A,history
