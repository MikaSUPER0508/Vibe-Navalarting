from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'petro_v14_full_audit_20261121'))
sys.path.insert(0,str(D.parent/'petro_v25_detail'/'cached_deps'))
import numpy
import UnityPy
from read_prefabs import *
D=Path(__file__).resolve().parent
env=UnityPy.load(str(GAME/'globalgamemanagers'),str(GAME/'resources.assets'))
data={};coverage={};errors={}
types={str(j) for j in range(1513,1538)}
found=find_records(env,types)
read_meshes(found,data,coverage,errors)
np.savez_compressed(D/'parts.npz',**data)
for n in sorted(types):
    if n not in coverage:
        print(n,errors.get(n,'missing'))
    else:
        v=data['v'+n];print(n,coverage[n],v.min(0).round(6),v.max(0).round(6),found[n].m_Name)
