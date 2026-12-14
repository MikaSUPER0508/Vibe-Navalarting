from pathlib import Path
import sys,json,collections,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent
sys.path.insert(0,str(R/'work/tools'));from native_io import read701
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs');from shapely.geometry import Polygon
from shapely.ops import unary_union
old={p['instanceId']:p for p in json.loads((D/'previous_parts.json').read_text('utf8'))};tree=E.parse(D/'input.na');ps=tree.findall('./ship/part');ids=set(map(int,next(g for g in tree.findall('./ship/partGroups/group') if g.get('hotkey')=='8').get('ids').split(',')))
clusters=[]
for e in ps:
 i=int(e.get('instanceId'));p=old[i]
 if i not in ids or p['category'] not in ['v14_solid_side_return','v14_copied_metal_floor']:continue
 v=read701(e);q=v[[0,1,5,4]];b=v[[2,3,7,6]];n=np.linalg.svd(q-q.mean(0))[2][-1];n*=1 if n[np.argmax(abs(n))]>0 else -1;dist=float(q.mean(0)@n);delta=(b-q).mean(0)
 found=next((g for g in clusters if g['cat']==p['category'] and np.dot(g['n'],n)>.999999 and abs(g['d']-dist)<.00005 and np.max(abs(g['delta']-delta))<.00005),None)
 if found is None:
  u=np.cross(n,[0,1,0])
  if np.linalg.norm(u)<.01:u=np.cross(n,[1,0,0])
  u/=np.linalg.norm(u);w=np.cross(n,u);found=dict(n=n,d=dist,u=u,w=w,delta=delta,cat=p['category'],qs=[],ids=[]);clusters.append(found)
 found['qs'].append(q);found['ids'].append(i)
rows=[]
for j,g in enumerate(clusters):
 polys=[Polygon(np.c_[q@g['u'],q@g['w']]).buffer(0) for q in g['qs']];geo=unary_union(polys);hul=geo.convex_hull
 rows.append(dict(cluster=j,cat=g['cat'],count=len(g['ids']),ids=g['ids'],normal=g['n'].round(6).tolist(),d=g['d'],delta=g['delta'].round(6).tolist(),geom=geo.geom_type,area=geo.area,hull_area=hul.area,hull_vertices=len(hul.exterior.coords)-1,components=len(getattr(geo,'geoms',[geo])),bounds=geo.bounds))
(D/'planar_inventory.json').write_text(json.dumps(rows,indent=2),'utf8')
print(json.dumps(rows,indent=2))
