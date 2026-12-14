from pathlib import Path
import datetime
import hashlib
import json
import os
import shutil
import xml.etree.ElementTree as ET
import zipfile

D=Path(__file__).resolve().parent
OUTPUTS=D.parent.parent/'outputs'
NAME='V12_Upper_Structure_Anchor_Recess'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def document(name):
    return json.loads((D/name).read_text('utf8'))


def write(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')


def main():
    spec=document('sources.json')
    build=document('build_report.json')
    checks=document('validation.json')
    preview=document('after/all_render.json')
    source=Path(spec['ship']['path'])
    reference=Path(spec['altfater']['path'])
    candidate=D/'candidate.na'
    candidate_hash=sha(candidate)
    assert build['candidate_sha256']==checks['candidate_sha256']==preview['candidate_sha256']==candidate_hash
    assert sha(source)==sha(D/'input.na')==spec['ship']['sha256']
    assert sha(reference)==spec['altfater']['sha256']
    assert sha(spec['historical_obj']['path'])==spec['historical_obj']['sha256']
    assert checks['anchor']['accepted_by_installed_game_codec_and_spline_evaluator']
    assert preview['freeform_from_installed_spline_evaluator']
    target=source.with_name(NAME+'.na')
    folder=OUTPUTS/('Petropavlovsk_'+NAME)
    archive=folder.with_suffix('.zip')
    assert not target.exists() and not folder.exists() and not archive.exists()
    total=len(ET.parse(candidate).findall('./ship/part'))
    assert total==checks['scope']['result']
    stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    checkpoint=OUTPUTS/'checkpoints'/(stamp+'_Petropavlovsk_V12')
    safeguard=checkpoint/'before'
    safeguard.mkdir(parents=True)
    for p in sorted(source.parent.glob(source.stem+'.*')):
        if p.is_file():
            copied=shutil.copy2(p,safeguard/p.name)
            assert sha(copied)==sha(p)
    assert sha(safeguard/source.name)==spec['ship']['sha256']

    folder.mkdir(parents=True)
    delivered=folder/target.name
    shutil.copy2(candidate,delivered)
    shutil.copytree(safeguard,folder/'before')
    for key in ('build_report.json','validation.json','sources.json','rail_prefab_measurements.json'):
        shutil.copy2(D/key,folder/key)
    view=folder/'previews';view.mkdir()
    shutil.copy2(D/'after'/'all_render.json',view/'render_manifest.json')
    for name in preview['views']:
        shutil.copy2(D/'after'/(name+'.png'),view/(name+'.png'))
    bins=folder/'recovery';bins.mkdir()
    for key in ('survey.py','study.py','survey_rails.py','read_rails.py','model.py','floor_edit.py','waves.py',
                'rail_edit.py','analyze_anchor.py','anchor_edit.py','build.py','evaluate_freeform.ps1','validate.py','render.py','publish.py'):
        shutil.copy2(D/key,bins/key)
    rails=sum(len(t['new_rail_records']) for t in build['upper_rails'])
    main_rails=len(build['main_deck_rails']['new_rails'])
    circles=sum(t['round_type0'] for t in checks['floors'])
    deepest=min(q['minimum_distance_to_original_edge_m'] for q in checks['floors'])
    largest_angle=max(q['max_actual_plane_error_degrees'] for q in checks['wave_braces'])
    text=f"""彼得罗巴甫洛夫斯克 V12

底稿为 V11_Upper_Structure_Blank.1.na。成品 {total} 件。
上层建筑形状按 V11.1 的实际零件重分段，并与原 V11 使用的完整彼得罗 OBJ（×15）对照。Altfater 存档作为原生栏杆及自由船体构造参考。

三处挡浪板共 12 件加固调整为垂直于所在板段。挡浪板三角网格自身略有扭曲，按实际两面平均定向，两面最大角度偏差 {largest_angle:.2f}°。复核了加固根部及甲板接触。
{len(build['floors'])} 个标高的地板改为纵向矩形和梯形。圆台使用 0 号件，核对了 {circles} 个圆形地板。一般地板两侧各收约 0.05 米，按实际边界检查，最小实测退距 {deepest:.4f} 米。现有涂色和分区取自 V11.1。
OBJ 的开敞栏杆段改用 800–815 系列。上层新增 {rails} 件，舷侧与 OBJ 对应处换成 {main_rails} 件。现有 12 件原生栏杆保留类型和朝向，随甲板边缘调整底脚约 0.03–0.06 米。
原黑色锚穴组成的 34 件 701 换为 1 件 1669，外侧仍遵循原有开口。内衬沿锚冠让位。铁锚、锚链和紧邻锚穴的舷侧栏杆保留原有位置。

原生存档差异、地板边界和栏杆脚网格检查通过。1669 已通过本机游戏的格式解析和样条求值，铁锚实际网格的复核采样未发现伸入新内衬。预览采用基础色。游戏内完整载入尚未测试。
before 内是本次使用的 V11.1 底稿。recovery 内保留构造与检查脚本，依赖当前项目的 OBJ 数据和本机游戏部件。
"""
    (folder/'说明.txt').write_text(text,'utf8')

    pending=target.with_suffix('.pending')
    with pending.open('xb') as f:
        f.write(candidate.read_bytes())
        f.flush()
        os.fsync(f.fileno())
    assert sha(pending)==candidate_hash
    assert sha(source)==spec['ship']['sha256'] and not target.exists()
    os.rename(pending,target)
    assert sha(target)==sha(delivered)==candidate_hash
    assert sha(source)==spec['ship']['sha256'] and sha(reference)==spec['altfater']['sha256']
    result=dict(installed=True,installed_file=str(target),sha256=candidate_hash,parts=total,
                input_file=str(source),input_sha256=spec['ship']['sha256'],
                checkpoint=str(checkpoint),backup=str(safeguard/source.name),
                output_folder=str(folder),archive=str(archive),game_runtime_test=False)
    write(folder/'installation.json',result)
    write(checkpoint/'installation.json',result)
    manifest={p.relative_to(folder).as_posix():sha(p) for p in folder.rglob('*') if p.is_file()}
    write(folder/'files_sha256.json',manifest)
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as f:
        for p in sorted(folder.rglob('*')):
            if p.is_file():
                f.write(p,p.relative_to(folder).as_posix())
    with zipfile.ZipFile(archive) as f:
        assert f.testzip() is None
        assert all(hashlib.sha256(f.read(p)).hexdigest()==h for p,h in manifest.items())
    result['archive_sha256']=sha(archive)
    write(D/'STATE.json',result)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
