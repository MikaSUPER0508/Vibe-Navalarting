from support_study import *
for cid in [96322,93108]:
 vv=np.unique(np.round(v[f[B[cid]['ix']]].reshape(-1,3),5),axis=0);c=vv.mean(0);_,_,a=np.linalg.svd(vv-c);q=(vv-c)@a.T
 for side in [-1,1]:
  ring=q[q[:,0]*side>0];coef=np.linalg.lstsq(np.c_[ring[:,1:],np.ones(len(ring))],ring[:,0],rcond=None)[0];print(cid,side,'fit',coef,'residual',np.max(abs(np.c_[ring[:,1:],np.ones(len(ring))]@coef-ring[:,0])))
