import sys
import numpy as np
from pathlib import Path
from collections import Counter,defaultdict
sys.path.insert(0,'work/grozovoi_v12')
import build_v12 as H
T=H.T
_,p,g=H.read(Path('OUTPUT/Grozovoi_V18/input_V17.na'))
m={i:H.geom(x) for i,x in p.items()}
rg=[('deck fore','Deck',53,69),('deck aft','Deck',-68,-56),('stern','Stern Hull',-68,-52),('bow','Bow Hull',53,69),('anchor','Anchor Recesses',58,64),('edge','Deck Edges',-68,69),('screen','Upper Screens',13,26)]
for label,name,a,b in rg:
    print('\n',label)
    cluster=defaultdict(list)
    for i in g[name]:
        v=m[i][0];lo,hi=v.min(0),v.max(0)
        if hi[2]<=a or lo[2]>=b or (label=='screen' and abs(v[:,0]).max()<6.34):continue
        cluster[i//100].append((i,lo,hi))
    for ids in cluster.values():
        print(len(ids),[ids[0][0],ids[-1][0]],np.min([k[1] for k in ids],axis=0).round(4),np.max([k[2] for k in ids],axis=0).round(4))
for label,box in [('aft roof',[[0,3.36,-67.7],[1.5,3.69,-63.25]]),('aft face',[[0,1.10,-66.4],[.66,2.52,-65.1]]),('bow deck',[[1,5.05,58.6],[2.75,5.9,60.6]]),('bow rim',[[2.20,5.02,59.50],[3.25,5.92,62.3]]),('bow pocket',[[1.20,3.72,60.78],[1.95,4.75,62.08]])]:
    lo,hi=np.array(box);ii=np.flatnonzero(np.all((T.min(1)<=hi)&(T.max(1)>=lo),axis=1))
    print('\n',label,len(ii))
    for j in ii:
        q=T[j]; n=H.unit(H.B.normal(q));print(j, q.round(3).tolist(),'n',n.round(2).tolist())
for name, x in [('v12','Grozovoi_V12.na'),('v14','Grozovoi_V14.na'),('v15','Grozovoi_V15.na')]:
    _,pp,gg=H.read(Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'/x)
    print(name,len(pp),Counter(k.get('id') for k in pp.values()),{k:len(v) for k,v in gg.items()})
    print('shared', {k:sum(i in p for i in v) for k,v in gg.items()})
