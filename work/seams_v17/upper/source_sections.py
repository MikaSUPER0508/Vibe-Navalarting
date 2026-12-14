from pathlib import Path
import sys,json
import numpy as np
R=Path(__file__).resolve().parents[3];D=Path(__file__).parent
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs');from shapely.geometry import LineString,Polygon
from shapely.ops import unary_union,polygonize
v=[];fs=[]
for line in (R/'work/group8_v15/reference.obj').read_text('utf8').splitlines():
 s=line.split()
 if not s:continue
 if s[0]=='v':v.append([float(x) for x in s[1:4]])
 elif s[0]=='f':
  ids=[int(x.split('/')[0])-1 for x in s[1:]]
  for i in range(1,len(ids)-1):fs.append([ids[0],ids[i],ids[i+1]])
v=np.array(v)+[0,-5.808002,.7892512];tri=v[np.array(fs)];np.savez(D/'source_mesh.npz',v=v,faces=np.array(fs));out=[]
for y in [10.2,15.5,15.79,16.0,17.55,18.49,18.7,20.29,21.0,22.35]:
 lines=[]
 for t in tri[(tri[:,:,1].min(1)<y)&(tri[:,:,1].max(1)>y)]:
  pts=[]
  for a,b in zip(t,np.roll(t,-1,axis=0)):
   if (a[1]-y)*(b[1]-y)<0:pts.append((a+(b-a)*(y-a[1])/(b[1]-a[1]))[[0,2]])
  if len(pts)==2 and np.linalg.norm(pts[0]-pts[1])>1e-7:lines.append(LineString(np.round(pts,4)))
 polys=list(polygonize(unary_union(lines)));chosen=[]
 for p in polys:
  if p.area>.05 and p.bounds[0]>-7 and p.bounds[2]<7 and p.bounds[1]<2 and p.bounds[3]>-5:
   chosen.append(dict(area=p.area,bounds=p.bounds,q=list(p.exterior.coords),holes=[list(h.coords) for h in p.interiors]))
 print(y,[(round(p['area'],2),p['bounds']) for p in chosen],flush=True);out.append(dict(y=y,polygons=chosen))
(D/'source_sections.json').write_text(json.dumps(out,indent=2),'utf8')
