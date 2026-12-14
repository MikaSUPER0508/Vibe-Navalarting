from pathlib import Path
exec(Path('work/v24/base.py').read_text().split('tree=E.parse')[0])
from native_io import F,element
src=np.load('work/v23/compare.npz')['source']
def hits(t,y,z):
 yz=t[:,:,1:];u=yz[:,1]-yz[:,0];v=yz[:,2]-yz[:,0];d=np.array([y,z])-yz[:,0];det=u[:,0]*v[:,1]-u[:,1]*v[:,0];ok=abs(det)>1e-9;det[~ok]=1
 a=(d[:,0]*v[:,1]-d[:,1]*v[:,0])/det;b=(u[:,0]*d[:,1]-u[:,1]*d[:,0])/det
 ix=np.where(ok&(a>=0)&(b>=0)&(a+b<=1))[0]
 return [(round(float(t[i,0,0]+a[i]*(t[i,1,0]-t[i,0,0])+b[i]*(t[i,2,0]-t[i,0,0])),4),i) for i in ix]
if __name__=='__main__':
 for y in [16.55,19.15,21.65]:
  for z in [-4,-3,-2,-1,-.5,.05,.7,1.3,2]:
   h=hits(src,y,z); print(y,z,sorted(h)[:18])
