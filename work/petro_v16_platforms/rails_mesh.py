from pathlib import Path
import sys
d=Path(__file__).resolve().parent;sys.path.insert(0,str(d.parent/'petro_v14_full_audit_20261121'))
from read_prefabs import *
env=UnityPy.load(str(GAME/'globalgamemanagers'),str(GAME/'resources.assets'))
data={};cov={};err={};read_meshes(find_records(env,{str(i) for i in range(1277,1281)}),data,cov,err)
np.savez_compressed(d/'rails.npz',**data)
for k in cov:print(k,data['v'+k].min(0),data['v'+k].max(0))

