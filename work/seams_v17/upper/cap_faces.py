from pathlib import Path
import json
import numpy as np
D=Path(__file__).parent;raw=np.load(D/'source_mesh.npz');v=raw['v'];fs=raw['faces'];tri=v[fs];rows=[]
for tier,low,high in [(1,15.775,16.179),(2,18.49,18.825),(3,21.28,21.36)]:
 out=[]
 for i,t in enumerate(tri):
  if t[:,1].min()<low or t[:,1].max()>high or np.ptp(t[:,1])<.04 or abs(t[:,0]).min()<3.3 or abs(t[:,0]).max()>6.5 or t[:,2].min()<-4.5 or t[:,2].max()>2.5:continue
  n=np.cross(t[1]-t[0],t[2]-t[0]);area=np.linalg.norm(n)/2
  if area<.02:continue
  n/=2*area;c=t.mean(0);r=np.array([c[0],0,c[2]+.55]);r/=np.linalg.norm(r);dot=n@r
  if abs(dot)<.3 or abs(n[1])<.1:continue
  if dot<0:n=-n
  out.append(dict(triangle=i,v=t.tolist(),normal=n.tolist(),area=area))
 print('tier',tier,'count',len(out),'faces',[(r['triangle'],round(r['area'],3),np.round(r['normal'],3).tolist()) for r in out],flush=True);rows.append(dict(tier=tier,faces=out))
(D/'source_cap_faces.json').write_text(json.dumps(rows,indent=2),'utf8')
