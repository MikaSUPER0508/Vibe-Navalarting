from build50 import *
from shapely import MultiPoint
from shapely.ops import unary_union
rr=Revision(out)
F={i:verts(u) for i,u in f.items() if u.get('id')=='701'}
assert all(f[i].find('armor').get('value')==str(mm) for i,(k,mm) in zones.items())
assert all(f[i].find('color').attrib==old[i].find('color').attrib for i in f)
assert all(memberships(rr,i)==memberships(a,i) for i in f)
assert all(i not in a.edits for i,u in q.items() if u.get('ignorePhysics')=='true')
for i in F:
 if i not in box:
  assert np.max(np.linalg.norm(F[i]-(V[i] if i in restored else verts(q[i])),axis=1))<.001
for i in restored:
 assert F[i][:,0].min()<0<F[i][:,0].max() and pairs[i] not in f
for i in pairs:
 if V[i][:,1].min()<cut-.00001:assert i in restored
assert all(abs(F[i][:,1].min()-2.7)<.00001 for i in range(270317,270461))
B=[i for i in box if i in f]
assert min(F[i][:,1].min() for i in B)>=cut-.000001
def plane(ids,y,axis=1):
 polys=[]
 for i in ids:
  v=F[i];pts=[]
  if v[:,axis].min()>y+.000001 or v[:,axis].max()<y-.000001:continue
  for l,h in [(0,1),(2,3),(4,5),(6,7),(0,2),(1,3),(4,6),(5,7),(0,4),(1,5),(2,6),(3,7)]:
   if abs(v[l,axis]-y)<.000001:pts.append(v[l])
   if abs(v[h,axis]-y)<.000001:pts.append(v[h])
   if (v[l,axis]-y)*(v[h,axis]-y)<0:pts.append(v[l]+(v[h]-v[l])*(y-v[l,axis])/(v[h,axis]-v[l,axis]))
  if pts:polys.append(MultiPoint(np.delete(pts,axis,axis=1)).convex_hull)
 return unary_union(polys)
floor=plane(restored,cut);feet=plane(B,cut)
print('missing',feet.difference(floor.buffer(.00001)).area)
assert feet.difference(floor.buffer(.00001)).area<1e-6
for y in np.linspace(cut+.0005,2.579,36):
 s=plane(B,y).buffer(.00002)
 assert s.geom_type=='Polygon' and len(s.interiors)==1,(y,s.geom_type)
print('total',len(f),len(F),len(B),sum(f[i].find('armor').attrib!=q[i].find('armor').attrib for i in f))
print('source',a.raw==(SAVES/'Schlieffen_V49.na').read_bytes())
assert all(f[i].find('armor').attrib==f[j].find('armor').attrib for i,j in pairs.items() if j in f)
for i in red:assert i in f and color(f[i])==color(old[i])
pts=np.vstack([F[i] for i in B]);edges=[(0,1),(2,3),(4,5),(6,7),(0,2),(1,3),(4,6),(5,7),(0,4),(1,5),(2,6),(3,7)]
l,h=np.vstack([F[i][np.array(edges)] for i in B]).transpose(1,0,2)
dv=h-l;err=[]
for n,v in enumerate(pts):
 t=np.clip(np.sum((v-l)*dv,axis=1)/np.sum(dv*dv,axis=1),0,1)
 dist=np.linalg.norm(v-l-t[:,None]*dv,axis=1)
 dist[n//8*12:n//8*12+12]=100
 if dist.min()>.001:
  assert abs(v[1]-cut)<.00001 or abs(v[1]-2.7)<.00001
 else:err.append(dist.min())
print('max',max(err))
assert a.raw==(SAVES/'Schlieffen_V49.na').read_bytes()
dest=SAVES/out.name
if not dest.exists():
 with dest.open('xb') as fp:fp.write(out.read_bytes())
assert dest.read_bytes()==out.read_bytes()
(D/'V50_工作记录.md').write_text(f"""# 施里芬 V50

从游戏库红标 V49 另存。红标 6 件保留并恢复原色。以 Y=−2.52 为上界，71 处回装 V48 横贯实心件，删除 71 件拆分副件和 49 件盒体下部件。原盒壁分段位于 −2.50，往下延伸 0.02 米接实心顶面。艏艉和四处座圈的几何不变。

[网页参考](https://gamemodels3d.com/games/worldofwarships/vehicle/pgsb210) 采用页面分区和悬停样点。以原件中心近似落区，跨界件统一取值，不额外拆件。中段外壳从下到上的游戏数值为 32、315、380、350、150。前端分带采用 60 和 100，后端分带采用 150，艏艉普通外板 27。主甲板按区采用 50 或 27，上层主体 19，四处外观座圈按样点统一为 380。保留 V49 剩余盒体的游戏值。未单独还原小范围特殊分区，不动附加涂装、原版设备和独立小附件。完整件号与数值见 [核对表](Schlieffen_V50_check.json)。

成品 {len(f)} 件，701 共 {len(F)} 件。检查 36 层闭合，盒壁底部投影均在恢复的实心段上。盒体相邻接边最大偏差 {max(err)*1000:.4f} 毫米。未在游戏内验证浮态、重量或显示效果。
""",encoding='utf8')
print(dest)
