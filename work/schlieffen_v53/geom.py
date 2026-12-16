import numpy as np
def touch(a,b,eps=.00095):
 # triangle plane separation and all edge cross products, including coplanar edge normals
 if len(a)>len(b):a,b=b,a
 bl=b.min(1);bh=b.max(1)
 for start in range(0,len(a),48):
  q=a[start:start+48]
  ii,jj=np.where(((q.min(1)[:,None]-eps<=bh)&(q.max(1)[:,None]+eps>=bl)).all(2))
  if not len(ii):continue
  A=q[ii];B=b[jj]
  X=np.roll(A,1,axis=1)-A;Y=np.roll(B,1,axis=1)-B
  u=np.cross(X[:,0],X[:,1])[:,None];w=np.cross(Y[:,0],Y[:,1])[:,None]
  dirs=np.concatenate([u,w,np.cross(X[:,:,None],Y[:,None,:]).reshape(len(X),9,3),np.cross(u,X),np.cross(w,Y)],axis=1)
  pa=dirs@A.transpose(0,2,1);pb=dirs@B.transpose(0,2,1)
  if (np.maximum(pa.min(2)-pb.max(2),pb.min(2)-pa.max(2))<=eps*np.linalg.norm(dirs,axis=2)+1e-14).all(1).any():return True
 return False
