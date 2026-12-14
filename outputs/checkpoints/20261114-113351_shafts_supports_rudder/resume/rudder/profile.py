from pathlib import Path
import sys,json
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
D=Path(__file__).parent;s=json.loads((D/'inspection.json').read_text('utf-8'))['source'][0]
v=np.array(s['v']);f=np.array(s['f']);t=v[f]
polys=[Polygon(q[:,[2,1]]) for q in t if Polygon(q[:,[2,1]]).area>1e-10]
poly=unary_union(polys).buffer(0);shape=poly.simplify(.02,preserve_topology=True)
print('PROFILE',list(shape.exterior.coords));print('holes',[list(x.coords) for x in shape.interiors])
sections=[]
for y in [-10.5915,-10.53,-10.48,-10.33,-10.28,-10.02,-9.624,-8.8,-7.941,-7.7,-7.2555,-7.2105,-7.0155,-6.0,-4.8,-4.67,-4.6485,-4.3785,-4.281,-4.1265,-4.0245,-3.9225,-3.8595]:
 points=[]
 for a,b in [(0,1),(1,2),(2,0)]:
  q,r=t[:,a],t[:,b];low=np.minimum(q[:,1],r[:,1]);high=np.maximum(q[:,1],r[:,1]);mask=(low<=y+1e-8)&(high>=y-1e-8)&(abs(q[:,1]-r[:,1])>1e-10)
  q,r=q[mask],r[mask];u=(y-q[:,1])/(r[:,1]-q[:,1]);points.extend(q+(r-q)*u[:,None])
 if points:
  pts=np.unique(np.round(points,6),axis=0);row=dict(y=y,min_z=float(pts[:,2].min()),max_z=float(pts[:,2].max()),max_x=float(pts[:,0].max()),points=pts.tolist());sections.append(row)
  print(y,round(row['min_z'],4),round(row['max_z'],4),round(row['max_x'],4))
(D/'profile.json').write_text(json.dumps(dict(outline=list(shape.exterior.coords),holes=[list(x.coords) for x in shape.interiors],sections=sections),indent=2),'utf-8')
