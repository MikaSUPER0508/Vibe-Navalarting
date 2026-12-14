from pathlib import Path
import numpy as np,json,sys,collections
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;v=[];faces=[];face_lines=[]
for li,ln in enumerate((R/'work/group8_v15/reference.obj').read_text('utf-8-sig').splitlines(),1):
 s=ln.split()
 if not s:continue
 if s[0]=='v':v.append(list(map(float,s[1:4])))
 elif s[0]=='f':
  ids=[int(k.split('/')[0])-1 for k in s[1:]]
  for j in range(1,len(ids)-1):faces.append([ids[0],ids[j],ids[j+1]]);face_lines.append(li)
v=np.array(v)+[0,-5.808002,.7892512];faces=np.array(faces);t=v[faces];mi=t.min(1);ma=t.max(1);sel=np.where((mi[:,1]>9.8)&(ma[:,1]<11.9)&((ma-mi)[:,1]>.45)&(mi[:,2]>-1)&(ma[:,2]<11.5)&(np.maximum(abs(mi[:,0]),abs(ma[:,0]))>4))[0]
out=[]
for i in sel:
 p=t[i];n=np.cross(p[1]-p[0],p[2]-p[0]);n/=np.linalg.norm(n);out.append(dict(triangle=int(i),line=face_lines[i],vertices=np.round(p,7).tolist(),normal=np.round(n,7).tolist()))
(D/'lower_wall_triangles.json').write_text(json.dumps(out,indent=2),'utf8');print(json.dumps(out,indent=2))
