from support_study import *
for cid in [96322,93108]:
 tt=v[f[B[cid]['ix']]];vv=np.unique(tt.reshape(-1,3).round(5),axis=0);c=vv.mean(0);_,_,a=np.linalg.svd(vv-c);t=(tt-c)@a.T;n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);area=np.linalg.norm(n,axis=1)/2;n/=area[:,None]*2
 rows=[]
 for i in np.argsort(-area)[:15]:print(cid,round(area[i],4),n[i].round(3).tolist(),np.round(t[i].mean(0),3))
