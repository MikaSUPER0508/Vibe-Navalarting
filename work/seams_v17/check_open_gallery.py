from pathlib import Path
import sys,json,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sys.path.insert(0,str(R/'work/tools'));from native_io import read701,F
s=json.loads((D/'summary.json').read_text('utf-8'));table=[]
for e in E.parse(s['file']).findall('./ship/part'):
 if e.get('id')!='701':continue
 v=read701(e);n=[];b=[]
 if v[:,1].max()<22.4 or v[:,1].min()>22.7:continue
 for t in v[F]:
  normal=np.cross(t[1]-t[0],t[2]-t[0]);length=np.linalg.norm(normal)
  if length>1e-10:n.append(normal/length);b.append(t[0]@(normal/length))
 table.append((int(e.get('instanceId')),v.min(0),v.max(0),np.array(n),np.array(b)))
faces=json.loads((D/'uppermost_source_slopes.json').read_text('utf-8'));rows=[]
for face in faces:
 q=np.array(face['v']);n=np.array(face['normal']);center=q.mean(0)
 if face['area']<.1 or not (-.31<n[1]<-.28) or not (22.4<center[1]<22.6):continue
 p=center-np.array([.06 if center[0]>0 else -.06,0,0]);hits=[]
 for i,lo,hi,n,b in table:
  if np.any(p<lo-1e-5) or np.any(p>hi+1e-5):continue
  if (n@p-b).max()<-.00002:hits.append(i)
 rows.append(dict(source_triangle=face['triangle'],point=p.tolist(),solid_blockers=hits))
result=dict(passed=all(not p['solid_blockers'] for p in rows),sha256=s['sha256'],opening_probes=len(rows),filled_opening_probes=sum(bool(p['solid_blockers']) for p in rows),rows=rows,game_runtime_test=False)
(D/'open_gallery_proof.json').write_text(json.dumps(result,indent=2),'utf-8');print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2));print('blockers',[(p['source_triangle'],p['solid_blockers']) for p in rows if p['solid_blockers']])
