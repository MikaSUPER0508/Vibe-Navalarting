from pathlib import Path
import hashlib
import json
from zipfile import ZIP_DEFLATED, ZipFile

from build import SKILL_SCRIPTS
from solid import BASELINE, D, MODEL, OUT, SOURCE, sha


def main():
    verification = OUT/'GW96_Hull_Solid_Verification.json'
    report = json.loads(verification.read_text(encoding='utf-8'))
    structure = D/'solid_structure_audit.json'
    assert report['model_sha256']==sha(MODEL)==json.loads(structure.read_text(encoding='utf-8'))['sha256']
    assert report['baseline_sha256']==sha(BASELINE) and report['source_sha256']==sha(SOURCE)
    assert report['parts']<=1200
    group_name='Black waterline band'
    distance=report['final_outer_to_original_outer']
    readme=f'''# GW96 实心船体

基于原 GW96 存档和 `gw96hull.obj` 重建。坐标和单位沿用原稿，+Z 为舰艏，Y=0 为设计水线。保留原斜艏和艉部阶梯甲板。艉部两处重合交界按最外层裁接，另补闭顶部窄缝。

全船 {report['parts']:,} 个原生 701 实体，件数上限为 1,200。船壳从外缘向内以共边实体填满。黑色水线带位于 Y=0 至 Y=+0.75 m，单独编组，共 {report['groups'][group_name]} 件。

新版外表面至原模型的三维抽样误差 P95 为 {distance['p95_m']*100:.2f} cm，最大值为 {distance['max_m']*100:.2f} cm。反向抽样也包含旧版艉部被遮挡的内层面。已回读检查各零件朝向、正体积、分层高度和内部覆盖。游戏内加载、碰撞和浮航尚未核验。

`GW96_Hull_Solid_Sections.png` 为实际存档网格的截面对照。`GW96_Hull_Solid_Verification.json` 记录几何验收。源 OBJ 和原空心存档位于 `rebuild`，重建需 Python、NumPy、SciPy、Shapely（GEOS 支持约束三角剖分）、NetworkX、Pillow、Trimesh 和 Rtree。在 `rebuild` 执行 `python solid_band.py` 与 `python solid_verify.py`，产物位于 `rebuild/output`。
'''
    members={
        MODEL.name:MODEL, verification.name:verification,
        'GW96_Hull_Solid_Comparison.png':OUT/'GW96_Hull_Solid_Comparison.png',
        'GW96_Hull_Solid_Sections.png':OUT/'GW96_Hull_Solid_Sections.png',
        'rebuild/GW96_Hull.na':BASELINE,'rebuild/source/gw96hull.obj':SOURCE,
        'rebuild/native_geometry.py':SKILL_SCRIPTS/'native_geometry.py',
        'rebuild/meshops.py':D.parent/'thunder_stage1/meshops.py',
        'rebuild/solid_structure_audit.json':structure,
    }
    for name in ('build.py','build.json','survey.py','verify.py','preview.py','solid.py','solid_band.py',
                 'solid_verify.py','envelope.py','solid_band_build.json'):
        members[f'rebuild/{name}']=D/name
    manifest={archive:sha(path) for archive,path in members.items()}
    readme_bytes=readme.encode('utf-8')
    manifest['README.md']=hashlib.sha256(readme_bytes).hexdigest()
    archive=OUT.parent/'GW96_Hull_Solid_Delivery.zip'
    with ZipFile(archive,'w',ZIP_DEFLATED) as z:
        for name,path in members.items():
            z.write(path,name)
        z.writestr('README.md',readme_bytes)
        z.writestr('SHA256.json',json.dumps(manifest,indent=2))
    with ZipFile(archive) as z:
        assert z.testzip() is None
        assert all(hashlib.sha256(z.read(name)).hexdigest()==digest for name,digest in manifest.items())
    print(archive,archive.stat().st_size,sha(archive))


if __name__=='__main__':
    main()
