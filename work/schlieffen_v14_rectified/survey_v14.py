from pathlib import Path
import sys,json
import numpy as np
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/"schlieffen_v13_matched"))
from base import *
from inspect_inputs import source,cut,crossings
from verify import triangles
p=here/"Input_Marked_V13.na"
_,p,g,m=read_full(p)
j=json.loads((here.parent/"schlieffen_v13_matched"/"build.json").read_bytes())
print("main",len(p))
src=source()
for k,t in src.items():
    if not k.startswith("bow_1"):
        continue
    c=t.reshape(-1,3);lo=c.min(0);hi=c.max(0)
    if hi[2]>141.6 and hi[1]>9.18 and lo[1]<10.3:
        print('tip',k,len(t),lo.round(4),hi.round(4))
shell=g[HULL]+g[FLOOR]+g[RIM]+g[WOOD]
for z in (91.66,93.195,94.73,96.265,97.8,99.2,102.,103.3333,104.6667,106,107.38,108.71,110.,114.):
    bounds=[]
    for y in (2.81,3.0775,4.28,5.39,5.49,5.50):
        data=[]
        for i in shell:
            v=m[i][0]
            if v[:,2].min()>z+.0002 or v[:,2].max()<z-.0002 or v[:,1].min()>y+.0002 or v[:,1].max()<y-.0002:
                continue
            k=np.flatnonzero((abs(v[:,1]-y)<.00018)&(abs(v[:,2]-z)<.0002)&(v[:,0]>0.))
            if len(k):
                x=float(max(v[k,0]))
                if x>1.:
                    data.append((i,round(x,4),round(v[:,1].min(),4),round(v[:,1].max(),4)))
        if data:
            bounds.append((y,data))
    print(z,bounds)
aft=[i for i,(tag,role) in V11_BUILD['new'].items() if '艉中线' in role]
print('aft roles',[(i,r) for i,(g,r) in V11_BUILD['new'].items() if '艉中线' in r and (r.endswith(('整件环口','整件贯通内管')) or int(i) in range(5991,5999))])

