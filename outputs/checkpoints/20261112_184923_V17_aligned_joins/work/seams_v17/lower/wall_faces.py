from pathlib import Path
import pickle,json
import numpy as np
D=Path(__file__).parent;x=pickle.load((D/'source_triangles.pkl').open('rb'));ts=x['v'][x['faces']];rows=[]
for i,t in enumerate(ts):
 lo,hi=t.min(0),t.max(0);n=np.cross(t[1]-t[0],t[2]-t[0]);area=np.linalg.norm(n)/2
 if area<.01:continue
 n=n/(2*area)
 if lo[1]<4<hi[1] and lo[0]>-7.3 and hi[0]<7.3 and lo[2]>-7.0 and hi[2]<11.0:
  rows.append(dict(triangle=i,lo=lo.tolist(),hi=hi.tolist(),normal=n.tolist(),v=t.tolist()))
  print(i,lo.round(5).tolist(),hi.round(5).tolist(),n.round(5).tolist())
(D/'wall_faces.json').write_text(json.dumps(rows,indent=2),'utf-8')
