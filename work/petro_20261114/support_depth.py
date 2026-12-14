from support_study import *
for cid in [96322,93108]:
 vv=np.unique(np.round(v[f[B[cid]['ix']]].reshape(-1,3),5),axis=0);c=vv.mean(0);_,_,a=np.linalg.svd(vv-c);q=(vv-c)@a.T
 print(cid,sorted(__import__('collections').Counter(np.round(q[:,2],3)).items()))
 print(np.round(q,3).tolist())
