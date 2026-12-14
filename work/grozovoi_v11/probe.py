from pathlib import Path
import sys,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'grozovoi_v10'))
from build_v10 import *
from review_v8 import scene
s=scene(MODEL,{'Bow Hull','Hull Midbody','Anchor Recesses'})[0]
for y in [-2,-1,0,1,2]:
 print('y',y)
 for label,t in [('obj',T),('v10',s)]:
  seg=B.cut(t,y,axis=1)[0]
  pts=[]
  for z in (47,48,49,50,51,52,53,54,55,55.47,56,58,60,62,64,65,66,67):
   xs=B.cross_values(seg,2,z,0)
   pts.append(round(float(max(xs)),4) if len(xs) else '-');
  print(label,pts,'max z',float(seg[:,:,2].max()))
ship,parts,g=read(MODEL)
for gname in ('Hull Midbody','Bow Hull','Anchor Recesses','Deck'):
 print(gname,len(g[gname]))
 groups={}
 for id in g[gname]:
  v,f=R.actual(parts[id]); lo,hi=v.min(0),v.max(0)
  if hi[2]>=48 and hi[1]>-2 and lo[1]<2:
   a=tuple(np.round([lo[2],hi[2]],3)); groups[a]=groups.get(a,0)+1
 print(sorted(groups.items())[:50]);
print('midbody at 53',R.SAVED['side18'])
