from pathlib import Path
import hashlib
import json
from zipfile import ZIP_DEFLATED, ZipFile

from build import D, MODEL, OUT, SKILL_SCRIPTS, SOURCE, sha


def main():
    ver = OUT/'GW96_Hull_Verification.json'
    r = json.loads(ver.read_text(encoding='utf-8'))
    audit = D/'structure_audit.json'
    assert r['model_sha256']==sha(MODEL)==json.loads(audit.read_text(encoding='utf-8'))['sha256']
    assert r['source_sha256']==sha(SOURCE) and r['total_parts']<=1200
    readme = '''# GW96 船体

依据 `gw96hull.obj` 生成独立 NavalArt `.na` 存档。保持 OBJ 的 X/Y/Z 坐标和原尺寸，按米制解释。+Z 为舰艏，Y=0 为设计水线。主船壳、斜艏、方艉、主甲板及艉部阶梯甲板均取自源几何。水下壳为红褐色，舷侧和甲板采用两种灰色。

存档共 1,156 个原生 701 闭合件，含水下壳 508 件、舷侧 402 件、甲板及艉部平台 246 件。零件从共用源顶点向内生成实体厚度。源 OBJ 的开边保留在艉部甲板和平台交界，未增设封板。存档用于继续搭建，游戏内加载、碰撞及航行性能尚未验证。

最终存档通过 XML 结构、唯一实例号、编组、朝向、体积与采样折叠检查。`GW96_Hull_Verification.json` 记录最终哈希、OBJ 双向表面采样、外壳拼缝及离线轮廓对照。`rebuild/build.json` 记录 OBJ 面至存档零件的映射。

重建需要 Python、NumPy、Pillow、Trimesh 及 Rtree。进入 `rebuild` 后执行 `python build.py` 和 `python verify.py`，结果写至 `rebuild/output`。参考输入保存在 `rebuild/source`。
'''
    members = {
        MODEL.name: MODEL, ver.name: ver, 'GW96_Hull_Comparison.png':OUT/'GW96_Hull_Comparison.png',
        'rebuild/structure_audit.json':audit, 'rebuild/build.json':D/'build.json',
        'rebuild/source/gw96hull.obj':SOURCE, 'rebuild/native_geometry.py':SKILL_SCRIPTS/'native_geometry.py',
    }
    for name in ('build.py','survey.py','verify.py','preview.py'):
        members[f'rebuild/{name}']=D/name
    manifest = {key: sha(path) for key,path in members.items()}
    readme_bytes=readme.encode('utf-8')
    manifest['README.md']=hashlib.sha256(readme_bytes).hexdigest()
    zfile = OUT.parent/'GW96_Hull_Delivery.zip'
    with ZipFile(zfile,'w',ZIP_DEFLATED) as z:
        for key,path in members.items():
            z.write(path,key)
        z.writestr('README.md',readme_bytes)
        z.writestr('SHA256.json',json.dumps(manifest,indent=2))
    with ZipFile(zfile) as z:
        assert z.testzip() is None
        assert all(hashlib.sha256(z.read(k)).hexdigest()==v for k,v in manifest.items())
    print(zfile, zfile.stat().st_size, sha(zfile))


if __name__=='__main__':
    main()
