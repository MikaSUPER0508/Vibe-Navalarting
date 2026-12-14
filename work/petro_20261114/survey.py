from pathlib import Path
import numpy as np, collections, json,hashlib
p=Path(r'E:\海军素材\模型\彼得罗巴甫洛夫斯克\彼得罗船体.obj');v=[];faces=[];names=[];mats=[];name='';mat=''
for l in p.read_text('utf-8-sig').splitlines():
 q=l.split()
 if not q:continue
 if q[0]=='v':v.append(list(map(float,q[1:4])))
 elif q[0]=='o':name=q[1]
 elif q[0]=='usemtl':mat=q[1]
 elif q[0]=='f':
  ix=[int(x.split('/')[0])-1 for x in q[1:]]
  for k in range(1,len(ix)-1):faces.append([ix[0],ix[k],ix[k+1]]);names.append(name);mats.append(mat)
v=np.array(v);f=np.array(faces);np.savez_compressed('work/petro_20261114/source.npz',v=v,f=f,names=names,mats=mats)
print('source',len(v),len(f),'bounds',v.min(0),v.max(0),'sha256',hashlib.sha256(p.read_bytes()).hexdigest())
for name in dict.fromkeys(names):
 ix=np.where(np.array(names)==name)[0];w=v[f[ix]].reshape(-1,3);print(name,len(ix),'bounds',w.min(0).round(3),w.max(0).round(3))
