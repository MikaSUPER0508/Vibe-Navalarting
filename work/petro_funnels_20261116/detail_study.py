from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'))
import numpy as np
s=np.load(D/'source.npz');v=s['v'];f=s['f'];c=np.load(D/'components.npz');ix=c['indices'][c['labels']==c['order'][0]];T=v[f[ix]];p=np.unique(T.reshape(-1,3),axis=0)
for name,z0 in [('front',0),('rear',-22.5)]:
    pp=p[(abs(p[:,0])<1.85)&(abs(p[:,2]-z0)<3.6)&(p[:,1]>19.1)&(p[:,1]<23)]
    print(name,'cowl verts',np.round(pp,4).tolist())
print('main component face mats',list(zip(*np.unique(s['materials'][ix],return_counts=True))))
# Main building horizontal surface levels and local floor footprints for rear.
cross=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);norm=cross/np.maximum(np.linalg.norm(cross,axis=1)[:,None],1e-20);cent=T.mean(1)
for lev in [6.306,8.556,10.0365,10.1865,11.8755,13.026]:
    k=(abs(norm[:,1])>.98)&(abs(cent[:,1]-lev)<.06)&(cent[:,2]<-8)
    print('building floor',lev,int(k.sum()),'bounds',np.round(T[k].reshape(-1,3).min(0),4) if k.any() else [],np.round(T[k].reshape(-1,3).max(0),4) if k.any() else [])
np.savez_compressed(D/'main_mesh.npz',v=v,f=f[ix],norm=norm)
