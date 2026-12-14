import sys
sys.path.insert(0,'../schlieffen_v4')
from survey import *
from sections import components
v,objs=read_obj(WORK/'Source.obj')
print(bounds(v))
for k,f in objs.items():
 t=v[f]
 if not ((t[:,:,2]<-125)&(t[:,:,2]>-134)&(t[:,:,1]<-1.4)&(abs(t[:,:,0])<3)).any():continue
 print(k,len(t),bounds(t.reshape(-1,3)))
 for n,a in enumerate(components(t)):
  b=a.reshape(-1,3)
  if b[:,2].min()<-125 and b[:,2].max()>-134 and b[:,1].min()<-1.4 and abs(b[:,0]).min()<3:
   print(n,len(a),bounds(b))
   np.save(k[0]+'_'+str(n)+'.npy',a)
