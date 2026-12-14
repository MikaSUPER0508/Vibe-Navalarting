from pathlib import Path
import json,sys,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[3];D=Path(__file__).parent
sys.path.insert(0,str(R/'work/tools'));from native_io import read701,F
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs');from shapely.geometry import Polygon,Point
caps=json.loads((D/'source_cap_faces.json').read_text('utf8'));rings={int(k):Polygon(q) for k,q in json.loads((D/'rings.json').read_text('utf8')).items()};patch=json.loads((D/'patch.json').read_text('utf8'));summary=json.loads((D/'summary.json').read_text('utf8'))
nodes={int(e.get('instanceId')):e for e in E.parse(D/'upper_candidate.na').findall('./ship/part')};support=[]
for i in [1413,1414,1242,1243,1244,1245,1246,1247,1248]:
 v=read701(nodes[i]);t=v[F];n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);length=np.linalg.norm(n,axis=1);n=n[length>1e-10]/length[length>1e-10,None];b=np.sum(t[length>1e-10,0]*n,axis=1);support.append((i,n,b))
rows=[];miss=[]
for layer in caps:
 tier=layer['tier']
 if tier>2:continue
 for face in layer['faces']:
  q=np.array(face['v']);side=1 if q[:,0].mean()>0 else -1;inner=q-np.array([side*.8,0,0]);pts=np.r_[inner,inner.mean(0)[None]];good=[]
  for point in pts:
   xz=np.array([point[0]*side,point[2]]);inside=rings[tier].buffer(.0002).covers(Point(xz))
   backing=[i for i,n,b in support if (n@point-b).max()<.0002]
   good.append(bool(inside or backing))
  row=dict(tier=tier,source_triangle=face['triangle'],samples=len(pts),connected_samples=sum(good),all_inner_sweep_samples_join_core_or_existing_wall=all(good));rows.append(row)
  if not all(good):miss.append(row)
report=dict(passed=not miss,sha256=summary['sha256'],method='Original cap face shared vertices swept 0.8m on a common inward axis; all inner vertices and centroids must join source-ring core or preexisting front/window-room solids',cap_faces_checked=len(rows),samples_checked=sum(r['samples'] for r in rows),unconnected_faces=miss,rows=rows,game_runtime_test=False)
(D/'join_proof.json').write_text(json.dumps(report,indent=2),'utf8');print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
