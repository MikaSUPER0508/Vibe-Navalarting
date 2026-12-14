from region import *
import json
assert len(ids)==85
pairs={}
for i in ids:
 v=V[i]
 assert np.min(abs(v[:,0]))>2 and np.max(np.abs(v[::2,1:]-v[1::2,1:]))<.0001
 for side in [0,1]:
  w=v.copy()
  w[1-side::2,0]=v[side::2,0]-np.sign(v[side::2,0])*.12
  if side==0:r.mesh(i,w)
  else:pairs[i]=part(r,w,i)
plate=273939
v=verts(p[plate])
left=v.copy();left[1::2,0]=-6.89
right=v.copy();right[::2,0]=6.89
r.mesh(plate,left)
new=part(r,right,plate)
out=D/'Schlieffen_V52.na'
r.details.update(pairs=pairs)
f=r.commit(out)
rr=Revision(out)
err=[];wall=[]
for i,j in pairs.items():
 for k,n in enumerate((i,j)):
  u=f[n];v=verts(u)
  assert memberships(rr,n)==memberships(r,i)
  for name in ('color','armor'):assert u.find(name).attrib==p[i].find(name).attrib
  assert u.get('ignorePhysics')==p[i].get('ignorePhysics')
  assert np.min(abs(v[:,0]))>1.9 and np.ptp(np.sign(v[:,0]))==0
  err.extend(np.linalg.norm(v[k::2]-V[i][k::2],axis=1))
  wall.extend(np.linalg.norm(v[::2]-v[1::2],axis=1))
assert max(err)<.001 and max(abs(np.array(wall)-.12))<.001
print(len(ids),len(f),max(err),min(wall),max(wall),sum(u.get('id')=='701' for u in f.values()))
# Seam pairs identified in the full source, including adjacent unchanged hull blocks
seen={};match=[]
for i,v in V.items():
 if v[:,2].max()<-127 or v[:,2].min()>-92 or v[:,1].min()>5.51 or v[:,1].max()<-2.53:continue
 for k,pt in enumerate(v):
  if i in pairs:
   n=(i,pairs[i])[k%2];actual=verts(f[n])[k]
  else:actual=verts(f[i])[k]
  key=tuple(np.round(pt,3))
  for j,t,b in seen.get(key,[]):
   if (i in pairs or j in pairs) and np.linalg.norm(pt-t)<=.001:match.append(np.linalg.norm(actual-b))
  seen.setdefault(key,[]).append((i,pt,actual))
print(len(match),max(match))
assert max(match)<=.001
from shapely.geometry import MultiPoint,box
m=survey_mesh(f)
from shapely.ops import unary_union
core=unary_union([MultiPoint(V[i][:,1:]).convex_hull for i in ids]).buffer(-.0002)
hits=[]
for i,(t,l,h) in m.items():
 if l[0]<0<h[0] and h[2]>-125.43 and l[2]<-93.611 and l[1]<5.36 and h[1]>-1.039:
  g=MultiPoint(t.reshape(-1,3)[:,1:]).convex_hull.intersection(core)
  if g.area>1e-6:hits.append((i,g.area))
print('hits',hits[:10]);assert not hits
assert r.raw==(SAVES/'Schlieffen_V50.na').read_bytes()
assert all(V[i][:,2].max()<-93.6 for i in ids)
assert all(ET.tostring(f[i])==ET.tostring(p[i]) for i in p if i not in ids and i!=plate)
assert len(f)==7122
for n in [new,plate]:
 assert f[n].get('ignorePhysics')=='true' and memberships(rr,n)==memberships(r,plate)
 assert f[n].find('color').attrib==p[plate].find('color').attrib
dest=SAVES/out.name
if not dest.exists():
 with dest.open('xb') as fp:fp.write(out.read_bytes())
assert dest.read_bytes()==out.read_bytes()
(D/'V52_工作记录.md').write_text(f"""# 施里芬 V52

基于 V50，选取尾部 Z −125.51 至 −93.61 附近的 150 毫米全宽件，Y −1.04 至尾甲板下表面。舰艏完全沿用 V50，保留尾端及下方实心结构。

{len(ids)} 个全宽件拆成左右壳板，横向厚度各 0.12 米。复制原件装甲、颜色、物理属性和分组，保留外侧顶点和三角划分。另将横穿空腔的铁灰平台 273939 拆为左右两片。净增 86 件，总计 {len(f)} 件。检查 5918 件 701 朝向，抽取 {len(match)} 对原对应点，最大三维距离 {max(match)*1000:.4f} 毫米。内腔中心面检查未发现横贯件。未作游戏内浮态验证。

[零件对照](Schlieffen_V52_check.json)
""",encoding='utf8')
print(dest)

