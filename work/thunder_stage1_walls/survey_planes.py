from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'thunder_stage1'))
from build import V,C
from meshops import normal,unit
import numpy as np
from collections import defaultdict
import shapely
print('shapely',shapely.__version__)
KEYS=['midfront0','midfront118','midfront2','midfront5','midback1','midback103','midback90','stern12','midback2','midfront3','midback3','bow1']
for k in KEYS:
    t=V[C[k]]
    n=normal(t)
    area=np.linalg.norm(n,axis=1)/2
    nor=-unit(n)
    g=defaultdict(list)
    for i,q in enumerate(nor):
        if area[i]>.001:
            label=tuple(np.round(q,1))
            g[label].append(i)
    print(k,'n',len(n),'area',round(area.sum(),2),'bounds',t.min((0,1)).round(3),t.max((0,1)).round(3))
    print([(tuple(float(x) for x in q),len(ix),round(area[ix].sum(),2)) for q,ix in sorted(g.items(),key=lambda p:-area[p[1]].sum())[:15]])
    for q,ix in sorted(g.items(),key=lambda p:-area[p[1]].sum())[:4]:
        if abs(q[0])>.97 or abs(q[1])>.97 or abs(q[2])>.97:
            axis=np.argmax(np.abs(q))
            hist=defaultdict(float)
            for i in ix:
                val=round(t[i,:,axis].mean(),2);hist[val]+=area[i]
            print(' plane',q,sorted(((x,round(s,2)) for x,s in hist.items()),key=lambda z:-z[1])[:14])


