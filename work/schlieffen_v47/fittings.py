from trial import *
from model import A,B,O,D,L,H
M={i:mes for i,mes in m.items() if i not in r.removed}
for i,u in {**r.edits,**r.additions}.items():M[i]=meshof(u)
keys=np.array(list(M));lo=np.array([q[1] for q in M.values()]);hi=np.array([q[2] for q in M.values()])
new={};seats={};ref={}
def nearby(l,h):
 return keys[((lo<h)&(hi>l)).all(axis=1)]
def hits(q,guess):
 x,z=q.T
 mask=(L[:,0]<max(x)+1e-5)&(H[:,0]>min(x)-1e-5)&(L[:,2]<max(z)+1e-5)&(H[:,2]>min(z)-1e-5)&(L[:,1]<guess+.21)&(H[:,1]>guess-.28)
 if not mask.any():return None
 a,b,o,d=A[mask],B[mask],O[mask],D[mask]
 X=x[:,None]-o[:,0];Z=z[:,None]-o[:,2];u=(X*b[:,2]-Z*b[:,0])/d;v=(Z*a[:,0]-X*a[:,2])/d
 y=o[:,1]+a[:,1]*u+b[:,1]*v
 ok=(u>=-.000001)&(v>=-.000001)&(u+v<=1.000001)&(y<guess+.21)&(y>guess-.28)
 if not ok.any(1).all():return None
 return np.where(ok,y,-1e5).max(1)
spec={}
def candidate(k,x,z,y,angle,scale,col):
 key=k,tuple(scale)
 if key not in spec:
  v=db[str(k)].reshape(-1,3)*scale;bot=v[v[:,1]<v[:,1].min()+.0005]
  hull=MultiPoint(bot[:,[0,2]]).convex_hull
  if hull.area<.002:return
  q=np.array(hull.simplify(.004).exterior.coords[:-1]);q=np.vstack((q,q.mean(0),(q+np.roll(q,1,axis=0))/2))
  spec[key]=v[:,1].min(),q
 dy,q=spec[key]
 a=np.radians(angle);sa,ca=np.sin(a),np.cos(a)
 coords=q@np.array([[ca,-sa],[sa,ca]])+[x,z]
 Y=hits(coords,y)
 if Y is None:return
 fit=np.c_[q,np.ones(len(q))];b=np.linalg.lstsq(fit,Y,rcond=None)[0]
 if np.max(abs(fit@b-Y))>.013 or max(abs(b[:2]))>.16:return
 rot=[-np.degrees(np.arctan(b[1]))%360,angle%360,np.degrees(np.arctan(b[0]))%360]
 u=clone(p[62084]);u.set('id',str(k));u.set('ignorePhysics','true');u.find('color').set('hex',col)
 setv(u,'rotation',rot);setv(u,'scale',scale);setv(u,'position',[x,b[2]-dy,z])
 pts=stock(u,np.c_[q[:,0],np.full(len(q),dy),q[:,1]]/scale)
 actual=hits(pts[:,[0,2]],y)
 if actual is None:return
 gaps=pts[:,1]-actual
 if np.ptp(gaps)>.016:return
 setv(u,'position',xyz(u)-[0,gaps.max()+.0002,0])
 t,l,h=meshof(u)
 for i,(a,L0,H0) in new.items():
  if np.all(l-.065<H0) and np.all(h+.065>L0):return
 # Project solids above the fitted walking plane. Keep lanes and bottom clear of handrails.
 footprint=MultiPoint(t.reshape(-1,3)[:,[0,2]]).convex_hull.buffer(.048)
 for i in nearby(l-.08,h+.08):
  a,ll,hh=M[i]
  if hh[1]<l[1]+.002:continue
  if i in p and p[i].get('id') in ['701','0'] and hh[1]<b[2]+.17:
   if np.max((a.reshape(-1,3)-xyz(u))@ng.rotation(u.find('rotation'))[:,1])<dy+.021:continue
   if not touch(t,a,.00001):continue
   if hh[1]<max(Y)+.004:continue
   return
  if not footprint.intersects(MultiPoint(a.reshape(-1,3)[:,[0,2]]).convex_hull):continue
  if hh[1]<max(Y)+.005:continue
  if i in p and p[i].get('id') in ['701','0'] and not touch(t,a,.015):
   if ll[1]<min(Y) and hh[1]>max(Y)+.1 and MultiPoint(a.reshape(-1,3)[:,[0,2]]).convex_hull.contains(footprint):return
   continue
  return
 return u,(t,l,h),float(np.ptp(gaps)),float(b[2])
def place(k,x,z,y,angle,scale,tag,col='4F5B60',sides=(-1,1),radius=1.2):
 probes=[(0,0)]
 for d in [.16,.32,.5,.75,1.,1.25,1.55,1.85,2.1]:
  if d<=radius:
   probes+=[(-d,0),(d,0),(0,d),(0,-d),(-d,d*.6),(-d,-d*.6)]
 for dx,dz in probes:
  batch=[candidate(k,s*(x+dx),z+dz,y,s*angle,scale,col) for s in sides]
  if not all(batch):continue
  for u,t,err,Y in batch:
   i=r.add(u);tags[tag].append(i);new[i]=t;seats[i]=[Y,err];ref[i]=[x,z,dx,dz]
  return True
 return False
def points(k):
 for a in g[k]:
  x,_,z=(a[:3]+a[3:])/2
  if x>=-.002:yield abs(x),z,a[1],(1,) if abs(x)<.01 else (-1,1)
for x,z,y,ss in points('gm065'):
 ang=np.interp(z,[-130,-100,-60,50,62,96,117,136],[15,11,6,-4,-7,-3,-10,-18])
 if not place(1099,x,z,y,ang,[.95,1.1,.98],'fairleads',radius=1.85):print('fairlead failed',z)
for x,z,y,ss in points('gm952'):
 if 90<z<115:continue
 if not place(1065,x,z,y,0,[1.2,1.12,.97],'bollards','434E55',ss,1.85):print('bollard failed',z)
for x,z,y,ang in [(4.1,120,8.13,-10),(7.55,99.1,7.85,-4),(9.5,70.1,7.84,-6),(12.76,-57.1,5.5,5),(10.1,-78.4,5.5,8),(4.12,-119.5,5.47,13),(13.28,-33.8,5.5,2),(12.67,38.4,5.5,-4)]:
 place(1064,x,z,y,ang,[.95,1,.85],'bollards','485359')
for x,z,y in [(2.94,113.6,7.95),(2.8,-109.6,5.49),(11.77,-51.88,5.5),(8.35,66,7.84)]:
 place(1036,x,z,y,0,[.85,.85,.8],'winches','59666B')
for x,z,y,ss in points('gm012'):
 if abs(z+63.31)<1 or abs(z+51.6)<1:continue
 place(539,x,z,y,90,[.77,1,1.12],'drums','59666B',ss)
for k,partid,sc in [('gm003',1252,[.88,.64,.88]),('gm016',1252,[.58,.45,.58]),('gm010',313,[.38,.66,.4]),('gm011',1252,[.56,1.1,.56])]:
 for x,z,y,ss in points(k):
  if k=='gm016' and abs(x)<1:ss=(1,)
  place(partid,x,z,y,0,sc,'vents','6B777B',ss,.75)
if __name__=='__main__':
 print({k:len(v) for k,v in tags.items()});print(len(r.additions))
 print([(i,round(float(x),1),round(float(z),1),dx,dz) for i,(x,z,dx,dz) in ref.items() if xyz(r.additions[i])[0]>=0][:22])

