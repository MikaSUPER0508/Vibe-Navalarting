from render import *
c=Revision(K/'Schlieffen_V45.na').parts
pa={int(k):v for k,v in json.load(open('patches.json')).items()}
def check():
 worst=[]
 for i,(j,s,k) in pa.items():
  v,f=ng.mesh(c[i]);a,b=ng.mesh(p[j])
  assert c[i].get('ignorePhysics')=='true'
  assert np.max(abs((v[[2,3,6,7]]-v[[0,1,4,5]])[:,1:]))<1e-6
  b0=v[[0,1,4,5]]
  if (v[2,0]-v[0,0])*s<0:b0=v[[2,3,6,7]]
  # Check contact on the two triangles of the actual back face, including diagonal
  pts=np.vstack((b0,b0[[0,1,3]].mean(0),b0[[0,2,3]].mean(0),(b0[0]+b0[3])/2))
  from numpy.linalg import norm
  A,B,C=a[b].transpose(1,0,2);N=np.cross(B-A,C-A);N/=np.maximum(norm(N,axis=1)[:,None],1e-20)
  P=pts[:,None,:]
  dist=np.abs(np.sum((P-A)*N,axis=2))
  for U,V in [(A,B),(B,C),(C,A)]:
   d=V-U
   off=P-U
   t=np.sum(off*d,axis=2)/np.maximum(1e-20,(d*d).sum(1))
   outside=np.sum(np.cross(d,off)*N,axis=2)<-1e-10
   dist=np.where(outside,np.maximum(dist,norm(off-t.clip(0,1)[:,:,None]*d,axis=2)),dist)
  worst.append((float(dist.min(1).max()),i,j))
 print('gaps',sum(a>.001 for a,i,j in worst),sorted(worst,reverse=True)[:6])
 return worst
if __name__=='__main__':check()
