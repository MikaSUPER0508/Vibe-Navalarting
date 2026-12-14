from pathlib import Path
import sys,json,numpy as np,trimesh,hashlib
D=Path(__file__).parent;S=D.parent/'petro_20261114';sys.path.insert(0,str(D.parent/'tools'));import native_io as N
d=np.load(S/'source.npz');V=d['v'];F=d['f'];C={r['id']:r for r in json.loads((S/'components.json').read_text('utf8'))};P=json.loads((D/'parts.json').read_text('utf8'));report=[]
for cid in [93775,94317,96322,96459,93108,93138]:
 pp=[p for p in P if p.get('source_component')==cid]
 vv=np.vstack([p['v'] for p in pp]);ff=np.vstack([N.F+8*k for k in range(len(pp))]);m=trimesh.Trimesh(vv,ff,process=False);t=V[F[C[cid]['ix']]];points=np.vstack((t.reshape(-1,3),t.mean(1)));err=[]
 for k in range(0,len(points),64):err.extend(trimesh.proximity.closest_point_naive(m,points[k:k+64])[1])
 err=np.array(err);r=dict(source_component=cid,native_parts=len(pp),source_to_native_max_surface_distance_m=float(err.max()),source_to_native_p95_surface_distance_m=float(np.quantile(err,.95)));report.append(r);print(r,flush=True)
out=dict(sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),parts=json.loads((D/'build_report.json').read_text('utf8'))['propulsion_parts'],source_sample_checks=report,game_runtime_test=False)
(D/'propulsion_audit.json').write_text(json.dumps(out,indent=2),'utf8')
