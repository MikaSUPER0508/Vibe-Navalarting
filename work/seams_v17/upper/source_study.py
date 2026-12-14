from pathlib import Path
import numpy as np,json,collections
R=Path(__file__).resolve().parents[3];D=Path(__file__).parent;v=[]
for line in (R/'work/group8_v15/reference.obj').read_text('utf-8-sig').splitlines():
 q=line.split()
 if q and q[0]=='v':v.append([float(x) for x in q[1:4]])
v=np.array(v)+[0,-5.808002,.7892512];np.save(D/'source_vertices.npy',v)
for a,b in [(15.6,16.25),(18.4,18.9),(21.15,21.6),(17.3,17.7),(20,20.4),(22.2,22.55)]:
 q=v[(v[:,1]>a)&(v[:,1]<b)&(abs(v[:,0])>3)&(abs(v[:,0])<6.5)&(v[:,2]>-4.5)&(v[:,2]<2.7)];print(a,b,collections.Counter(np.round(q[:,1],4)).most_common(16))
 for yy,n in collections.Counter(np.round(q[:,1],4)).most_common(3):
  pts=np.unique(np.round(q[abs(q[:,1]-yy)<.0001],5),axis=0);print('Y',yy,'n',len(pts),'xz',pts[:,[0,2]].tolist())
