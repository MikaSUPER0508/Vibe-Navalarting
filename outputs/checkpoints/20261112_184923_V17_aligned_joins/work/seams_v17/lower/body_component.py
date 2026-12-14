from pathlib import Path
import sys,pickle,json,collections
import numpy as np
D=Path(__file__).parent;x=pickle.load((D/'source_triangles.pkl').open('rb'));v=x['v'];faces=x['faces'];ts=v[faces];n=np.cross(ts[:,1]-ts[:,0],ts[:,2]-ts[:,0]);ln=np.linalg.norm(n,axis=1);n/=np.maximum(ln[:,None],1e-20);lo=ts.min(1);hi=ts.max(1)
mask=(lo[:,0]>-7.3)&(hi[:,0]<7.3)&(lo[:,2]>-7)&(hi[:,2]<11.5)&(hi[:,1]>0)&(hi[:,1]<11.2)&(abs(n[:,1])<.8)&(ln>.00001)
edges=collections.defaultdict(list)
for i in np.where(mask)[0]:
 q=[tuple(t) for t in np.round(ts[i],4)]
 for a,b in zip(q,q[1:]+q[:1]):edges[tuple(sorted([a,b]))].append(int(i))
adj=collections.defaultdict(set)
for ids in edges.values():
 for a in ids:
  for b in ids:
   if a!=b and float(n[a]@n[b])>.65:adj[a].add(b)
todo=[1573,402,1671,2616];seen=set(todo)
while todo:
 a=todo.pop()
 for b in adj[a]:
  if b not in seen:seen.add(b);todo.append(b)
result=dict(triangles=sorted(seen),bounds=[ts[list(seen)].min((0,1)).tolist(),ts[list(seen)].max((0,1)).tolist()]);(D/'body_component.json').write_text(json.dumps(result,indent=2),'utf-8');print(len(seen),result['bounds'])
