from pathlib import Path
import sys,json
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
import numpy as np
from shapely.geometry import Polygon,LineString
from shapely.ops import unary_union
D=Path(__file__).parent;s=json.loads((D/'inspection.json').read_text())['source'][0];v=np.array(s['v']);t=v[np.array(s['f'])]
poly=unary_union([Polygon(q[:,[2,1]]) for q in t if Polygon(q[:,[2,1]]).area>1e-10]).buffer(0)
out=[]
for z in [-134.7195,-134.4435,-133.7115,-132.513,-130.0995,-128.8275,-127.905,-126.0045,-125.5725]:
 cut=poly.intersection(LineString([[z,-12],[z,0]]));parts=list(cut.geoms) if hasattr(cut,'geoms') else [cut];intervals=[]
 for part in parts:
  if part.geom_type!='LineString' or part.is_empty:continue
  ys=np.array(part.coords)[:,1];intervals.append([float(ys.min()),float(ys.max())])
 points=[]
 for a,b in [(0,1),(1,2),(2,0)]:
  q,r=t[:,a],t[:,b];low=np.minimum(q[:,2],r[:,2]);high=np.maximum(q[:,2],r[:,2]);mask=(low<=z+1e-8)&(high>=z-1e-8)&(abs(q[:,2]-r[:,2])>1e-10)
  q,r=q[mask],r[mask];u=(z-q[:,2])/(r[:,2]-q[:,2]);points.extend(q+(r-q)*u[:,None])
 pts=np.array(points);widths=[]
 for a,b in intervals:
  ps=pts[(pts[:,1]>=a-1e-6)&(pts[:,1]<=b+1e-6)] if len(pts) else np.empty((0,3));widths.append(float(abs(ps[:,0]).max()) if len(ps) else .005)
 row=dict(z=z,intervals=intervals,widths=widths);out.append(row);print(row)
(D/'zsections.json').write_text(json.dumps(out,indent=2),'utf-8')
