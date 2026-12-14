from pathlib import Path
import json,numpy as np,collections
from shapely.geometry import LineString,Polygon
from shapely.ops import polygonize,unary_union
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
D=Path(__file__).parent;d=np.load(D/'source.npz');V=d['v'];F=d['f'];C=json.loads((D/'components.json').read_text('utf8'))
def slice_polys(T,y):
 tt=T[(T[:,:,1].min(1)<y)&(T[:,:,1].max(1)>y)];seg=[]
 for t in tt:
  ps=[]
  for a,b in zip(t,np.roll(t,-1,axis=0)):
   if abs(b[1]-a[1])<1e-10:continue
   u=(y-a[1])/(b[1]-a[1])
   if 0<=u<=1:ps.append((a+(b-a)*u)[[0,2]])
  if len(ps)>=2 and np.linalg.norm(ps[0]-ps[1])>1e-6:seg.append(LineString(np.round(ps[:2],3)))
 pp=list(polygonize(unary_union(seg)))
 # The section is a set of nested shell loops; retain outer footprints only.
 pp=[Polygon(p.exterior) for p in pp if p.area>.02]
 pp.sort(key=lambda p:-p.area);out=[]
 for p in pp:
  if not any(q.buffer(.0001).covers(p) for q in out):out.append(p)
 return out
if __name__=='__main__':
 T=V[F[next(r for r in C if r['id']==24235)['ix']]]
 yy=[6.5,7.5,8.7,10.5,11.,12.9,13.3,15.5,16.7,17.6,19.,21.,22.2,23.2]
 fig,ax=plt.subplots(2,7,figsize=(18,10))
 for a,y in zip(ax.flat,yy):
  pp=slice_polys(T,y);print(y,[(round(p.area,2),tuple(round(x,2) for x in p.bounds),len(p.exterior.coords)-1) for p in pp])
  for p in pp:
   xy=np.array(p.exterior.coords);a.plot(xy[:,0],xy[:,1])
  a.set_title(str(y));a.set_xlim(-7,7);a.set_ylim(-40,20);a.set_aspect('equal');a.grid(alpha=.2)
 fig.tight_layout();fig.savefig(D/'architecture.png',dpi=120)

