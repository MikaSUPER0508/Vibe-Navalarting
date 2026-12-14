from v24_common import *
from collections import defaultdict
from shapely.geometry import MultiPoint
arr=primary_src(); q=arr
sel=q[(q[:,:,2].min(1)<-108.9)&(q[:,:,2].max(1)>-123.26)&(q[:,:,0].max(1)>4)&(q[:,:,1].max(1)>3)&(q[:,:,1].min(1)<5.6)]
print('SRC')
for n,t in enumerate(sel):
 v=np.round(t,4);print(n,v.tolist())
print('local pieces')
for i,p in ps.items():
 if p.get('id')!='701':continue
 v=mesh(p)[0];lo,hi=v.min(0),v.max(0)
 if -124<hi[2] and lo[2]<-109 and lo[1]<5.6 and hi[1]>2.8 and p.find('color').get('hex')!='FFFFFF':
  print(i,next((k for k,v in g.items() if i in v),'_'),p.find('color').get('hex'),lo.round(3).tolist(),hi.round(3).tolist())
print('platform level')
for gun in (8812,8814):
 x,y,z=partinfo(gun)[-1]
 for i,p in ps.items():
  m=mesh(p)
  if m is None:continue
  v=m[0];lo,hi=v.min(0),v.max(0)
  if lo[2]<z+4 and hi[2]>z-4 and lo[0]<x+2 and hi[0]>x-2 and y-1.5<hi[1]<y+.75:
   print(gun,i,[k for k,u in g.items() if i in u],p.find('color').attrib,lo.round(2).tolist(),hi.round(2).tolist())
print('metadata aft')
a=json.load(open('work/工作07_5000/aft/manifest.json'));print({k:(len(v),sum(i in ps for i in v),v[:3]) for k,v in a['parts'].items()})

