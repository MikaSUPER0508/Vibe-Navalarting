from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'petro_v14_full_audit_20261121'))
sys.path.insert(0,str(D/"cached_deps"))
import numpy
import UnityPy
from read_prefabs import *
D=Path(__file__).resolve().parent
env=UnityPy.load(str(GAME/'globalgamemanagers'),str(GAME/'resources.assets'))
data={};coverage={};errors={}
types={str(j) for j in [708,826,827,*range(355,364),*range(1090,1095),*range(795,811),709]}
read_meshes(find_records(env,types),data,coverage,errors)
del env
for name in ['soviet radar set.namod','soviet director set.namod']:
    f=next(GAME.parents[2].glob('workshop/content/842780/*/'+name),None)
    if f:
        env=UnityPy.load(str(f))
        got=find_records(env,{'1940065','1940066','1940067','1940015','1950213'})
        read_meshes(got,data,coverage,errors)
        del env
np.savez_compressed(D/'stock.npz',**data)
for n in sorted(types|coverage.keys()):
    if n not in coverage:
        print(n,errors.get(n,'missing'))
    else:
        v=data['v'+n];print(n,coverage[n],v.min(0).round(6),v.max(0).round(6))


