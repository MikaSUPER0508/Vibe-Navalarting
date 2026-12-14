from pathlib import Path
import sys,json,collections,math
import numpy as np
from shapely.geometry import Polygon,box
from shapely.strtree import STRtree
from shapely.ops import unary_union,triangulate
D=Path(__file__).parent;S=D.parent/'petro_20261114';sys.path.insert(0,str(S));sys.path.insert(0,str(D.parent/'tools'))
from hull_study import section
import native_io as N
d=np.load(S/'source.npz');V=d['v'];F=d['f'];C=json.loads((S/'components.json').read_text('utf8'));T=V[F[C[0]['ix']]]
def deckheight(z):
 bot,top,w,seg=section(z);hist=collections.defaultdict(float)
 for a,b in seg:
  if abs(a[1]-b[1])<.0008:hist[round(float((a[1]+b[1])/2),3)]+=abs(b[0]-a[0])
 return max(hist,key=hist.get) if hist else top-.08
def clip(q,coef,eps=1e-10):
 q=np.asarray(q);out=[];vv=q@np.asarray(coef[:-1])+coef[-1]
 for i,b in enumerate(q):
  a=q[i-1];va=vv[i-1];vb=vv[i]
  if (va>eps)!=(vb>eps):out.append(a+(b-a)*va/(va-vb))
  if vb>=-eps:out.append(b)
 return np.array(out)
def polys(p):
 if p.is_empty:return []
 if p.geom_type=='Polygon':return [p] if p.area>1e-9 else []
 return [q for g in getattr(p,'geoms',[]) for q in polys(g)]
def simplify_ring(q,tol=1e-8):
 q=list(q)
 for _ in range(10):
  keep=[]
  for i,b in enumerate(q):
   a=np.array(q[i-1]);b=np.array(b);c=np.array(q[(i+1)%len(q)]);u=b-a;v=c-b
   if np.linalg.norm(u)<tol or abs(u[0]*v[1]-u[1]*v[0])<tol*np.linalg.norm(u+v):continue
   keep.append(b)
  if len(keep)==len(q) or len(keep)<3:break
  q=keep
 return np.array(q)
def envelope():
 raw=[];planes=[];orig=[]
 for i,t in enumerate(T):
  if t[:,0].max()<1e-7:continue
  n=np.cross(t[1]-t[0],t[2]-t[0])
  if abs(n[0])<1e-8:continue
  q=clip(t,[1,0,0,0])
  if len(q)<3:continue
  p=Polygon(q[:,1:])
  if p.area<1e-8:continue
  raw.append(p);planes.append(np.array([-n[1],-n[2],np.dot(n,t[0])])/n[0]);orig.append(i)
 tree=STRtree(raw);result=[]
 for i,p in enumerate(raw):
  remaining=p
  for j in tree.query(p):
   if i==j or remaining.is_empty:continue
   overlap=remaining.intersection(raw[j])
   if overlap.area<1e-9:continue
   delta=planes[j]-planes[i]
   for op in polys(overlap):
    q=np.array(op.exterior.coords)[:-1];values=np.c_[q,np.ones(len(q))]@delta
    if max(abs(values))<1e-7:
     if j<i:remaining=remaining.difference(op)
    elif values.max()>1e-8:
     c=clip(q,delta)
     if len(c)>=3:remaining=remaining.difference(Polygon(c).buffer(0))
  for p2 in polys(remaining):result.append(dict(poly=p2,plane=planes[i],source=orig[i]))
 print('envelope',len(raw),'->',len(result),'area',sum(r['poly'].area for r in result),flush=True)
 return result
def deck_profile():
 seg=[]
 for t in T:
  n=np.cross(t[1]-t[0],t[2]-t[0])
  if t[:,1].min()<3 or t[:,0].min()>0 or t[:,0].max()<0 or abs(n[0])>1e-6 or abs(n[1])<1 or np.ptp(t[:,0])<.6:continue
  zlo,zhi=t[:,2].min(),t[:,2].max()
  if zhi-zlo<1e-7:continue
  seg.append((zlo,zhi,-n[2]/n[1],np.dot(n,t[0])/n[1]))
 zz=np.unique(np.r_[T[:,:,2].min(),T[:,:,2].max(),np.array(seg)[:,:2].ravel()]);values=[]
 for z in zz:
  hit=[a*z+b for lo,hi,a,b in seg if lo-1e-6<=z<=hi+1e-6]
  values.append(min(hit) if hit else np.nan)
 values=np.array(values);good=np.isfinite(values);values=np.interp(zz,zz[good],values[good])
 # Extend the original straight sheer into the tiny closed stem cap.
 for end in [0,-1]:
  ids=np.where(good)[0];a,b=(ids[0],ids[1]) if end==0 else (ids[-2],ids[-1]);mask=zz<zz[a] if end==0 else zz>zz[b]
  values[mask]=values[a]+(zz[mask]-zz[a])*(values[b]-values[a])/(zz[b]-zz[a])
 from shapely.geometry import LineString
 q=np.array(LineString(np.c_[zz,values]).simplify(.002,preserve_topology=False).coords)
 return q[:,0],q[:,1]
if __name__=='__main__':
 print([(z,deckheight(z)) for z in [-114.21,-114,-113.5,-110,-90,-50,0,60,90,100,103,105,107,110,114,118,119,119.2,119.3,119.35]])
 n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);good=(abs(n[:,0])<1e-6)&(abs(n[:,1])>1)&(T[:,:,0].min(1)<0)&(T[:,:,0].max(1)>0)
 print('broad deck faces',sum(good));print(np.round(T[good][:20],4).tolist())
