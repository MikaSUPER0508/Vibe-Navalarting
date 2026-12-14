from pathlib import Path
import json,sys,xml.etree.ElementTree as ET
import numpy as np
sys.path.insert(0,'work/tools')
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
from native_io import read701,element,F
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely import constrained_delaunay_triangles
out=Path('outputs/St_Vincent_V22_OBJ.na')
tree=ET.parse('work/v22/input.na');ship=tree.find('ship')
old=ET.parse(next(Path('outputs').glob('*V17*.na'))).find('ship')
m=json.load(open('work/seams_v17/parts.json',encoding='utf8'))
vv=[];ff=[]
for line in open('work/group8_v15/reference.obj',encoding='utf-8-sig'):
 q=line.split()
 if q and q[0]=='v':vv.append([float(x) for x in q[1:4]])
 if q and q[0]=='f':
  idx=[int(x.split('/')[0])-1 for x in q[1:]]
  ff.extend([idx[0],idx[k],idx[k+1]] for k in range(1,len(idx)-1))
v=np.array(vv)+[0,-5.808002,.7892512];tri=v[np.array(ff)]
t=tri[(np.abs(tri[:,:,1]-10.176).max(1)<.00002)&(abs(tri[:,:,0]).max(1)<8)&(tri[:,:,2].min(1)>-2)&(tri[:,:,2].max(1)<13)]
foot=unary_union([Polygon(t0[:,[0,2]]) for t0 in t]).simplify(.000002)
cells=list(constrained_delaunay_triangles(foot).geoms)
while True:
 options=[]
 for j,a in enumerate(cells):
  for k,b in enumerate(cells[:j]):
   u=a.union(b).simplify(.000002)
   if u.geom_type=='Polygon' and len(u.exterior.coords)<=5 and u.convex_hull.area-u.area<1e-8:options.append((u.area,j,k,u))
 if not options:break
 _,j,k,u=max(options,key=lambda a:a[0]);cells.pop(j);cells[k]=u
floorids={p['instanceId'] for p in m if p['category']=='bridge_open_floor'}
for e in list(ship.findall('part')):
 if int(e.get('instanceId')) in floorids:ship.remove(e)
new=[]
for j,c in enumerate(cells,6000):
 xy=list(c.exterior.coords)[:-1]
 if len(xy)==3:xy.append(xy[-1])
 q=np.array([[x,10.176,z] for x,z in xy]);b=q-[0,.074,0]
 e=element(dict(v=[q[0],q[1],b[0],b[1],q[3],q[2],b[3],b[2]],color='89949B',label='lower floor'),j)
 ship.insert(0,e);new.append(j)
def ids(g):return list(map(int,g.get('ids').split(',')))
def merge(g,keep):
 keep=list(dict.fromkeys(keep));g.set('ids',','.join(map(str,keep)))
 if int(g.get('primary')) not in keep:g.set('primary',str(keep[0]))
for g in ship.find('partGroups'):
 legacy=next(h for h in old.find('partGroups') if h.get('hotkey')==g.get('hotkey'))
 merge(g,[i for i in ids(g) if i not in floorids]+(new if set(ids(legacy))&floorids else []))
stage=Path('work/v22/floor.na');tree.write(stage,encoding='utf-8')
def checkfloor(s):
 tiles=[]
 for i in new:
  w=read701(s.find(f"part[@instanceId='{i}']"));top=w[np.isclose(w[:,1],10.176,atol=.00001,rtol=0)]
  tiles.append(Polygon(top[:,[0,2]]).convex_hull)
 u=unary_union(tiles);err=u.symmetric_difference(foot).area
 assert err<.001 and sum(p.area for p in tiles)-u.area<.001
 return err
print('floor',len(new),foot.area,checkfloor(ET.parse(stage).find('ship')))
rest=[];errors=[]
for p in m:
 if p['category']!='bridge_complete_stiffener':continue
 i=p['instanceId'];q=np.array(p['v'])
 if q[:,1].min()<14 or abs(q[:,0].mean())<3:continue
 e=old.find(f"part[@instanceId='{i}']");assert ship.find(f"part[@instanceId='{i}']") is None
 mesh=tri[p['meta']['source_obj_faces']].reshape(-1,3)
 err=max(np.linalg.norm(mesh-u,axis=1).min() for u in read701(e))
 if err>.0001:mesh=v;err=max(np.linalg.norm(mesh-u,axis=1).min() for u in read701(e))
 assert err<.0001;errors.append(err);ship.insert(0,e);rest.append(i)
for g in ship.find('partGroups'):
 legacy=next(h for h in old.find('partGroups') if h.get('hotkey')==g.get('hotkey'))
 merge(g,ids(g)+[i for i in rest if i in ids(legacy)])
tree.write(out,encoding='utf-8')
s=ET.parse(out).find('ship');allids=[int(e.get('instanceId')) for e in s.findall('part')]
assert len(set(allids))==len(allids)<=1000 and all(set(ids(g))<=set(allids) for g in s.find('partGroups'))
print('final',len(allids),len(rest),max(errors),checkfloor(s))
