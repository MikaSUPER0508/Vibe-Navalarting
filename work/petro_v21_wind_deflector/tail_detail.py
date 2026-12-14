import importlib.util
from pathlib import Path
import sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'petro_wind_study'))
from fit_cap import *
lim0=[2.875,15.18,7.72]; lim1=[3.94,16.685,7.87]
t=M[np.all(M.min(1)>=np.array(lim0)-1e-6,axis=1)&np.all(M.max(1)<=np.array(lim1)+1e-6,axis=1)]
for j,tt in enumerate(t):
    ar=np.cross(tt[1]-tt[0],tt[2]-tt[0]);n=ar/max(np.linalg.norm(ar),1e-10)
    print(j,np.round(n,3).tolist(),tt.round(4).tolist())
_,_,by,_=read_parts(BASE)
print('NATIVE CURVED ENDS')
for i in list(range(15614,15641))+[16,187,214,640]:
    if i not in by:continue
    p=by[i];v,f=ng.mesh(p)
    print(i, v[:4].round(5).tolist(),v.min(0).round(5).tolist(),v.max(0).round(5).tolist())

