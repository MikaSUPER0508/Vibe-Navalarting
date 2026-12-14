from pathlib import Path
import sys
import numpy as np

D = Path(__file__).resolve().parent
WORK = D.parents[1] / 'work'
sys.path[:0] = [str(WORK/'petro_v14_full_audit_20261121'),
                str(WORK/'petro_v25_detail'/'cached_deps')]
from read_prefabs import GAME, UnityPy, find_records, read_meshes

if __name__=='__main__':
    codes = {str(i) for i in (10,172,174,175,887,1063,1064,1065,1066,1067,1239,1240)}
    env = UnityPy.load(str(GAME/'globalgamemanagers'), str(GAME/'resources.assets'))
    data,coverage,errors = {},{},{}
    read_meshes(find_records(env,codes),data,coverage,errors)
    assert set(coverage) == codes, (coverage,errors)
    np.savez_compressed(D/'Bollard_Meshes.npz',**data)
    for code,(v,f) in coverage.items():
        nodes = data['v'+code]
        low = nodes[nodes[:,1] < nodes[:,1].min()+.001]
        upper = nodes[nodes[:,1] > nodes[:,1].min()+.65*np.ptp(nodes[:,1])]
        print(code,v,f, 'floor', low.min(0).round(5),low.max(0).round(5),
              'top', upper.min(0).round(5),upper.max(0).round(5))

