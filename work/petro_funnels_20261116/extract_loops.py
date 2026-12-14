from pathlib import Path
import sys,json,collections
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'))
import numpy as np
from scipy.spatial import ConvexHull
s=np.load(D/'main_mesh.npz');v=s['v'];f=s['f'];u,inv=np.unique(np.round(v[f].reshape(-1,3),6),axis=0,return_inverse=True);ff=inv.reshape(-1,3)
adj=collections.defaultdict(set)
for tri in ff:
    for a,b in zip(tri,np.roll(tri,-1)):adj[int(a)].add(int(b));adj[int(b)].add(int(a))
p=u[(abs(u[:,1]-18.717)<1e-6)&(abs(u[:,2])<3.5)]
h=ConvexHull(p[:,[0,2]]);base=p[h.vertices]
out=[]
for p in base:
    j=np.where(np.linalg.norm(u-p,axis=1)<1e-6)[0][0];path=[u[j].tolist()]
    for step in range(8):
        cand=[k for k in adj[j] if abs(u[k,0]-u[j,0])<1e-6 and u[k,1]>u[j,1]+.02 and abs(u[k,2]-u[j,2])<1.5]
        if not cand:break
        j=min(cand,key=lambda k:np.linalg.norm(u[k]-u[j]));path.append(u[j].tolist())
    out.append(path)
print('base count',len(base),'paths lengths',[len(a) for a in out])
for path in out[::3]:print(np.round(path,5).tolist())
(D/'cowl_paths.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
