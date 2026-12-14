import sys
import numpy as np
from collections import Counter
sys.path.insert(0,'OUTPUT/Grozovoi_V18')
import refit_v18 as A
from validate_v8 import exterior
D=A.D
for path in (A.BASE,A.MODEL):
 _,p,g=A.H.read(path)
 mg={i:A.geom(p[i]) for i in p}
 k=0
 for z in (58.4985,63.18,-64.998):
  print(path.name,z)
  tr=np.concatenate([v[f] for i,(v,f) in mg.items() if i in set(g['Deck']+g['Bow Hull']+g['Stern Hull']+g['Deck Edges']) and v[:,2].min()<=z+.04 and v[:,2].max()>=z-.04])
  x=np.linspace(0,3.49 if z==58.4985 else 2.19 if z==63.18 else 5.48,16); z0=.001
  yy=[exterior(np.c_[x,np.full_like(x,z+u)],tr[:,:,[1,0,2]],1) for u in [-z0,z0]]
  print(np.c_[x,*yy,yy[0]-yy[1]].round(5))
  k+=1
 if path==A.MODEL:
  import json
  r=json.loads((D/'Verification.json').read_text(encoding='utf-8'))
  for name,pipe in r['ducts'].items():
   frame=A.H.make_frame(pipe['origin'],pipe['axis'])
   ll=np.array(pipe['collars'][0]['surface_rim']);hh=np.array(pipe['collars'][1]['surface_rim'])
   low=min(A.H.local(ll,frame)[:,2])-.2;high=max(A.H.local(hh,frame)[:,2])+.2
   rs=.9*pipe['outer_radius']*.85
   xy=np.linspace(-rs,rs,17)
   uv=np.array(np.meshgrid(xy,xy)).reshape(2,-1).T
   uv=uv[np.linalg.norm(uv,axis=1)<=rs]
   def intersections(t):
    p=t[:,0,:2];d=t[:,1,:2]-p;e=t[:,2,:2]-p
    det=d[:,0]*e[:,1]-d[:,1]*e[:,0]
    ok=abs(det)>1e-12;det=np.where(ok,det,1.)
    v=uv[:,None]-p
    s=(v[:,:,0]*e[:,1]-v[:,:,1]*e[:,0])/det
    k=(d[:,0]*v[:,:,1]-d[:,1]*v[:,:,0])/det
    axial=t[:,0,2]+s*(t[:,1,2]-t[:,0,2])+k*(t[:,2,2]-t[:,0,2])
    q=(s>=-1e-9)&(k>=-1e-9)&(s+k<=1+1e-9)&ok&(axial>=low)&(axial<=high)
    return q.any(1),axial[q]
   for i,(v,f) in mg.items():
    w=A.H.local(v,frame)
    if (w.max(0)<[-rs,-rs,low]).any() or (w.min(0)>[rs,rs,high]).any():continue
    hits,ax=intersections(w[f])
    if hits.any(): print('hits',name,i,hits.sum(),ax.min().round(4),ax.max().round(4),p[i].get('id'),'group',next(g0 for g0,ids in g.items() if i in ids))

