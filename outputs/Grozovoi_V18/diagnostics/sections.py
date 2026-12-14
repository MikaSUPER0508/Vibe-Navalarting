import sys
from collections import defaultdict,Counter
from pathlib import Path
import numpy as np
sys.path.insert(0,'work/grozovoi_v12')
import build_v12 as H
B=H.B
T=H.T
v=np.load(Path('work/thunder_stage1/obj.npz'))
print(v.files)
regions={
'aftduct':([-.3,1.2,-66.055],[.3,3.70,-65.43]),
'bowduct':([1.19,3.88,58.7],[2.49,5.56,61.65]),
'foreold':([1.1,3.5,58.45],[3.6,5.6,63.20]),
}
for k,(a,b) in regions.items():
    print(k)
    ids=np.flatnonzero(np.all((T.min(1)>a)&(T.max(1)<b),axis=1))
    for j in ids:
        q=T[j];n=H.unit(B.normal(q))
        print(j,np.round(q.min(0),4),np.round(q.max(0),4),n.round(2))
_,p,g=H.read(Path('OUTPUT/Grozovoi_V18/input_V17.na'))
for gn,region in [('Upper Screens',[13,26,6.31]),('Deck Edges',[13,26,6.31]),('Stern Hull',[-65.06,-64.94,0]),('Bow Hull',[58.46,63.20,0])]:
 print(gn)
 for i in g[gn]:
    verts,faces=H.geom(p[i]);lo,hi=verts.min(0),verts.max(0)
    if hi[2]<=region[0] or lo[2]>=region[1] or max(abs(verts[:,0]))<region[2]:continue
    if gn=='Bow Hull' and hi[1]<3.63:continue
    if gn=='Stern Hull' and (lo[2]<-65.09 or lo[2]>-64.90) and abs(hi[2]+64.998)>.0001:continue
    if (gn in ('Upper Screens','Deck Edges') and hi[0]<0):continue
    print(i,lo.round(4),hi.round(4))

