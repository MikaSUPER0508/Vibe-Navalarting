from pathlib import Path
import sys,json,collections
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'))
import numpy as np,trimesh
d=np.load(D/'hull_source.npz');m=trimesh.Trimesh(d['v'],d['f'][:,::-1],process=True)
counts=np.bincount(m.edges_unique_inverse);edges=m.edges_unique[counts==1];adj=collections.defaultdict(set)
for a,b in edges:adj[int(a)].add(int(b));adj[int(b)].add(int(a))
seen=set();rows=[]
for start in adj:
    if start in seen:continue
    nodes=[];stack=[start];seen.add(start)
    while stack:
        k=stack.pop();nodes.append(k)
        for j in adj[k]-seen:seen.add(j);stack.append(j)
    v=m.vertices[nodes];closed=all(len(adj[n])==2 for n in nodes)
    if closed:
        order=[start];prev=-1;k=start
        while True:
            cand=adj[k]-{prev};n=next(iter(cand))
            if n==start:break
            order.append(n);prev,k=k,n
        nodes=order;v=m.vertices[nodes]
    row=dict(id=len(rows),vertices=len(nodes),closed=closed,bounds=[v.min(0).tolist(),v.max(0).tolist()],points=v.tolist())
    rows.append(row)
(D/'source_boundaries.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),'utf-8')
print('BOUNDARIES',len(rows),'closed',sum(r['closed'] for r in rows),'edges',len(edges))
print('Sizes',collections.Counter(r['vertices'] for r in rows))
for r in sorted(rows,key=lambda r:-r['vertices'])[:20]:print({k:v for k,v in r.items() if k!='points'})
print('FACE_HEIGHTS',[(a,b,int(((m.triangles_center[:,1]>=a)&(m.triangles_center[:,1]<b)).sum())) for a,b in [(-10,0),(0,1),(1,1.6),(1.6,2),(2,4)]])
