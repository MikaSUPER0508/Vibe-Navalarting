from pathlib import Path
import json,sys,pickle
import numpy as np
R=Path(__file__).resolve().parents[3];D=Path(__file__).parent
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs');from shapely.geometry import LineString
from shapely.ops import unary_union,polygonize
verts=[];faces=[]
for line in (R/'work/group8_v15/reference.obj').read_text('utf-8-sig').splitlines():
 q=line.split()
 if not q:continue
 if q[0]=='v':verts.append(list(map(float,q[1:4])))
 elif q[0]=='f':
  p=[int(s.split('/')[0])-1 for s in q[1:]]
  for j in range(1,len(p)-1):faces.append([p[0],p[j],p[j+1]])
v=np.array(verts)+[0,-5.808002,.7892512];ts=v[np.array(faces)];lo=ts.min(1);hi=ts.max(1);mask=(lo[:,0]>-10)&(hi[:,0]<10)&(lo[:,2]>-20)&(hi[:,2]<25)&(hi[:,1]>=0)&(lo[:,1]<=10.2)
picked=ts[json.loads((D/'body_component.json').read_text('utf-8'))['triangles']];out=[]
for y in [4,7.7354,9.3194,10.02]:
 lines=[]
 for t in picked:
  if not t[:,1].min()<y<t[:,1].max():continue
  p=[]
  for a,b in zip(t,np.roll(t,-1,axis=0)):
   if (a[1]-y)*(b[1]-y)<0:p.append((a+(b-a)*(y-a[1])/(b[1]-a[1]))[[0,2]])
  if len(p)==2 and np.linalg.norm(p[0]-p[1])>1e-8:lines.append(LineString(np.round(p,4)))
 uni=unary_union(lines);polys=list(polygonize(uni));rows=[dict(area=p.area,bounds=p.bounds,coords=list(p.simplify(.0001,preserve_topology=True).exterior.coords)) for p in polys]
 out.append(dict(y=y,lines=len(lines),segments=[list(l.coords) for l in lines],polygons=rows))
 print('Y',y,'lines',len(lines),'polys',[(r['area'],r['bounds'],len(r['coords'])) for r in rows if r['area']>1])
(D/'source_sections.json').write_text(json.dumps(out,indent=2),'utf-8')
with (D/'source_triangles.pkl').open('wb') as f:pickle.dump(dict(v=v,faces=np.array(faces),picked_indices=np.where(mask)[0]),f)
