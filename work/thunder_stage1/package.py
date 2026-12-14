from pathlib import Path
import hashlib,json,os,zipfile
from build import D,OUT
import xml.etree.ElementTree as E

def sha(data):
    return hashlib.sha256(data).hexdigest()

meta=json.loads((D/'manifest.json').read_text('utf8'))
check=json.loads((D/'verification.json').read_text('utf8'))
script_names=['source.py','study.py','meshops.py','upper.py','build.py','verify.py','test_cells.py']
artifact_names=['雷暴_船体.na','雷暴_上层建筑毛胚-.na','合装与甲板.png','锚窝与铁锚对照.png','甲板锚链开口对照.png']
for name,key in zip(artifact_names,('hull','upper')):
    p=OUT/name
    assert sha(p.read_bytes())==meta['parts'][name]['sha256']==check[key]['sha256']
    assert len(E.parse(p).findall('./ship/part'))==check[key]['pieces']

readme=f"""# 雷暴第一阶段

| 存档 | 件数 |
| --- | ---: |
| 雷暴_船体.na | {check['hull']['pieces']} |
| 雷暴_上层建筑毛胚-.na | {check['upper']['pieces']} |
| 合计 | {check['total']} / 2000 |

两份存档均以同一 OBJ 原点为基准，X、Y、Z 等比放大 15 倍，+Z 朝艏，原位合装。为便于返工，锚窝、左右铁锚、甲板与边缘凸起在存档内各自编组。主甲板与凸起均为 `#535F67`。边缘凸起取自本舰源模型甲板上的窄条，转折及原有中断保留，连续近直段作合并，厚度取 0.10 m。

船壳以带厚度的原生 701 号零件组成。长直部与缓曲面经过局部简化。艏部锚窝和甲板锚链开口保留源网格的凹入形状，铁锚和锚链导向面用独立原生零件表达。上层建筑按截面做分层毛胚，烟囱罩及桅杆保留主轴线和可见主体轮廓。上层建筑毛胚中的局部高程和横截面有简化。

原始输入为 `E:/海军素材/模型/雷暴 (2)/雷暴.obj`。
源 OBJ SHA-256 为 `{meta['sha256']}`。

## 验证

从 XML 读回实际的 0/701 网格，核对件数、编组引用、材料色号、单件正体积、701 单元折叠抽样、左右舷锚窝和锚件、甲板开口，以及合装轮廓。对照图使用相同的正交方向和比例。统计文件中的深度误差是可见表面射线栅格抽样，轮廓边界处可能比较到不同深度层。阶段成果已做离线几何核验。游戏内导入和水上性能待验证。

## 续作

用 Python 3、NumPy 和 Pillow。在 `续作/work/thunder_stage1` 放入哈希相同的源 OBJ，依次运行 `source.py`、`study.py`、`build.py`、`verify.py`。需要复查 701 单元时运行 `test_cells.py`。继续编辑优先使用本阶段两份 .na，保留装配坐标。
"""
zip_path=OUT.parent/'雷暴_第一阶段.zip'
temp=zip_path.with_suffix('.tmp')
manifest={}
with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    def add(path,bytes_):
        z.writestr(path,bytes_)
        manifest[path]=sha(bytes_)
    add('README.md',readme.encode('utf-8'))
    for name in artifact_names:
        add(name,(OUT/name).read_bytes())
    for name in script_names+['manifest.json','verification.json','pieces.json']:
        add(f'续作/work/thunder_stage1/{name}',(D/name).read_bytes())
    add('续作/work/thunder_stage1/native_geometry.py',Path(__import__('native_geometry').__file__).read_bytes())
    z.writestr('SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
with zipfile.ZipFile(temp) as z:
    assert z.testzip() is None
    for name,expected in manifest.items():
        assert sha(z.read(name))==expected
os.replace(temp,zip_path)
print(zip_path,zip_path.stat().st_size,sha(zip_path.read_bytes()))

