from pathlib import Path
import sys
d=Path(__file__).resolve().parent
sys.path.insert(0,str(d.parent/'petro_v14_full_audit_20261121'))
from read_prefabs import *
env=UnityPy.load(str(GAME/'globalgamemanagers'),str(GAME/'resources.assets'))
out={};coverage={};errors={}
read_meshes(find_records(env,{'1609','1248'}),out,coverage,errors)
assert set(coverage)=={'1609','1248'},errors
np.savez_compressed(d/'extra.npz',**out)
print(coverage)

