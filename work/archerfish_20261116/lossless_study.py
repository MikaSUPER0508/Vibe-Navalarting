from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'))
import numpy as np,trimesh,pyfqmr
d=np.load(D/'hull_source.npz');src=trimesh.Trimesh(d['v'],d['f'][:,::-1],process=True)
np.random.seed(11596);sp,_=trimesh.sample.sample_surface(src,15000)
rows=[]
for label,params in [('lossless_1e-6',dict(lossless=True,threshold_lossless=1e-6)),('lossless_1e-4',dict(lossless=True,threshold_lossless=1e-4)),('reduced_9000',dict(target_count=9000,aggressiveness=5)),('reduced_8000',dict(target_count=8000,aggressiveness=5))]:
    q=pyfqmr.Simplify();q.setMesh(src.vertices,src.faces);q.simplify_mesh(preserve_border=True,max_iterations=200,verbose=False,**params);v,f,n=q.getMesh();mesh=trimesh.Trimesh(v,f,process=False)
    mp,_=trimesh.sample.sample_surface(mesh,15000)
    def dist(a,b):return np.concatenate([trimesh.proximity.closest_point(b,p)[1] for p in np.array_split(a,15)])
    a,b=dist(sp,mesh),dist(mp,src)
    row=dict(label=label,vertices=len(v),faces=len(f),source_to_candidate_p95=float(np.percentile(a,95)),source_to_candidate_max=float(max(a)),candidate_to_source_p95=float(np.percentile(b,95)),candidate_to_source_max=float(max(b)),source_max_location=sp[np.argmax(a)].tolist(),candidate_max_location=mp[np.argmax(b)].tolist())
    np.savez_compressed(D/f'{label}.npz',v=v,f=f,n=n);rows.append(row);print(json.dumps(row,indent=2))
(D/'lossless_study.json').write_text(json.dumps(rows,indent=2),'utf-8')
