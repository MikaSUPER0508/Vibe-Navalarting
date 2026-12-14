from pathlib import Path
import json,numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;v=[];faces=[];line_numbers=[]
for ln,line in enumerate((R/'work/group8_v15/reference.obj').read_text('utf8').splitlines(),1):
 if line.startswith('v '):v.append(list(map(float,line.split()[1:])))
 elif line.startswith('f '):
  q=[int(x.split('/')[0])-1 for x in line.split()[1:]]
  for k in range(1,len(q)-1):faces.append([q[0],q[k],q[k+1]]);line_numbers.append(ln)
v=np.array(v)+[0,-5.808002,.7892512];rows=[]
for i,f in enumerate(faces):
 q=v[f];lo,hi=q.min(0),q.max(0);normal=np.cross(q[1]-q[0],q[2]-q[0]);area=np.linalg.norm(normal)/2
 if area<.005:continue
 if hi[1]<14.9 or lo[1]>17.7 or lo[0]>4.3 or hi[0]<-4.3 or hi[2]<2.2 or lo[2]>3.2:continue
 if hi[0]-lo[0]>12 or hi[1]-lo[1]>4.0:continue
 rows.append(dict(triangle_index=i,obj_line=line_numbers[i],area=float(area),normal=(normal/np.linalg.norm(normal)).tolist(),v=q.tolist()))
(D/'obj_region_faces.json').write_text(json.dumps(rows,indent=2),'utf8')
if __name__=='__main__':
 for r in rows:print(r['triangle_index'],'area',round(r['area'],3),'normal',np.round(r['normal'],3),'v',np.round(r['v'],5).tolist())
