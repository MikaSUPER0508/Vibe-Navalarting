from check import *
import hashlib
src=SAVES/'Schlieffen_V46.na';dest=SAVES/out.name
a=Revision(K/'live.na');b=Revision(out)
assert src.read_bytes()==a.raw
assert len(added)==399 and len(c)==6602
assert all(p[i].get('id') in ('1294','1299','1300') for i in p.keys()-c.keys())
assert all(c[i].get('id') in ['1064','1065'] for i in tags['bollards'])
assert len(tags['bollards'])==27
patches=set(map(int,json.load(open('../schlieffen_v45/patches.json'))))
assert all(c[i].get('ignorePhysics')=='true' and memberships(b,i)==('0',) for i in patches)
for i,u in c.items():
 if u.get('id')=='701':base.check_forward(i,*ng.mesh(u))
errs=[]
for i,A0,B0 in data['guards']:
 errs.extend(np.linalg.norm(posts(c[i])[[0,-1]]-[A0,B0],axis=1))
assert max(errs)<.001
adj=json.load(open('contacts.json'));known=set(a.parts)
while True:
 old=len(known);known.update(i for i in added if any(j in known for j in adj[str(i)]))
 if old==len(known):break
assert added<=known
for i,j in staircheck(c):assert not touch(M[i][0],M[j][0],.05)
for i,l,j,k in data['landing']:
 assert {l,j}<=set(adj[str(i)])
assert not dest.exists() or dest.read_bytes()==b.raw
if not dest.exists():
 with dest.open('xb') as f:f.write(b.raw)
assert dest.read_bytes()==b.raw and len(Revision(dest).parts)==6602
sha=hashlib.sha256(b.raw).hexdigest()
print(dest,sha,sum(u.get('id')=='701' for u in c.values()),max(errs))
(K/'V47_工作记录.md').write_text(f"""# 施里芬 V47 甲板通行与系泊细节

[游戏目录同版存档](Schlieffen_V47.na) · [施工中最新 V46 快照](live.na) · [施工起点](input.na) · [局部预览](V47.png)

按 OBJ 放大 15 倍对齐，+Z 朝艏。以最新 V46 重存档保留原有编组及迷彩，替换 14 段挡路栏杆，调整 8 件原斜梯，新增 399 件，净增 385 件，共 6602 件。哈希为 {sha}。

新增 4 件 318 斜梯、12 件上下平台、18 件直梯和固定梯、40 段护栏、32 件梯脚支架、26 件越围板平台及支架。新增 27 件德国 1064/1065 系缆柱，保留 4 件 887。另有 16 件导缆器、8 件绞盘、9 件卷扬机、47 件风口、16 根甲板支柱、6 艘交通艇及 12 件艇座、26 个舱盖、10 个救生圈、10 件救生筏及 20 件支架、60 个舷窗。甲板舾装依 OBJ 分布与实船存档空间布置，部分位置避让栏杆、通道和旧件，使用原版近似件，非逐点复刻。

回读 701 朝向、体积和编组，958 件涂装片仍只属 0 号组且关闭物理。按网格接触图核对新增件，无孤立构件。两处原有斜梯与上层栏杆的平面投影相交，三维间隔检查通过。预览使用局部裁切与基础色，未做游戏实测。后续以游戏目录重存档为准。

[清单](record.json) · [变更与哈希](Schlieffen_V47_check.json) · [连接检查](contacts.json) · [生成](build.py) · [重存合并](merge.py) · [回读](check.py)
""",encoding='utf8')
