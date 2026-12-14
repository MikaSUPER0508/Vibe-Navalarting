from pathlib import Path
import sys
import numpy as np

D = Path(__file__).resolve().parent
WORK = D.parents[1] / 'work'
sys.path[:0] = [str(WORK / 'petro_v14_full_audit_20261121'),
                str(WORK / 'petro_v25_detail' / 'cached_deps')]
from read_prefabs import GAME, UnityPy, find_records, read_meshes

if __name__ == '__main__':
    codes = {str(i) for i in range(800, 816)} | {'1148'}
    env = UnityPy.load(str(GAME / 'globalgamemanagers'), str(GAME / 'resources.assets'))
    data, coverage, errors = {}, {}, {}
    read_meshes(find_records(env, codes), data, coverage, errors)
    assert set(coverage) == codes, (coverage, errors)
    np.savez_compressed(D / 'Native_Meshes.npz', **data)
    for code in sorted(codes, key=int):
        v = data['v' + code]
        feet = np.unique(v[v[:, 1] < 0.012].round(5), axis=0)
        print(code, coverage[code], v.min(0).round(6), v.max(0).round(6),
              np.unique(feet[:,2]), np.unique(v[:,1].round(4))[:32])

