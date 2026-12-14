from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D/'_deps'))
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
s=np.load(D/'source.npz'); v=s['v']; f=s['f']; materials=s['materials']; ix=np.where(s['objects']=='rsc043_petropavlovsk_1957_midback_220')[0]
u,inv=np.unique(np.round(v[f[ix]].reshape(-1,3),6),axis=0,return_inverse=True); ff=inv.reshape(-1,3)
row=np.r_[ff[:,0],ff[:,1],ff[:,2]]; col=np.r_[ff[:,1],ff[:,2],ff[:,0]]
_,labels=connected_components(coo_matrix((np.ones(len(row)),(row,col)),shape=(len(u),len(u))),directed=False)
fl=labels[ff[:,0]]; ids,counts=np.unique(fl,return_counts=True); order=ids[np.argsort(-counts)]
records=[]
for rank,lab in enumerate(order):
    fi=ix[fl==lab]; pts=v[f[fi]].reshape(-1,3)
    rec=dict(rank=rank,label=int(lab),faces=len(fi),lo=pts.min(0).tolist(),hi=pts.max(0).tolist(),materials=list(np.unique(materials[fi])))
    records.append(rec)
    if rank<80:print(rank,int(lab),len(fi),np.round(pts.min(0),3),np.round(pts.max(0),3))
np.savez_compressed(D/'components.npz',indices=ix,labels=fl,order=order)
(D/'components.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
