from pathlib import Path
import json,sys,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent
verts=[];faces=[]
for line in (R/'work/group8_v15/reference.obj').read_text('utf-8-sig').splitlines():
 q=line.split()
 if not q:continue
 if q[0]=='v':verts.append([float(n) for n in q[1:4]])
 elif q[0]=='f':
  ids=[int(p.split('/')[0])-1 for p in q[1:]]
  for j in range(1,len(ids)-1):faces.append([ids[0],ids[j],ids[j+1]])
v=np.array(verts)+[0,-5.808002,.7892512];rows=[];structure=[];floor=[]
for i,f in enumerate(faces):
 t=v[f];c=t.mean(0);n=np.cross(t[1]-t[0],t[2]-t[0]);ln=np.linalg.norm(n)
 if ln<1e-8:continue
 n/=ln
 if abs(t[:,1]-22.335).max()<.00001 and n[1]>.999 and abs(t[:,0]).max()<7 and t[:,2].min()>-9.2 and t[:,2].max()<4 and ln/2>.00001:
  floor.append(dict(triangle=i,v=t.tolist(),area=ln/2))
 if t[:,1].min()>=20.2 and t[:,1].max()<=23 and 4< c[0]<6.5 and -2.6<c[2]<1.6 and ln/2>.03:
  structure.append(dict(triangle=i,v=t.tolist(),normal=n.tolist(),area=ln/2,center=c.tolist()))
 if t[:,1].min()<21 or t[:,1].max()>24 or abs(c[0])<3 or abs(c[0])>7 or c[2]<-5 or c[2]>4:continue
 if n@np.array([c[0],0,c[2]+.55])<0 or n[1]>-.05 or n[1]<-.95:continue
 rows.append(dict(triangle=i,v=t.tolist(),normal=n.tolist(),area=ln/2,center=c.tolist()))
(D/'uppermost_source_slopes.json').write_text(json.dumps(rows,indent=2),'utf-8')
(D/'uppermost_source_structure.json').write_text(json.dumps(structure,indent=2),'utf-8')
(D/'uppermost_source_floor.json').write_text(json.dumps(floor,indent=2),'utf-8')
print('source floor triangles',len(floor),'area',sum(p['area'] for p in floor))
