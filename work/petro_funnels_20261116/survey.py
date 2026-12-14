from pathlib import Path
import sys, json, hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D/'_deps'))
import numpy as np
P=Path(r'E:\海军素材\模型\彼得罗巴甫洛夫斯克 (2)\彼得罗巴甫洛夫斯克.obj')
verts=[]; faces=[]; objects=[]; materials=[]; tex=[]; uvfaces=[]; name=''; mat=''
for line in P.read_text(encoding='utf-8-sig').splitlines():
    q=line.split()
    if not q: continue
    if q[0]=='v': verts.append([float(x)*15 for x in q[1:4]])
    elif q[0]=='vt': tex.append([float(x) for x in q[1:3]])
    elif q[0]=='o': name=q[1]
    elif q[0]=='usemtl': mat=q[1]
    elif q[0]=='f':
        a=[x.split('/') for x in q[1:]]
        for k in range(1,len(a)-1):
            t=[a[0],a[k],a[k+1]]
            faces.append([int(x[0])-1 for x in t]); uvfaces.append([int(x[1])-1 if len(x)>1 and x[1] else -1 for x in t])
            objects.append(name); materials.append(mat)
v=np.array(verts); f=np.array(faces); objects=np.array(objects); materials=np.array(materials)
np.savez_compressed(D/'source.npz',v=v,f=f,objects=objects,materials=materials,uv=np.array(tex),uf=np.array(uvfaces))
report=dict(path=str(P),sha256=hashlib.sha256(P.read_bytes()).hexdigest(),scale=15,transformation='(x,y,z) * 15; +Z bow; +Y up',bounds=[v.min(0).tolist(),v.max(0).tolist()],objects=[])
for name in dict.fromkeys(objects):
    ix=np.where(objects==name)[0]; pts=v[f[ix]].reshape(-1,3)
    rec=dict(name=str(name),faces=len(ix),lo=pts.min(0).tolist(),hi=pts.max(0).tolist())
    report['objects'].append(rec)
    if len(ix)>1000 or 'pipe' in name: print(name,len(ix),np.round(pts.min(0),3),np.round(pts.max(0),3))
(D/'source_inventory.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('FULL BOUNDS',report['bounds'])
