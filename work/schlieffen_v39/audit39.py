from common39 import *
from shapely import LineString,Point
r=Revision(blue)
src=source_hull()
def segments(t,y):
 a=t[(t[:,:,1].min(1)<y)&(t[:,:,1].max(1)>y)]
 if not len(a):return np.empty((0,2,2))
 b=np.roll(a,1,axis=1)
 mask=(a[:,:,1]<y)!=(b[:,:,1]<y)
 a,b=a[mask],b[mask]
 return (a+(b-a)*((y-a[:,1])/(b[:,1]-a[:,1]))[:,None])[:,[0,2]].reshape(-1,2,2)
def railends(x):
 h={1293:1,1294:2,1295:5}[int(x.get('id'))]
 return stock(x,np.array([[0.,0,-h],[0.,0,h]]))[:,[0,2]]
def side(i):return (10179<=i<=10238 or 11867<=i<=11910)
if __name__=='__main__':
 t=np.concatenate(list(src.values()))
 # Continuous plating produces vertical surfaces spanning more than one rail.
 t=t[np.ptp(t[:,:,1],axis=1)>.43]
 out={}
 for i,x in r.parts.items():
  if x.get('id') not in ['1293','1294','1295'] or side(i):continue
  X,y,Z=xyz(x)
  ab=railends(x)
  line=LineString(ab)
  t0=t[(t[:,:,0].max(1)>ab[:,0].min()-.7)&(t[:,:,0].min(1)<ab[:,0].max()+.7)&(t[:,:,2].max(1)>ab[:,1].min()-.7)&(t[:,:,2].min(1)<ab[:,1].max()+.7)]
  ratios=[]
  for dy in [.21,.49,.73]:
   seg=segments(t0,y+dy)
   walls=unary_union([LineString(s) for s in seg if LineString(s).length>.025])
   ratios.append([round(line.intersection(walls.buffer(dist)).length/line.length,3) for dist in [.09,.22,.4]])
  out[i]=[ab.tolist(),ratios]
  if X>-.001:print(i,round(y,2),ab.round(2).tolist(),np.mean(ratios,axis=0).round(2))
 report('rail_survey',out)
