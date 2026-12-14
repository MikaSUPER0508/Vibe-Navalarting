from pathlib import Path
import sys
d=Path(__file__).resolve().parent
sys.path.insert(0,str(d.parent/'petro_wind_study'))
from fit_cap import *
from probe import vec
_,ship,by,g=read_parts(BASE)
for i,p in by.items():
    v0=vec(p)
    if p.get('id') not in ('0','701') or not (15<v0[1]<17.3 and abs(v0[0])<6 and 5.5<v0[2]<10.):continue
    v,f=ng.mesh(p);lo,hi=v.min(0),v.max(0)
    if abs(v0[0])>3.3 and v0[2]>7.55 and 15.7<v0[1]<16.4:
        print(i,[k for k,x in g.items() if i in x], 'P',v0.round(4),lo.round(5),hi.round(5),v[:4].round(5).tolist())

