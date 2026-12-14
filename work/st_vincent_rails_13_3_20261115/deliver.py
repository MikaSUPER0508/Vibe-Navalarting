from pathlib import Path
from datetime import datetime,timezone,timedelta
import hashlib,json,os,shutil,tempfile,zipfile

HERE=Path(__file__).resolve().parent
OUTPUT=HERE.parent.parent/'outputs/St_Vincent_V13_3_Outer_Railings'
SOURCE=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\HMS St Vincent V13.2 - Flared Bulwarks and Decks.na')
START='91a90e180d8ef196aac496c25c1d67371ac5f43682e7100fa51aa7f174f3340d'
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save_json(p,r):Path(p).write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')

def main():
    build=json.loads((HERE/'build_report.json').read_text('utf-8'))
    validation=json.loads((HERE/'validation.json').read_text('utf-8'))
    render=json.loads((HERE/'previews/rails_render.json').read_text('utf-8'))
    diff=json.loads((HERE/'structural_diff.json').read_text('utf-8'))
    candidate=Path(build['candidate']);sha=digest(candidate)
    assert validation['passed'] and diff['passed']
    assert sha==build['sha256']==validation['sha256']==render['sha256']
    assert digest(SOURCE)==START==digest(HERE/'input/original.na')
    target=SOURCE.parent/candidate.name
    zippath=OUTPUT.with_suffix('.zip')
    assert not target.exists() and not OUTPUT.exists() and not zippath.exists()
    now=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    visual=dict(passed=True,sha256=sha,render_manifest_sha256=render['sha256'],rendered_views=8,
        inspected_features=['Hull perimeter upper and lower wires only','No additions on upper platforms',
            'Bow and stern tight corners follow the current deck geometry','Original openings and obstacle gaps retained',
            'Existing current V13.2 geometry and colors retained'],
        original_unsupported_parts_preserved=491,game_runtime_test=False)
    save_json(HERE/'visual_review.json',visual)
    OUTPUT.mkdir(parents=True,exist_ok=False)
    shutil.copy2(candidate,OUTPUT/candidate.name)
    (OUTPUT/'backup').mkdir();shutil.copy2(HERE/'input/original.na',OUTPUT/'backup'/SOURCE.name)
    recovery=OUTPUT/'recovery';recovery.mkdir()
    for name in ('study.py','routes.py','geometry.py','build.py','validate.py','deliver.py',
        'parts.json','floor_candidates.json','existing_stanchions.json','input_audit.json',
        'route_study.json','build_report.json','validation.json','structural_diff.json','views.json','visual_review.json'):
        shutil.copy2(HERE/name,recovery/name)
    shutil.copytree(HERE/'input',recovery/'input');shutil.copytree(HERE/'tools',recovery/'tools',ignore=shutil.ignore_patterns('__pycache__'))
    previews=OUTPUT/'previews';previews.mkdir()
    shutil.copy2(HERE/'previews/rails_render.json',previews/'rails_render.json')
    for view in render['views']:shutil.copy2(view['file'],previews/Path(view['file']).name)
    pending=None
    try:
        with tempfile.NamedTemporaryFile(prefix='.codex-outer-rails-',suffix='.pending',dir=target.parent,delete=False) as stream:
            pending=Path(stream.name);stream.write(candidate.read_bytes());stream.flush();os.fsync(stream.fileno())
        assert digest(pending)==sha and digest(SOURCE)==START
        os.link(pending,target)  # Atomic new-file publication; fails if target exists.
    finally:
        if pending is not None:pending.unlink(missing_ok=True)
    assert digest(target)==sha and digest(SOURCE)==START
    installation=dict(passed=True,created_at_china_time=now,installed_file=str(target),sha256=sha,
        input_file=str(SOURCE),input_sha256=START,original_save_unchanged=True,
        backup_file=str(OUTPUT/'backup'/SOURCE.name),actual_parts=5886,added_parts=241,
        added_horizontal_rods=218,added_stanchions=23,original_parts_retained=5645,
        scope='Hull outer perimeter only, two horizontal wires per segment',byte_verified=True,game_runtime_test=False)
    save_json(HERE/'installation.json',installation);save_json(OUTPUT/'installation.json',installation)
    text=f'''# V13.3 舰体外沿双横线栏杆

根据用户最新范围，仅在舰体外沿增加栏杆；每段仅上、下两道横线。没有给上层平台、舰桥、围板或其他甲板增加栏杆。

使用本次读取的游戏目录 V13.2（5645 件），保留用户在上次交付后进行的修改。原 V13.2 保持不变，副本位于 backup。

- 新增 218 件横线（109 对）和 23 件端部/转角立柱，共 241 件。最终总件数 5886。
- 原有 185 根舰体外沿立柱全部保留，其中 181 根与横线实际连接；原有障碍区和缺口处的原件不作移动。
- 下横线距立柱参考甲板面约 0.20 m，上横线约 1.05 m；横线直径 0.018 m，补充立柱直径 0.035 m。
- 所有新件均为可编辑原生 0 号细圆杆，色号 5E6161、gloss 20，忽略物理；新件加入原 Deck and edging 编组。其他原编组及全部 5645 件原零件的属性保持不变。
- 平直处横线可跨原立柱，弯角处分段；舰艏、舰艉紧转角采用当前甲板网格内收的导线补点，不将横线直接拉过弯角。沿用现有立柱的四处较大间断，并避让能解析的原有构筑物。

输入 SHA256：{START}
交付 SHA256：{sha}
游戏存档：{target}

离线验证通过：最终 XML、原件/编组保护、每段恰好两道横线、原生圆杆正体积、立柱整圈脚截面落点、横线接点、以及对现有 0/701 几何的全杆避障。新立柱入甲板约 0.0241–0.0259 m，接点最大量化间隙约 0.000015 m。新件中心线到甲板外边界的采样距离不超过约 0.222 m。

本次未在游戏中加载。离线预览是基础色模型；491 件其他原生/模组部件的几何未解析，完整保留在存档中，未纳入杆体避障计算，不能据此宣称游戏材质、模组和运行效果已验证。

恢复资料位于 recovery，最终预览位于 previews。基于当前 input/original.na 的原生坐标，单位为米、变换为恒等、没有 OBJ 放大倍率。可用 Python（numpy/scipy/shapely/pillow）执行 study.py → routes.py → build.py → validate.py 重建本地候选；已有预览使用 Blender 4.1.1。routes.py 内的上层表面数据仅为输入诊断，build.py 不对其造件。

继续修改前应重新读取游戏中的实际存档；不要直接把冻结候选覆盖用户后续保存的文件。初期扩大到上层平台的试作已排除，不属于本次交付或恢复入口。
'''
    (OUTPUT/'说明.md').write_text(text,encoding='utf-8')
    state=f'''# Completed and frozen

Completed: {now}
Source: {SOURCE}
Starting source hash: {START}
Final candidate: {candidate}
Final hash: {sha}
Installed new file: {target}
Output: {OUTPUT}
ZIP: {zippath}

User's final scope: HULL OUTER PERIMETER ONLY. Exactly two horizontal wires per segment.
5645 originals retained unchanged; added 218 native 0 horizontal rods and 23 native 0 posts = 241 additions; total 5886.
Source current V13.2 includes user changes after the preceding V13.2 delivery; do not substitute the earlier f181... snapshot.
Structure, geometry and final previews PASS; game runtime NOT tested.
All 491 unsupported original native/mod parts preserved. No upper-platform railing additions.
Input geometry uses native meters, identity transform; no OBJ.
Current model and preview manifest share the final hash. Diagnostics/first and previews_first are rejected and must not be installed.
For future changes, snapshot and audit the actual newly requested save first.
'''
    (HERE/'STATE.md').write_text(state,encoding='utf-8');(recovery/'STATE.md').write_text(state,encoding='utf-8')
    files=sorted(p for p in OUTPUT.rglob('*') if p.is_file())
    checksums={p.relative_to(OUTPUT).as_posix():digest(p) for p in files}
    save_json(OUTPUT/'files_sha256.json',checksums);files.append(OUTPUT/'files_sha256.json')
    with zipfile.ZipFile(zippath,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        for p in files:z.write(p,arcname=OUTPUT.name+'/'+p.relative_to(OUTPUT).as_posix())
    with zipfile.ZipFile(zippath) as z:
        assert z.testzip() is None
        for p in files:assert hashlib.sha256(z.read(OUTPUT.name+'/'+p.relative_to(OUTPUT).as_posix())).hexdigest()==digest(p)
    verification=dict(passed=True,zip=str(zippath),sha256=digest(zippath),members_verified=len(files),crc_passed=True,
        installed_hash=digest(target),source_unchanged=digest(SOURCE)==START)
    save_json(HERE/'archive_verification.json',verification)
    save_json(OUTPUT.with_name(OUTPUT.name+'_archive_verification.json'),verification)
    print(json.dumps(dict(installation=installation,archive=verification),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
