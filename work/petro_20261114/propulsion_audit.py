from pathlib import Path
import sys,json,numpy as np,trimesh
sys.path.insert(0,str(Path(__file__).parents[1]/'tools'));import native_io as N
D=Path(__file__).parent;d=np.load(D/'source.npz');V=d['v'];F=d['f'];C={r['id']:r for r in json.loads((D/'components.json').read_text('utf8'))};P=json.loads((D/'parts.json').read_text('utf8'))
def distance(points,v,f):
 m=trimesh.Trimesh(v,f,process=False);out=[]
 for k in range(0,len(points),64):out.extend(trimesh.proximity.closest_point_naive(m,points[k:k+64])[1])
 return np.array(out)
out=[]
for cid in [91833,91838,92221,92225,96322,96459,93108,93138,92143,92155]:
 pp=[p for p in P if p.get('source_component')==cid];vv=np.vstack([p['v'] for p in pp]);ff=np.vstack([N.F+8*k for k in range(len(pp))]);s=V[F[C[cid]['ix']]];points=np.vstack((s.reshape(-1,3),s.mean(1)));err=distance(points,vv,ff)
 row=dict(source_component=cid,parts=len(pp),source_to_native_max_surface_distance_m=float(err.max()),source_to_native_p95_surface_distance_m=float(np.quantile(err,.95)));out.append(row);print(row,flush=True)
report=json.loads((D/'build_report.json').read_text('utf8'));axes=[]
for side,ids in [(1,[97874,92438]),(-1,[97891,92444])]:
 refs=[s for s in report['shaft_reference'] if s['source_component'] in ids];base=next(s for s in refs if s['source_component']==ids[0]);a=np.array(base['rings'][0]['center']);b=np.array(base['rings'][-1]['center']);u=(b-a)/np.linalg.norm(b-a);off=[]
 for s in refs:
  for q in s['rings']:
   p=np.array(q['center']);off.append(float(np.linalg.norm(np.cross(p-a,u))))
 axes.append(dict(side=side,axis_a=a.tolist(),axis_b=b.tolist(),maximum_fitted_coaxial_error_m=max(off)));assert max(off)<1e-7
(D/'propulsion_audit.json').write_text(json.dumps(dict(supports=out,shafts=axes),ensure_ascii=False,indent=2),'utf8')
