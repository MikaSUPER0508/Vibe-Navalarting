import sys
import numpy as np
from pathlib import Path
sys.path.insert(0,'work/grozovoi_v12')
import build_v12 as H
_,p,g=H.read(Path('OUTPUT/Grozovoi_V18/input_V17.na'))
for name,gs,r,lim in [('bow',['Bow Hull','Deck','Anchor Recesses'],(58.4985,63.18),3.65),('aft',['Deck','Stern Hull','Deck Edges'],(-68.,-64.998),-9)]:
 print(name)
 for G in gs:
  inside=[]
  for i in g[G]:
   v,f=H.geom(p[i]);a,b=v.min(0),v.max(0)
   if b[2]<=r[0]+.00001 or a[2]>=r[1]-.00001 or b[1]<=lim+.00001:continue
   if a[2]>=r[0]-.00001 and b[2]<=r[1]+.00001 and a[1]>=lim-.00001:inside.append(i);continue
   print('cross',G,i,a.round(5),b.round(5))
  print(G,len(inside),min(inside,default=0),max(inside,default=0))
bad=[]
for i, part in p.items():
 if part.get('id')!='701':continue
 v,f=H.geom(part);d=v[:4,2].mean()-v[4:,2].mean();n=H.B.normal(v[f[:2]]).sum(0)[2];j=H.B.jacobian_min(v[:4],v[4:])
 if d<=0 or n<=0 or j< -1e-8:bad.append((i,d,n,j))
print('bad',len(bad),bad[:40])
