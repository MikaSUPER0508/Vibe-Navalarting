from pathlib import Path
import sys,json,xml.etree.ElementTree as E,collections,hashlib
import numpy as np
from trimesh.triangles import closest_point
D=Path(__file__).parent;S=D.parent/'petro_20261114';sys.path.insert(0,str(D.parent/'tools'));import native_io as N
d=np.load(S/'source.npz');C=json.loads((S/'components.json').read_text('utf8'));T=d['v'][d['f'][C[0]['ix']]];lo=T.min(1);hi=T.max(1)
audit=json.loads((D/'input_audit.json').read_text('utf8'));parts={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')}
rows=[]
for p in audit['green']:
 v=N.read701(parts[p['id']]);dist=[]
 for tri in v[N.F[[6,7]]]:
  for bary in [[1/3]*3,[.7,.15,.15],[.15,.7,.15],[.15,.15,.7]]:
   q=np.array(bary)@tri;ix=[]
   for radius in [.05,.25,1,4]:
    ix=np.where(((lo<=q+radius)&(hi>=q-radius)).all(1))[0]
    if len(ix):break
   near=closest_point(T[ix],np.repeat(q[None,:],len(ix),axis=0));dist.append(float(np.linalg.norm(near-q,axis=1).min()))
 rows.append(dict(id=p['id'],zone=p.get('zone'),distance=max(dist),bounds=p['bounds']))
out=dict(input_sha256=audit['input_sha256'],green_counts=dict(collections.Counter(p.get('zone') for p in audit['green'])),green_surface_errors=rows,green_maximum_distance_m=max(p['distance'] for p in rows),source_sha256=hashlib.sha256(Path(r'E:\海军素材\模型\彼得罗巴甫洛夫斯克\彼得罗船体.obj').read_bytes()).hexdigest())
(D/'before_source_audit.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print('green zones',out['green_counts']);print('worst',[(p['id'],p['zone'],round(p['distance'],4),p['bounds'][0][2]) for p in sorted(rows,key=lambda p:p['distance'],reverse=True)[:15]])
