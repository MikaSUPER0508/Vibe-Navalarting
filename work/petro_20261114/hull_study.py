from pathlib import Path
import numpy as np,json,collections
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
D=Path(__file__).parent;d=np.load(D/'source.npz');V=d['v'];F=d['f'];C=json.loads((D/'components.json').read_text('utf8'));T=V[F[C[0]['ix']]]
def section(z):
 z=float(np.clip(z,T[:,:,2].min()+.00001,T[:,:,2].max()-.00001));tt=T[(T[:,:,2].min(1)<=z)&(T[:,:,2].max(1)>=z)]
 seg=[]
 for t in tt:
  ps=[]
  for a,b in zip(t,np.roll(t,-1,axis=0)):
   if abs(b[2]-a[2])<1e-10:continue
   u=(z-a[2])/(b[2]-a[2])
   if -1e-9<=u<=1+1e-9:ps.append((a+(b-a)*u)[:2])
  if len(ps)>=2 and np.linalg.norm(ps[0]-ps[1])>1e-9:seg.append(ps[:2])
 seg=np.array(seg);bot=float(seg[:,:,1].min());top=float(seg[:,:,1].max())
 def width(y):
  y=float(np.clip(y,bot,top));aa=seg[:,0];bb=seg[:,1];dy=bb[:,1]-aa[:,1];u=np.divide(y-aa[:,1],dy,out=np.zeros(len(dy)),where=abs(dy)>1e-10)
  good=(u>=-1e-7)&(u<=1+1e-7)&(abs(dy)>1e-10);xs=aa[good,0]+(bb[good,0]-aa[good,0])*u[good]
  flat=seg[abs(seg[:,:,1]-y)<.000001,0]
  if len(flat):xs=np.r_[xs,flat]
  if not len(xs):return float(abs(seg.reshape(-1,2)[np.argmin(abs(seg.reshape(-1,2)[:,1]-y)),0]))
  return float((max(xs)+abs(min(xs)))/2)
 return bot,top,width,seg
if __name__=='__main__':
 fig,ax=plt.subplots(3,5,figsize=(15,8))
 for a,z in zip(ax.flat,[-114,-110,-105,-100,-90,-70,-50,0,50,80,100,110,115,118,119.3]):
  bot,top,w,seg=section(z)
  for line in seg:a.plot(line[:,0],line[:,1],color='#395c80',lw=.6)
  a.set_title(f'Z {z}');a.set_aspect('equal');a.grid(alpha=.2)
 fig.tight_layout();fig.savefig(D/'sections.png',dpi=150)
 print('sections saved')
 for cid in [0,24123,24235]:
  r=next(r for r in C if r['id']==cid);t=V[F[r['ix']]];n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);area=np.linalg.norm(n,axis=1)/2;unit=n/np.maximum(area[:,None]*2,1e-15)
  hist=collections.defaultdict(float)
  for y,a in zip(t[abs(unit[:,1])>.999,:,1].mean(1),area[abs(unit[:,1])>.999]):hist[round(float(y),3)]+=float(a)
  print(cid,'horizontal',sorted(hist.items(),key=lambda x:-x[1])[:30])
