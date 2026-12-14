from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import hashlib,json,os
from rebuild_hull import D,OUT,NAME,OLD,BASE,REF,B
def sha(b):
    return hashlib.sha256(b).hexdigest()
m=json.loads((D/'manifest.json').read_text('utf8'))
q=json.loads((D/'verification.json').read_text('utf8'))
model=(OUT/NAME).read_bytes()
assert sha(model)==m['sha256']==q['sha256']
assert m['combined_total']==q['combined_total']<=2000
assert not q['orientation_fail'] and not q['folds']
assert sha(OLD.read_bytes())==m['input_sha256']
gap=max(j['sampled_world_space_gap_bound_m'] for j in q['end_joint_sections'])*1000
node_gap=max(j['max_vertex_gap_m'] for j in q['regular_frames'])*1000
doc=f"""# 雷暴船体重制

| 项目 | 件数 |
| --- | ---: |
| 重制船体 | {m['hull_parts']} |
| 现有上层建筑毛胚 | {m['unchanged_separate_parts']['雷暴_上层建筑毛胚-.na']} |
| 现有双烟囱 | {m['unchanged_separate_parts']['雷暴_烟囱.na']} |
| 合装 | {m['combined_total']} / 2000 |

源模型仍以 OBJ 原点等比放大 15 倍，+Z 朝艏。将本包的船体与《雷暴第一阶段修订》中的上层建筑毛胚和烟囱按原点合装。

中段船壳按共享横截面闭合，左右舷由同一轮廓生成。甲板沿对应的舷弧铺设横向梁拱，甲板和源形凸缘统一用色 #535F67。艏柱和锚窝一带保留源网格形状，反曲艉底和艉封口保留局部源曲面。艏部的锚链开口保留凹入形态，左右铁锚依据各自源网格重建。末端曲面和铁锚的细小面经过归并。船体附属编组内有舰艏绞盘与声呐罩。

## 离线验收

- 逐件从成品读取 {q['orientation_701_count']} 个 701 号件，在实际世界坐标核对 ABCD 面法向朝 +Z，且四角平均 Z 高于 I–IV 面。
- 中段 {len(q['regular_frames'])} 处放样站的对应顶点按 1 毫米阈值比较，最大抽样差为 {node_gap:.5f} 毫米。艏艉两处过渡与共同源截面的三维采样距离上界最大为 {gap:.3f} 毫米。
- 全部部件实际三角网格为正体积，701 参数网格的方向抽样通过。断面拼缝统计与源模型到新表面的形状近似是两个量。
- 验证完成于离线环境。游戏内导入、碰撞、浮力和排水量待验证。

## 续作

原始输入 `雷暴.obj` 的 SHA-256 为 `{m['source_sha256']}`。先将现有《雷暴第一阶段修订》中的三份 .na 放在 `outputs/雷暴_第一阶段_修订`，将首版建模脚本及源 OBJ 缓存恢复到 `work/thunder_stage1`。原船体 SHA-256 为 `{m['input_sha256']}`。本包 `续作/work/thunder_hull_rebuild` 放回同名目录。使用 Python、NumPy、SciPy、Shapely、Pillow 运行 `rebuild_hull.py` 后执行 `verify_hull.py`。
"""
script_names=['survey.py','trim.py','loft.py','orientation.py','rebuild_hull.py','verify_hull.py','check_joins.py','manifest.json','verification.json','build_sections.npz']
files={NAME:model,'README.md':doc.encode('utf8')}
for n in ('船体重制对照.png','艏艉与锚区对照.png'):
    files[n]=(OUT/n).read_bytes()
for n in script_names:
    files[f'续作/work/thunder_hull_rebuild/{n}']=(D/n).read_bytes()
h={k:sha(v) for k,v in files.items()}
dest=OUT.parent/'雷暴_船体重制.zip'
tmp=dest.with_suffix('.tmp')
with ZipFile(tmp,'w',ZIP_DEFLATED,compresslevel=6) as z:
    for k,v in files.items():z.writestr(k,v)
    z.writestr('SHA256.json',json.dumps(h,ensure_ascii=False,indent=2))
with ZipFile(tmp) as z:
    assert z.testzip() is None
    assert all(sha(z.read(k))==v for k,v in h.items())
os.replace(tmp,dest)
print(json.dumps({'name':dest.name,'bytes':dest.stat().st_size,'max_transition_gap_mm':gap,'hull':m['hull_parts'],'total':m['combined_total']},ensure_ascii=False))

