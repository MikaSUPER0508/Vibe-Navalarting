from probe import *
from pathlib import Path
from select import region,bounds
vv=parts(tree(Path.home()/'Downloads/Schlieffen-V22.na')); old=parts(tree());sel=[(i,p) for i,p in vv.items() if i not in old and region(p,bounds(p)) and p.get('id') in ('701','0')]
for i,p in sel:
 m=v(p); tri=m[ng.F]; n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);n/=np.maximum(1.e-9,np.linalg.norm(n,axis=1)[:,None]); c=tri.mean(1); zface=(n[:,2]>.98)&(c[:,1]>22.5)&(c[:,1]<27)&(c[:,2]>20)&(c[:,2]<34)
 if zface.any():
  for z in np.unique(np.round(c[zface,2],2)):
   q=c[zface&(abs(c[:,2]-z)<.012)]
   print(i,round(float(z),3),np.round([q[:,0].min(),q[:,0].max(),q[:,1].min(),q[:,1].max()],2).tolist())

