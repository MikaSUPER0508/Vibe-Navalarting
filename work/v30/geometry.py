from pathlib import Path
exec(Path('work/v24/base.py').read_text().split('tree=E.parse')[0])
from native_io import F,element,volume
import json
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
from shapely.geometry import Polygon,LineString,Point,MultiPoint
from shapely.ops import unary_union,polygonize
src=np.load('work/v23/compare.npz')['source']
def section(y):
 seg=[]
 for t in src[(src[:,:,1].min(1)<y)&(src[:,:,1].max(1)>y)]:
  points=[]
  for a,b in zip(t,np.roll(t,1,axis=0)):
   if (a[1]-y)*(b[1]-y)<0:points.append(np.round((a+(b-a)*(y-a[1])/(b[1]-a[1]))[[0,2]],4))
  if len(points)==2 and np.linalg.norm(points[0]-points[1])>.00002:seg.append(LineString(points))
 contours=list(polygonize(unary_union(seg)))
 return max(contours,key=lambda p:p.area)
if __name__=='__main__':
 for y in [4.051,7.7354,8.511,9.3194,10.1413]:
  p=section(y);print(y,p.area,p.bounds,len(p.exterior.coords))
