import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import zipfile

import numpy as np

from survey_v7 import HERE, OBJ, INPUT, LIVE, FINAL, sha, source
from survey import PROJECT, WORK
from build_v7 import PART_LIMIT, ANCHOR


OUTPUT=Path('D:/Codex/Schlieffen_V7')
VIEWS=('Schlieffen_V7_3D.html','Hawse_Orbit.gif','Orbit_Inspected.png','Bow_3Way.png',
       'Stern_3Way.png','Upper_and_Belt.png')


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def install(expected):
    dest=LIVE.with_name(FINAL.name)
    if dest.exists():
        if sha(dest)==expected and sha(LIVE)==sha(INPUT):
            return dest
        raise FileExistsError(dest)
    with tempfile.NamedTemporaryFile(dir=LIVE.parent,prefix='.schlieffen-v7-',suffix='.pending',delete=False) as file:
        temp=Path(file.name)
        with FINAL.open('rb') as candidate:
            shutil.copyfileobj(candidate,file)
        file.flush()
        os.fsync(file.fileno())
    try:
        assert sha(temp)==expected and sha(LIVE)==sha(INPUT)
        temp.rename(dest)
    finally:
        temp.unlink(missing_ok=True)
    assert sha(dest)==expected and sha(LIVE)==sha(INPUT)
    return dest


def source_patch(path):
    with path.open('w',encoding='utf8',newline='\n') as stream:
        stream.write('# Source OBJ at 15x scale in NavalArt coordinates. +X starboard, +Y up, +Z forward.\n')
        index=1
        for i,(label,f) in enumerate(zip(('Hull_Bow','Foredeck','Hull_Stern','Afterdeck','Stern_Pipe'),source())):
            f=f[f[:,:,2].max(1)>100.] if i<2 else f[f[:,:,2].min(1)<-100.]
            v,faces=np.unique(f.reshape(-1,3),axis=0,return_inverse=True)
            stream.write(f'o {label}\n'); np.savetxt(stream,v,fmt='v %.8f %.8f %.8f')
            np.savetxt(stream,faces.reshape(-1,3)+index,fmt='f %d %d %d'); index+=len(v)


def report(q,b):
    geom=q['geometry']; safety=q['channels']
    max_seam=max(x['max_m']*1000 for x in q['seams'].values())
    rows=['# 施里芬 V7 复核说明','',
          f'当前版本共 **{geom["parts"]} 件**，上限 **{PART_LIMIT} 件**。锚窝与锚筒组 **{q["groups"][ANCHOR]["after"]} 件**，底稿 V6 为 335 件。',
          '', '## 先检查 3D','',
          '打开 `Schlieffen_V7_3D.html`。可以拖动旋转、滚轮缩放，分别选择左艏、右艏和舰艉，切换外观、剖切、仅圆口和锚筒、甲板链口。HTML 内嵌由成品 XML 读出的实际原生网格，无需联网。`Hawse_Orbit.gif` 是环绕动画，`Orbit_Inspected.png` 是已检查的透视取样。',
          '', '三处舷侧外口和三处甲板链口均为圆。真实源三角面用在周边孔窝。每处采用原版 1148 长管、短圆口和厚壁转接，0 号用于实心甲板小件。锚链留给用户手工装配。',
          '', '## 编组及验收','', '| 编组 | V6 | V7 |','| --- | ---: | ---: |']
    rows.extend(f'| {k} | {v["before"]} | {v["after"]} |' for k,v in q['groups'].items())
    armor=max(a['max_mm'] for level in q['armor']['joints'].values() for a in level.values())
    rows.extend(['',f'同编组的旧板合并了 {len(b["details"]["merged_existing_sections"])} 道纵向分段。艏艉新外板加密后，`实体船壳` 编组净增。13 件绿色标记所在的斜棱装甲带按 OBJ 贴合上层船壳并还原灰色。新增上层结构取样了舰桥、艉楼、烟囱基座等主要体量，舾装细节仍有简化。',
        '',f'701 ABCD 朝艏通过 **{geom["axes_ok"]}/{geom["axes_total"]}**。承重 701 最小厚度 **{geom["physical_701_min_width_m"]:.5f} m**，最小体积 **{geom["physical_701_min_volume_m3"]:.8f} m³**。计入涂装后，全部 701 的最小厚度为 {geom["all_701_min_width_m"]:.5f} m，最小体积为 {geom["all_701_min_volume_m3"]:.8f} m³。低于阈值的 {geom["exempt_existing_paint"]} 件均为原有的关物理涂装件。新增和修改的几何通过五位小数审计。',
        '',f'新旧船壳、勾边与斜棱的测点最大接缝误差为 **{max_seam:.3f} mm**。四层水线交界最大横向差为 **{armor:.3f} mm**。',
        '', '## 相对 15 倍 OBJ 的形状偏差','', '|范围|成品→OBJ 中位 / 最大（m）|OBJ→成品 中位 / 最大（m）|','|---|---:|---:|'])
    for key,label in [('bow_upper_right','艏部新外壳'),('bow_upper_left','左艏镜像外壳'),('stern_upper','艉部新外壳'),
                      ('hawse_starboard','右艏锚窝'),('hawse_port','左艏锚窝'),('hawse_stern','舰艉锚窝')]:
        ref=q['deviation'][key];a=ref['final_to_obj'];v=ref['obj_to_final']
        rows.append(f'|{label}|{a["median_m"]:.5f} / {a["max_m"]:.5f}|{v["median_m"]:.5f} / {v["max_m"]:.5f}|')
    lines=q['whole_end_transverse_projection']
    rows.extend(['','反向峰值含圆口、甲板口改造后被替换的源面。横向全段抽样包含沿用 V6 的原船体。',
                 f'全段横向断面误差中位数及最大值，艏部为 {lines["bow"]["median_m"]:.5f} m 和 {lines["bow"]["max_m"]:.5f} m，艉部为 {lines["stern"]["median_m"]:.5f} m 和 {lines["stern"]["max_m"]:.5f} m。','',
                 '## 圆口和通径','', '|位置|舷侧外口内径（m）|甲板链口内径（m）|长管内径（m）|通径最外一圈探针半径（m）|','|---|---:|---:|---:|---:|'])
    for key,label in [('BowR','右艏'),('BowL','左艏'),('Stern','舰艉')]:
        p=safety[key];v=p['visible_circles'];a=v['circular_mouth']['inner_diameter_m'];d=v['circular_deck_rim']['inner_diameter_m']
        rows.append(f'|{label}|{a:.4f}|{d:.4f}|{p["inner_diameter_m"]:.4f}|{p["probes"][-1]["radius_m"]:.4f}|')
    rows.extend(['','三处圆口前方与长管轴向的抽样均无阻挡，长管未检出高出甲板或超出船壳包络。圆口后方近周缘可看见实际渐缩壁。游戏内材质、碰撞和闪面尚未实测。',
                 '', '`evidence/Verification.json` 是分项数据。`baseline/` 含实际 V6 底稿，`reference/` 的局部 OBJ 已乘 15。',
                 '', '复跑回读时，把根目录 V7、`evidence/Build.json` 和底稿 V6 放入 `reproduction/work/schlieffen_v7/`，并将底稿命名为 `Input_V6.na`。把原始未缩放 OBJ 放在 `reproduction/work/schlieffen_v4/Source.obj`。安装 NumPy、Shapely 和 Pillow 后，用 Python 运行 `check_v7.py`。'])
    path=OUTPUT/'Gemini_复核说明.md';path.write_text('\n'.join(rows)+'\n',encoding='utf8')
    return path


def main():
    q=read(OUTPUT/'Verification.json');b=read(HERE/'Build.json');g=q['geometry']
    assert b['filename']==FINAL.name and g['parts']<=PART_LIMIT and 120<=q['groups'][ANCHOR]['after']<=150
    assert b['candidate']==q['sha']==sha(FINAL) and b['input']==sha(INPUT)==sha(LIVE)
    assert q['structure'] and q['diff'] and not q['green_remaining'] and not q['exact_bow_mirror_701_failures']
    assert not any(g[k] for k in ('front_failed','nonpositive','subminimum_physical','serious_fold'))
    assert max(x['max_m'] for x in q['seams'].values())<=.001
    assert max(q['mirrored_stock_max_vertex_error_m'].values())<=.001
    for tube in q['channels'].values():
        assert tube['hull_envelope_tube_protrusion_m']<=.00005 and tube['tube_above_deck_m']<=.00005
        assert not any(p['blocked_rays'] for p in tube['probes'])
        assert not any(p['blocked_before_lip'] for p in tube['visible_circles']['circular_mouth']['normal_aperture_probes'])
    assert q['sha'] in (OUTPUT/VIEWS[0]).read_text(encoding='utf8')
    assert all((OUTPUT/name).stat().st_size>0 for name in VIEWS)
    final_copy=OUTPUT/FINAL.name;shutil.copyfile(FINAL,final_copy);assert sha(final_copy)==q['sha']
    src=OUTPUT/'Schlieffen_15x_Ends.obj';source_patch(src)
    guide=report(q,b)
    members={FINAL.name:final_copy,guide.name:guide,'baseline/施里芬_船体阶段1_V6.na':INPUT,
        'reference/Schlieffen_15x_Ends.obj':src, VIEWS[0]:OUTPUT/VIEWS[0],
        **{f'views/{n}':OUTPUT/n for n in VIEWS[1:]},
        **{f'evidence/{n}':OUTPUT/n for n in ('Verification.json','Structure.json','Diff.json')},
        'evidence/Build.json':HERE/'Build.json'}
    files=[*HERE.glob('*.py'),HERE/'orbit_view.html',
        *(HERE.parent/'schlieffen_v6'/n for n in ('study_v6.py','mesh_patch.py','build_v6.py','check_v6.py','Build.json')),
        *(HERE.parent/'schlieffen_v5'/n for n in ('study.py','Build.json','Stations.npz','施里芬_船体阶段1_V5.na')),
        *(WORK/n for n in ('survey.py','sections.py','anchor_probe.py','probe.py','rebuild.py','validate.py','delivery.py','Input_V3.na')),
        *(PROJECT/'NavalArt_Agent_Kit/navalart-native-shipwright/scripts'/n for n in ('native_geometry.py','inspect_custom_part.py','audit_na.py')),
        PROJECT/'work/grozovoi_v12/native.npz',PROJECT/'work/petro_v14_full_audit_20261121/local_prefabs.npz']
    members.update({f'reproduction/{x.relative_to(PROJECT).as_posix()}':x for x in files})
    checks={n:sha(x) for n,x in members.items()}
    manifest=dict(candidate_sha256=q['sha'],input_v6_sha256=sha(INPUT),raw_obj_sha256=sha(OBJ),scale=15,parts=g['parts'],
                  game_runtime=False,members=checks)
    archive=OUTPUT/'Schlieffen_V7_Gemini.zip';pending=archive.with_suffix('.pending')
    with zipfile.ZipFile(pending,'w',zipfile.ZIP_DEFLATED) as z:
        for name,file in members.items():
            z.write(file,name)
        z.writestr('Manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    with zipfile.ZipFile(pending) as z:
        assert z.testzip() is None and all(hashlib.sha256(z.read(n)).hexdigest()==h for n,h in checks.items())
    pending.replace(archive)
    dest=install(q['sha'])
    (HERE/'Installation.json').write_text(json.dumps(dict(manifest,installed=str(dest),baseline=str(LIVE)),
                                                         ensure_ascii=False,indent=2),encoding='utf8')
    print('Installed',dest,g['parts'],q['sha']);print('Archive',archive)


if __name__=='__main__':
    main()
