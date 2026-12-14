from pathlib import Path
import numpy as np,json
D=Path('work/petro_20261114');d=np.load(D/'source.npz');v=d['v'];f=d['f'];C=json.loads((D/'components.json').read_text());B={r['id']:r for r in C}
for cid in [93775,92438,97874,92225,96322,93108,92155,91838]:
 vv=np.unique(np.round(v[f[B[cid]['ix']]].reshape(-1,3),5),axis=0);c=vv.mean(0);_,s,a=np.linalg.svd(vv-c);q=(vv-c)@a.T;print(cid,'axes',a.round(5).tolist(),'sizes',np.ptp(q,axis=0).round(4),'verts',len(vv))
