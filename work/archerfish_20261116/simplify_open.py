from pathlib import Path
import sys,json,collections
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'))
import numpy as np,trimesh,pyfqmr
d=np.load(D/'hull_source.npz');source=trimesh.Trimesh(d['v'],d['f'][:,::-1],process=True)
np.random.seed(11596);refpoints,_=trimesh.sample.sample_surface(source,10000)
rows=[]
for target in [7000,5500,4500]:
    q=pyfqmr.Simplify();q.setMesh(source.vertices,source.faces)
    q.simplify_mesh(target_count=target,aggressiveness=5,max_iterations=200,preserve_border=True,verbose=False)
    v,f,n=q.getMesh();m=trimesh.Trimesh(v,f,process=False)
    edges=m.edges_unique[np.bincount(m.edges_unique_inverse)==1];adj=collections.defaultdict(set)
    for a,b in edges:adj[int(a)].add(int(b));adj[int(b)].add(int(a))
    seen=set();loops=0
    for a in adj:
        if a in seen:continue
        stack=[a];seen.add(a);nodes=[]
        while stack:
            k=stack.pop();nodes.append(k)
            for j in adj[k]-seen:seen.add(j);stack.append(j)
        if all(len(adj[k])==2 for k in nodes):loops+=1
    pts,_=trimesh.sample.sample_surface(m,10000)
    def dist(points,mesh):return np.concatenate([trimesh.proximity.closest_point(mesh,p)[1] for p in np.array_split(points,10)])
    sd=dist(refpoints,m);md=dist(pts,source)
    row=dict(target=target,vertices=len(v),faces=len(f),boundary_edges=len(edges),closed_boundary_loops=loops,source_to_simplified_p95=float(np.percentile(sd,95)),source_to_simplified_max=float(max(sd)),simplified_to_source_p95=float(np.percentile(md,95)),simplified_to_source_max=float(max(md)),bounds=m.bounds.tolist())
    np.savez_compressed(D/f'open_reduced_{target}.npz',v=v,f=f,n=n)
    rows.append(row);print(json.dumps(row,indent=2))
(D/'open_simplification_study.json').write_text(json.dumps(rows,indent=2),'utf-8')
