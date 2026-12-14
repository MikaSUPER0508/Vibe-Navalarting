"""Dissolve true coplanar faces; keep holes and concave source outlines."""
from pathlib import Path
import numpy as np,json,collections
from shapely.geometry import Polygon
from shapely.ops import unary_union
import shapely
D=Path(__file__).parent;d=np.load(D/'source.npz');V=d['v'];F=d['f'];C=json.loads((D/'components.json').read_text('utf8'))
def planar_pieces(ix):
 T=V[F[ix]];cross=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);area=np.linalg.norm(cross,axis=1)/2
 good=area>1e-7;T=T[good];area=area[good];norm=cross[good]/(2*area[:,None]);parent=np.arange(len(T));edge=collections.defaultdict(list)
 def root(i):
  while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
  return i
 # Shared source edge and agreement of all vertices with the neighbor's plane.
 for i,t in enumerate(T):
  for a,b in zip(t,np.roll(t,-1,axis=0)):
   key=tuple(sorted((tuple(np.round(a,4)),tuple(np.round(b,4)))))
   for j in edge[key]:
    if abs(norm[i]@norm[j])>.99995 and max(abs((t-T[j,0])@norm[j]))<.003 and max(abs((T[j]-t[0])@norm[i]))<.003:
     a0,b0=root(i),root(j);parent[b0]=a0
   edge[key].append(i)
 groups=collections.defaultdict(list)
 for i in range(len(T)):groups[root(i)].append(i)
 result=[];maxerror=0.
 for ids in groups.values():
  ts=T[ids];n=norm[ids[np.argmax(area[ids])]];origin=ts.reshape(-1,3).mean(0)
  # Reject accumulated drift across a shallow curved surface.
  err=float(max(abs((ts.reshape(-1,3)-origin)@n)));maxerror=max(maxerror,err)
  batches=[ids] if err<.006 else [[i] for i in ids]
  for batch in batches:
   ts=T[batch];n=norm[batch[np.argmax(area[batch])]];o=ts.reshape(-1,3).mean(0);u=ts[0,1]-ts[0,0];u=u-n*(u@n);u/=np.linalg.norm(u);w=np.cross(n,u)
   polys=[Polygon(np.c_[(t-o)@u,(t-o)@w]) for t in ts];union=unary_union(polys,grid_size=.00001) if False else shapely.union_all(polys,grid_size=.00001)
   pp=[union] if union.geom_type=='Polygon' else list(union.geoms)
   for p in pp:
    p=p.simplify(.0015,preserve_topology=True)
    if p.area<1e-7:continue
    xy=np.array(p.exterior.coords)[:-1]
    if len(xy)<=4 and not p.interiors:pieces=[p]
    else:
     pieces=list(shapely.constrained_delaunay_triangles(p).geoms)
     # Merge adjacent triangles into valid convex quadrilaterals.
     active={i:q for i,q in enumerate(pieces)};at=collections.defaultdict(set)
     for i,q in active.items():
      co=list(q.exterior.coords)[:-1]
      for a,b in zip(co,co[1:]+co[:1]):at[tuple(sorted((tuple(a),tuple(b))))].add(i)
     for ids2 in at.values():
      if len(ids2)!=2:continue
      a,b=sorted(ids2)
      if a not in active or b not in active:continue
      merged=active[a].union(active[b]).simplify(.00002)
      if merged.geom_type=='Polygon' and not merged.interiors and len(merged.exterior.coords)<=5 and merged.convex_hull.area-merged.area<1e-6:active[a]=merged;del active[b]
     pieces=list(active.values())
    for q in pieces:
     xy=np.array(q.exterior.coords)[:-1]
     if len(xy)==3:xy=np.vstack((xy,xy[-1]))
     assert len(xy)==4
     result.append((o+xy[:,0,None]*u+xy[:,1,None]*w,n))
 return result,maxerror
if __name__=='__main__':
 stats=[]
 for cid in [24123,24235,24285,25330,25025,30252,26904,26001,24911,26332,27158,25738,91833,93775]:
  r=next(r for r in C if r['id']==cid);p,e=planar_pieces(r['ix']);print(cid,r['faces'],'->',len(p),'err',e,flush=True);stats.append([cid,r['faces'],len(p),e])
 (D/'panel_study.json').write_text(json.dumps(stats),'utf8')
