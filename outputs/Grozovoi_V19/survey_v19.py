import sys,json
from pathlib import Path
from collections import defaultdict,Counter
import numpy as np

D=Path(__file__).resolve().parent
ROOT=D.parents[1]
sys.path.insert(0,str(ROOT/'OUTPUT'/'Grozovoi_V18'))
import refit_v18 as A
import verify_v18 as QA
P=D/'input_marked_V18.na'
_,parts,groups=A.H.read(P)
_,prior,prgroups=A.H.read(A.MODEL)
ms={i:A.geom(v) for i,v in parts.items()}
member={i:g for g,ids in groups.items() for i in ids}
def list_region(names,lo,hi,skip_y=False):
 for g in names:
  for i in groups[g]:
   v,f=ms[i];a,b=v.min(0),v.max(0)
   if np.all(a<=hi) and np.all(b>=lo):
      print(i,g,parts[i].find('color').get('hex'),a.round(5),b.round(5))
if __name__=='__main__':
 print('transform diffs')
 diffs=[]
 for i in parts:
    va,fa=ms[i];vb,fb=A.geom(prior[i])
    d=np.linalg.norm(va-vb,axis=1).max()
    if d>.002:diffs.append((i,member[i],d))
 print(len(diffs),diffs[:90])
 for i in (11819,11823,11893,11895,315,316,8707,7723,7724,7725,7700,7833,10175,10176,10177,10178,10179,10180):
  if i in ms:
   v,f=ms[i];print(i,v.round(6).tolist())
 print('stern')
 for z in [-55.5,-57.,-58.4985,-60.2,-61.65,-63.17,-64.4,-65.0]:
  q=QA.triangle_set({i:ms[i] for i in groups['Stern Hull']+groups['Deck'] if parts[i].get('id')=='701'})
  pts,_=A.B.cut(q,z+.00002)
  print(z,len(pts),pts.min((0,1)).round(3),pts.max((0,1)).round(3))
 print('deck overlap candidates')
 list_region(['Deck','Deck Edges','Hull Midbody','Bow Hull'],[1.95,4.38,46.9],[5.52,5.22,55.5])
 print('screen conn')
 list_region(['Hull Midbody','Deck Edges','Deck'],[6.4,3.30,13.0],[6.85,3.69,25.56])

