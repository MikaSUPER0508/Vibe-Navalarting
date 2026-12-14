from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import hashlib,json,os
import revise as R

D,OUT=R.D,R.OUT
manifest=json.loads((D/'manifest.json').read_text('utf8'))
qa=json.loads((D/'verification.json').read_text('utf8'))
assert manifest['total']==qa['total']<=2000
def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()
for key,name in R.BASE_NAMES.items():
    current=hash_bytes((OUT/name).read_bytes())
    assert current==manifest['parts'][name]['sha256']==qa['pieces'][key]['sha256']
    assert manifest['parts'][name]['count']==qa['pieces'][key]['pieces']

dest=OUT.parent/'雷暴_第一阶段_修订.zip'
tmp=dest.with_suffix('.tmp')
paths=list(R.BASE_NAMES.values())+['合装预览.png','平直墙面对照.png','烟囱对照.png']
h,u,f=[qa['pieces'][k]['pieces'] for k in ('hull','upper','funnels')]
notes=f"""# 雷暴第一阶段修订

三份原生 .na 共用雷暴 OBJ 等比放大 15 倍后的坐标，保留 +Z 朝艏与源原点。

| 文件 | PCS |
| --- | ---: |
| 雷暴_船体.na | {h} |
| 雷暴_上层建筑毛胚-.na | {u} |
| 雷暴_烟囱.na | {f} |
| 合计 | {qa['total']} / 2000 |

舰桥和后部甲板室根据稳定的源横截面和外壁平面重建。保留原有退台、外伸平台和开放式围壁。主体墙段上下使用同一平面轮廓，型号 701 的实体保持可编辑。活动平台的小附件与局部倒角保留为毛胚精度。

两座烟囱分别编组，位于源模型安装坐标。烟囱筒体、帽沿和开口按 OBJ 截面分段，开口内保留凹底。外轮廓为 16 段近似，帽沿过渡简化。独立烟囱与上层建筑合装时同用原点。

船体使用第一阶段原文件。甲板色号与边缘凸起、锚窝和铁锚均沿用该版本。原 OBJ SHA-256 为 `{manifest['source_sha256']}`。

## 检查

回读三份 .na 的真实零件和编组，核对合计件数。主体竖直棱柱的上下投影重合。701 网格通过每件 75 点方向抽样。烟囱俯视射线在烟口处可达凹底。资料夹中的栅格深度统计是外层可见表面的抽样。游戏内导入待验证。

## 恢复

继续改造时优先从三份原生存档开始。需要复算时，将首版阶段包按原项目目录还原，源脚本和缓存位于 `work/thunder_stage1`，原始阶段 ZIP 位于 `outputs/雷暴_第一阶段.zip`。将本包 `续作/work/thunder_stage1_walls` 放至相同位置。先按首版阶段包说明准备 `雷暴.obj`、`obj.npz` 与 `components.npz`，再用 Python、NumPy、Pillow、Shapely 2.2 运行 `revise.py` 和 `verify_revision.py`。
"""
resume=['revise.py','flats.py','section_shapes.py','funnels.py','verify_revision.py','manifest.json','planes.json','pieces.json','verification.json']
entries={'README.md':notes.encode('utf8')}
entries.update({p:(OUT/p).read_bytes() for p in paths})
entries.update({f'续作/work/thunder_stage1_walls/{p}':(D/p).read_bytes() for p in resume})
hashes={p:hash_bytes(v) for p,v in entries.items()}
with ZipFile(tmp,'w',ZIP_DEFLATED,compresslevel=6) as z:
    for p,data in entries.items():
        z.writestr(p,data)
    z.writestr('SHA256.json',json.dumps(hashes,ensure_ascii=False,indent=2))
with ZipFile(tmp) as z:
    assert z.testzip() is None
    assert all(hash_bytes(z.read(p))==expected for p,expected in hashes.items())
os.replace(tmp,dest)
print(dest,dest.stat().st_size)

