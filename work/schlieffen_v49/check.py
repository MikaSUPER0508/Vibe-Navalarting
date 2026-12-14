from build import *
from shapely.geometry import Polygon
from shapely.ops import unary_union
F={i:verts(u) for i,u in f.items() if u.get('id')=='701'}
gaps=[]
for i,j in pairs.items():
 for n,side in [(i,0),(j,1)]:
  gaps.extend(np.linalg.norm(F[n][side::2]-V[i][side::2],axis=1))
  assert p[i].find('color').attrib==f[n].find('color').attrib
for i in rings:
 for a in range(i,i+36):
  v=F[a];w=F[i+(a+1-i)%36]
  assert abs(v[:,1].min()-2.7)<.000001
  gaps.extend(sorted(np.linalg.norm(v[:,None]-w,axis=2).min(1))[:4])
  assert np.max(abs(v[:,[0,2]]-V[a][:,[0,2]]))<.00001
  assert abs(v[:,1].max()-V[a][:,1].max())<.00001
print('max gap',max(gaps));assert max(gaps)<.001
def cross(ids,z,vs):
 shapes=[]
 for i in ids:
  v=vs[i]
  if v[4,2]<z<v[0,2]:
   t=(z-v[4,2])/(v[0,2]-v[4,2])
   q=v[4:,:2]+t[:,None]*(v[:4,:2]-v[4:,:2])
   shapes.append(Polygon(q[[0,1,3,2]]))
 return unary_union(shapes)
shell=low+[pairs[i] for i in low]
import shapely
def exact(ids,z):
 polys=[]
 for i in ids:
  v=F[i]
  if v[:,2].min()<z<v[:,2].max():
   pts=[]
   for a,b in edges:
    if (v[a,2]<z)!=(v[b,2]<z):
     pts.append(v[a,:2]+(z-v[a,2])/(v[b,2]-v[a,2])*(v[b,:2]-v[a,:2]))
   polys.append(shapely.MultiPoint(pts).convex_hull)
 return unary_union(polys)
edges=[(0,1),(2,3),(4,5),(6,7),(0,2),(1,3),(4,6),(5,7),(0,4),(1,5),(2,6),(3,7)]
clear=100
for z in np.linspace(-93.38,84.92,290):
 box=exact(pieces,z).buffer(.000001)
 if box.geom_type!='Polygon' or len(box.interiors)!=1:raise ValueError(z)
 h=exact(shell,z);clear=min(clear,h.distance(box))
 if h.intersection(box).area>.00001:raise ValueError(z)
print('clear',clear)
# deck coverage
def upward(ids,source):
 shapes=[]
 for i in ids:
  v=source[i]
  if v[:,1].max()<2.81 or v[:,1].min()>8.1:continue
  shapes.append(shapely.MultiPoint(v[:,[0,2]]).convex_hull)
 return unary_union(shapes)
for lo,hi in [(5.38,5.51),(7.72,7.8)]:
 a=upward([i for i in upper if lo<V[i][:,1].max()<hi],V)
 b=upward([i for i in F if F[i][:,1].min()>lo and F[i][:,1].min()<hi+.1],F)
 print('deck gap',a.difference(b).intersection(shapely.box(-6.75,-94,6.75,88)).bounds,a.difference(b).intersection(shapely.box(-6.75,-94,6.75,88)).area)
print('physics',Counter(f[i].get('ignorePhysics') for i in pieces))
for lo,hi in [(5.38,5.51),(7.72,7.8)]:
 a=upward([i for i in upper if lo<V[i][:,1].max()<hi],V)
 b=upward([i for i in F if F[i][:,1].min()>lo],F)
 d=a.intersection(shapely.box(-6.75,-94,6.75,88)).difference(b.buffer(.0001))
 print('visible',d.area,d.bounds)
for z in [84.95,85.2,85.34,86.9,87.02]:
 b=exact(pieces,z).buffer(.000001);print(z,b.geom_type,len(getattr(b,'interiors',[])),b.distance(exact(shell,z)))
print([(i,p[i].find('armor').attrib,f[pairs[i]].find('armor').attrib) for i in [685,392,911]])
print(Counter((p[i].find('armor').get('value'),f[j].find('armor').get('value'))for i,j in pairs.items()))
pts=np.vstack([F[i] for i in pieces])
a,b=np.vstack([F[i][np.array(edges)] for i in pieces]).transpose(1,0,2)
d=b-a
err=[]
for h,v in enumerate(pts):
 t=np.clip(np.sum((v-a)*d,axis=1)/np.sum(d*d,axis=1),0,1)
 ds=np.linalg.norm(v-a-t[:,None]*d,axis=1)
 ds[h//8*12:h//8*12+12]=100
 err.append(ds.min())
print('no contact',pts[np.array(err)>.001][:10],len(F))
pa=json.load(open('../schlieffen_v45/patches.json'))
rr=Revision(out)
print('paint',Counter((f[int(i)].get('ignorePhysics'),memberships(rr,int(i)))for i in pa if int(i) in f))
print('seat',[(i,p[i].find('armor').attrib,f[i].find('armor').attrib) for i in rings])
assert sum(np.array(err)>.001)==8
assert all(abs(v[1]-2.7)<.00001 or abs(v[1]+7.4)<.00001 for v in pts[np.array(err)>.001])
for i in pa:
 assert f[int(i)].get('ignorePhysics')=='true' and memberships(rr,int(i))==('0',)
for i in pieces:
 assert f[i].get('ignorePhysics')!='true' and int(f[i].find('armor').get('value'))==pieces[i][1]
for i in V:
 if V[i][:,2].min()<-93.611 or V[i][:,2].max()>90.131:assert i not in r.edits
assert (SAVES/'Schlieffen_V48.na').read_bytes()==r.raw
dest=SAVES/out.name
if not dest.exists():
 with dest.open('xb') as fp:fp.write(out.read_bytes())
assert dest.read_bytes()==out.read_bytes()
(K/'V49_工作记录.md').write_text(f"""# 施里芬 V49
基准为游戏库 V48，原件 6615。交付 {len(f)} 件，其中 701 共 {len(F)} 件。输入输出散列和件号见 [核对表](Schlieffen_V49_check.json)。

[网页参考](https://gamemodels3d.com/games/worldofwarships/vehicle/pgsb210) 采用登录后装甲区分层和悬停读数。顶面从舰艏到舰艉分五区，游戏值依次为 80、50、80、50、80。侧面对应 60、50、60、50、60。分段位置、几何板厚、底部和部分端面小区按 V48 空间与网页色标估算。独立盒体 162 件，沿用分组 1。未另做全舰其他装甲层。

只在 Z −93.61 至 90.13 内拆分 {len(pairs)} 件原壳，保留原外三角面、颜色和编组。艏部 85 至 96 的七件跨界实心段完整保留。盒体前下缘止于 84.94，上缘至 87.06。四处原座圈共 144 件向下延伸到 Y=2.7，保留原顶面、直径和外露涂装，原甲板薄层仍穿过座圈。

离线检查通过。290 处横截面和前端 5 处抽查，座圈与原壳外侧对应点最大差 {max(gaps)*1000:.5f} 毫米。盒体除八个端面外角，其余顶点到相邻边最大距离 {max(e for e in err if e<=.001)*1000:.5f} 毫米。未做游戏内海试或浮态配平。
""",encoding='utf8')
print(dest,r.details['output_sha256'])
