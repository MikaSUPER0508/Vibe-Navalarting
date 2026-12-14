import sys
from collections import defaultdict,Counter
from pathlib import Path
import numpy as np
sys.path.insert(0,'work/grozovoi_v12')
import build_v12 as H
T=H.T
def key(q):return tuple(q.round(6))
def border(tri):
 e=defaultdict(list)
 for i,t in enumerate(tri):
  for a,b in zip(t,np.roll(t,-1,axis=0)):e[tuple(sorted((key(a),key(b))))].append(i)
 return [a for a,b in e.items() if len(b)==1]
for sig in (1,-1):
 mask=np.all((T.min(1)>[.99,3.84,58.7])&(T.max(1)<[2.56,5.58,61.67]),axis=1) if sig==1 else np.all((T.min(1)>[-2.56,3.84,58.7])&(T.max(1)<[-.99,5.58,61.67]),axis=1)
 j=np.flatnonzero(mask & (np.ptp(T[:,:,1],axis=1)>1.2) & (np.ptp(T[:,:,2],axis=1)>1.2))
 print('bow',sig,j.tolist(),'edges',len(border(T[j])))
 for reg in (0,1):
  r=np.unique(np.array(border(T[j])).reshape(-1,3),axis=0);r=r[(r[:,1]>4.9)==bool(reg)]
  print(np.mean(r,0),r.tolist())
mask=np.all((T.min(1)>[-.23,1.25,-66.02])&(T.max(1)<[.23,3.70,-65.52]),axis=1)
a=np.flatnonzero(mask&(np.ptp(T[:,:,1],axis=1)>1.3));print('aft duct',a.tolist(),len(border(T[a])))
for t in (-64.998,-64.503,-55.5,58.4985,63.18):
 _,p,g=H.read(Path('OUTPUT/Grozovoi_V18/input_V17.na'))
 gv=[]
 for z in ('Bow Hull','Deck','Stern Hull','Deck Edges','Anchor Recesses'):
  for i in g[z]:
   if p[i].get('id')!='701':continue
   v,f=H.geom(p[i]);close=v[(abs(v[:,2]-t)<5e-5)&(v[:,0]>=0)]
   if len(close):gv.extend(close)
 pts=np.unique(np.asarray(gv).round(5),axis=0)
 e,_=H.B.cut(T,t)
 print('station',t,len(pts),len(e),'native',[a.tolist() for a in pts[pts[:,1]>3.35]][:90])
 print('OBJ',np.unique(e.reshape(-1,3).round(4),axis=0)[(np.unique(e.reshape(-1,3).round(4),axis=0)[:,0]>=0)].tolist()[:100])

