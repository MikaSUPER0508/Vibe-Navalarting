from inspect_upper import *
from shapely.ops import unary_union
from shapely import set_precision
s=E.parse(BASE).find('ship');ps=pmap(s);group=s.find("partGroups/group[@name='上层建筑']");members=set(map(int,group.get('ids').strip(',').split(',')))
t=collections.defaultdict(list);shapes={}
for i,p in ps.items():
 a=pos(p);pid=p.get('id'); m=ng.mesh(p)
 if a[1]<7 or not -78<a[2]<67:continue
 if pid not in ('701','0'):
  if a[2]>17 and pid not in [str(j) for j in range(800,828)]: print('fixed',desc(p))
  continue
 v=m[0];lo,hi=v.min(0),v.max(0);th=hi[1]-lo[1]
 if i not in members and i!=41:continue
 if th<.4 and p.get('id')=='701' and len(np.unique(v[:,1].round(4)))<=2:
  c=p.find('color').get('hex')
  if 15<a[2]<60 or a[2]<-19:
   t[(round(lo[1],2),round(hi[1],2),c,'fore' if a[2]>15 else 'aft')].append(i);shapes[i]=MultiPoint(v[:,[0,2]]).convex_hull
for k,ids in sorted(t.items()):
 g=unary_union([shapes[i] for i in ids]);print('deck',k,len(ids),min(ids),max(ids),g.area.round(3) if isinstance(g.area,np.float64) else round(g.area,3),np.round(g.bounds,2),'ids:',ids if len(ids)<22 else '')
if len(sys.argv)>1:
 for i in map(int,sys.argv[1:]):
  if i in ps: print(desc(ps[i]), np.round(vert(ps[i]),5).tolist() if ng.mesh(ps[i]) else '')
