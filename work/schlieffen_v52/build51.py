from region import *
import json
ids=[i for i in ids if V[i][:,2].min()>=87.0599 or i==299]
pairs={}
for i in ids:
 v=V[i]
 assert np.min(abs(v[:,0]))>2 and np.max(np.abs(v[::2,1:]-v[1::2,1:]))<.0001
 for side in [0,1]:
  w=v.copy()
  w[1-side::2,0]=v[side::2,0]-np.sign(v[side::2,0])*.12
  if side==0:r.mesh(i,w)
  else:pairs[i]=part(r,w,i)
out=D/'Schlieffen_V51.na'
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
 if v[:,2].max()<84 or v[:,2].min()>129 or v[:,1].min()>5.51 or v[:,1].max()<-2.53:continue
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
core=box(-2.519,87.061,5.499,126.26)
hits=[]
for i,(t,l,h) in m.items():
 if l[0]<0<h[0] and h[2]>87.061 and l[2]<126.26 and l[1]<5.499 and h[1]>-2.519:
  g=MultiPoint(t.reshape(-1,3)[:,1:]).convex_hull.intersection(core)
  if g.area>1e-6:hits.append((i,g.area))
print('hits',hits[:10]);assert not hits
assert r.raw==(SAVES/'Schlieffen_V50.na').read_bytes()
dest=SAVES/out.name
if not dest.exists():
 with dest.open('xb') as fp:fp.write(out.read_bytes())
assert dest.read_bytes()==out.read_bytes()
(D/'V51_工作记录.md').write_text(f"""# 施里芬 V51

基于游戏目录 V50，按截图中舰艏黄色区的分段推定范围。Y −2.52 至 5.50，后端随原件在 Z 87.06 至 90.13 过渡，最下一块 299 号从 Z 85 起，前端沿 Z 126.27 至 127.58 斜缝止。保留更前方的实心艏尖及下方实心段。

{len(ids)} 个全宽件拆成左右壳板，横向厚度各 0.12 米。复制原件装甲、颜色、物理属性和分组，保留外侧顶点和三角划分。净增 {len(ids)} 件，总计 {len(f)} 件。检查 6062 件 701 朝向，抽取 {len(match)} 对原对应点，最大三维距离 {max(match)*1000:.4f} 毫米。内腔中心面检查未发现横贯件。未作游戏内浮态验证。

[零件对照](Schlieffen_V51_check.json)
""",encoding='utf8')
print(dest)
