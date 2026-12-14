from pathlib import Path
import sys,json,itertools,collections,numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
import source as S
P=json.loads((D/'parts.json').read_text('utf8'));corners=np.array(list(itertools.product([0,1],repeat=3)))[:,::-1];bad=[];angles=[];projections=[]
for p in P:
 v=np.array(p['v']);values=[]
 for point in itertools.product([.05,.5,.95],repeat=3):
  jac=[]
  for k in range(3):
   weights=np.prod([np.where(corners[:,j]==1,point[j],1-point[j]) for j in range(3) if j!=k],axis=0)*np.where(corners[:,k]==1,1,-1);jac.append(weights@v)
  values.append(np.linalg.det(jac))
 if min(values)<-1e-6 and max(values)>1e-6:bad.append(dict(id=p['instanceId'],station=p.get('station'),level=p.get('level'),bounds=[v.min(0).tolist(),v.max(0).tolist()],det=[min(values),max(values)]))
 if p['zone']!='coherent_hull':continue
 ts=v[N.F[[6,7]]];nn=np.cross(ts[:,1]-ts[:,0],ts[:,2]-ts[:,0]);ll=np.linalg.norm(nn,axis=1)
 if min(ll)>max(ll)*.01:angles.append(dict(angle=float(np.degrees(np.arccos(np.clip(nn[0]@nn[1]/max(np.prod(ll),1e-12),-1,1)))),id=p['instanceId'],station=p.get('station'),level=p.get('level')))
 for t in ts:
  poly=Polygon(t[:,[1,2]])
  if poly.area>1e-9:projections.append(poly)
u=unary_union(projections);missing=S.CORE.difference(u);excess=u.difference(S.CORE)
out=dict(folds=bad,projection_overlap_area=sum(p.area for p in projections)-u.area,missing_projection_area=missing.area,excess_projection_area=excess.area,worst_warp=sorted(angles,key=lambda p:p['angle'],reverse=True)[:25])
(D/'preliminary.json').write_text(json.dumps(out,indent=2),'utf8');print(json.dumps(out,indent=2))
