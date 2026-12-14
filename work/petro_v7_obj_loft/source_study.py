import source as S
import numpy as np
from shapely.ops import triangulate
from pathlib import Path
for z in [101.5,102.5,103.6,104.75,105.9,107.,108.]:
 d=S.deck(z);print('anchor',z,'deck',d,[(round(d-y,3),round(S.width(y,z),4)) for y in [d-.1,d-.35,d-1.25,d-2.3]])
for z in [-105.,-100.,-90.,-85.]:print('aft softening',z,[(y,round(S.width(y,z),4),round(S.fair_width(y,z)-S.width(y,z),4)) for y in [.5,.8,1.1,1.4,1.767,2.3,2.65]])
for y in [-8.0445,-7.8,-7.3,-6.4,-5.2,-3.8,-2.3,-.8,-.1]:
 a,b=S.stem_limits(y);print('underwater stem',y,b,S.width(y,b))
v=[];f=[];colors=[]
for r in S.RAW:
 g=r['poly'].intersection(S.CORE)
 for p in ([g] if g.geom_type=='Polygon' else [p for p in getattr(g,'geoms',[]) if p.geom_type=='Polygon']):
  for t in triangulate(p):
   if not p.covers(t.representative_point()) or t.area<1e-10:continue
   yz=np.array(t.exterior.coords)[:3];x=np.c_[yz,np.ones(3)]@np.r_[r['plane']];xyz=np.c_[x,yz]
   for side in [1,-1]:
    i=len(v);v.extend(xyz*[side,1,1]);f.append([i,i+1,i+2] if side==1 else [i+2,i+1,i]);colors.append(1 if yz[:,0].mean()>=.65 else 0)
np.savez_compressed(Path(__file__).parent/'source_mesh.npz',v=np.array(v),f=np.array(f),colors=np.array(colors))
