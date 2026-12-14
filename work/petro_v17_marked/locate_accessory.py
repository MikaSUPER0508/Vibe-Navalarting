from basis17 import *
from study import T, OB, MAT, split_components
rows=[]; candidates=[]
for name in np.unique(OB):
    ii=np.flatnonzero(OB==name)
    if len(ii)<16:continue
    for idx in split_components(T[ii],5):
        if not 16<=len(idx)<=600:continue
        ids=ii[idx];pts=T[ids].reshape(-1,3)
        if pts[:,1].min()<3:continue
        xy=pts[:,[0,2]];u,d,rot=np.linalg.svd(xy-xy.mean(0),full_matrices=False)
        r=np.c_[xy@rot.T,pts[:,1]]
        length,depth,high=np.ptp(r,axis=0)
        if not (.60<length<22 and .11<high<2.2 and .08<depth<3.5 and 4.2<length/high<19 and .26<depth/high<2.4):continue
        score=abs(np.log(length/high/8))*3+abs(np.log(depth/high/1.12))*2
        row=dict(name=str(name), faces=len(ids), bounds=np.round([pts.min(0),pts.max(0)],3), dim=np.round([length,depth,high],3), score=float(score),first_face=int(ids.min()))
        rows.append(row);candidates.append((pts,ids,rot))
order=np.argsort([r['score'] for r in rows])
arrays={}
for k,j in enumerate(order[:72]):
    pts,ids,rot=candidates[j];xyz=pts.reshape(-1,3);center=xyz.mean(0);xy=(xyz-center)[:,[0,2]]@rot.T
    arrays[str(k)]=np.c_[xy[:,0],xyz[:,1]-center[1],xy[:,1]].reshape(-1,3,3)
report_json('accessory_options.json',[rows[j] for j in order])
np.savez_compressed(D/'accessory_options.npz',**arrays)
print('choices',len(rows))
for k,j in enumerate(order[:23]):print(k,rows[j])

