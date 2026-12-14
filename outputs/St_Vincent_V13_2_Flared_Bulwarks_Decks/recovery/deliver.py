from pathlib import Path
from datetime import datetime,timezone,timedelta
import hashlib,json,os,shutil,tempfile,zipfile

HERE=Path(__file__).resolve().parent
WORKSPACE=HERE.parent.parent
OUTPUT=WORKSPACE/'outputs/St_Vincent_V13_2_Flared_Bulwarks_Decks'
SOURCE=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\HMS St Vincent V13 - Completed Hull.1.na')
STARTING_HASH='9319b6b39575e840a18993acec82a14234e269e20e9cb158a2bdd512a186511e'

def sha(data):return hashlib.sha256(data).hexdigest()
def save_json(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')

def main():
    build=json.loads((HERE/'build_report.json').read_text('utf-8'))
    validation=json.loads((HERE/'validation.json').read_text('utf-8'))
    diff=json.loads((HERE/'structural_diff.json').read_text('utf-8'))
    render=json.loads((HERE/'after/after_render.json').read_text('utf-8'))
    candidate=Path(build['candidate']);data=candidate.read_bytes();digest=sha(data)
    assert validation['passed'] and diff['passed']
    assert digest==build['candidate_sha256']==validation['sha256']==diff['sha256']==render['sha256']
    assert sha(SOURCE.read_bytes())==STARTING_HASH
    assert sha((HERE/'input/original.na').read_bytes())==STARTING_HASH
    target=SOURCE.parent/candidate.name
    assert not target.exists(),'A file with the new save name already exists; do not overwrite it.'
    assert not OUTPUT.exists(),'Choose a new output directory; do not overwrite an existing delivery.'
    zippath=OUTPUT.with_suffix('.zip')
    assert not zippath.exists()
    now=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    visual=dict(passed=True,sha256=digest,preview_sha256=render['sha256'],rendered_views=8,
        reviewed_features=['red lower walls retained, new outward upper bands',
            'both green elevations covered with matching 0.156 m gray platform plates',
            'narrow corners closed with exactly matched native triangle interfaces',
            'existing gaps at unmarked walls retained, including the dark green wall',
            'yellow reference unmodified'],
        preview_omissions=len(render['omitted_parts']),preview_omissions_preserved_in_save=True,
        game_runtime_test=False)
    save_json(HERE/'visual_review.json',visual)
    OUTPUT.mkdir(parents=True,exist_ok=False)
    shutil.copy2(candidate,OUTPUT/candidate.name)
    (OUTPUT/'backup').mkdir()
    shutil.copy2(HERE/'input/original.na',OUTPUT/'backup'/SOURCE.name)
    recovery=OUTPUT/'recovery';recovery.mkdir()
    for name in ('build.py','study.py','topology.py','reference.py','validate.py','deliver.py',
        'parts.json','input_audit.json','build_report.json','topology_FF0000.json','topology_FFFF00.json',
        'reference_measurements.json','orientation.json','validation.json','structural_diff.json',
        'visual_review.json','before_views.json','after_views.json'):
        shutil.copy2(HERE/name,recovery/name)
    shutil.copytree(HERE/'tools',recovery/'tools')
    shutil.copytree(HERE/'input',recovery/'input')
    # Include only views listed in the hash-bound manifests.
    for folder,prefix in (('before','before'),('after','after')):
        manifest_path=HERE/folder/(prefix+'_render.json')
        manifest=json.loads(manifest_path.read_text('utf-8'))
        dest=OUTPUT/'previews'/folder;dest.mkdir(parents=True)
        shutil.copy2(manifest_path,dest/manifest_path.name)
        for item in manifest['views']:shutil.copy2(Path(item['file']),dest/Path(item['file']).name)
    pending=None
    try:
        with tempfile.NamedTemporaryFile(prefix='.codex-v13-2-',suffix='.pending',dir=target.parent,delete=False) as f:
            pending=Path(f.name);f.write(data);f.flush();os.fsync(f.fileno())
        assert sha(pending.read_bytes())==digest
        assert sha(SOURCE.read_bytes())==STARTING_HASH,'Source changed; preserve concurrent edits before installing.'
        # An exclusive hard-link creation publishes a complete new file atomically.
        # It cannot replace either the original or an independently created target.
        os.link(pending,target)
    finally:
        if pending is not None:pending.unlink(missing_ok=True)
    assert target.read_bytes()==data
    assert sha(SOURCE.read_bytes())==STARTING_HASH
    installation=dict(passed=True,created_at_china_time=now,installed_file=str(target),sha256=digest,
        input_file=str(SOURCE),input_sha256=STARTING_HASH,input_left_unchanged=True,
        backup_file=str(OUTPUT/'backup'/SOURCE.name),parts=5644,
        added_bulwarks=248,added_corner_transitions=2,added_decks=22,
        original_parts_retained=5372,byte_verified=True,game_runtime_test=False)
    save_json(HERE/'installation.json',installation)
    save_json(OUTPUT/'installation.json',installation)
    summary=f'''# V13.2 外倾围板与甲板

已完成并另存到游戏 ShipSaves：`{target.name}`。
来源原档保持不变，原档副本位于 backup 文件夹。

- 248 件红色围板各补 1 件外倾上缘，另加 2 件窄转角连接楔块。
- 22 件绿色船体各按实际顶面铺 1 件灰色甲板。两层甲板的底面高度分别为 11.172 和 13.464 m，厚度均为 0.156 m；材质采用邻近平台 68747D。
- 外倾段依照黄色参考：上升 0.1935 m、水平外展约 0.20 m。黄色参考的手工外展实测约 0.176–0.229 m，本次采用连续一致的名义外展量。
- 总件数 5644（原有 5372 + 外倾段 248 + 转角连接 2 + 甲板 22）。原有零件、颜色、物理、未知类型部件与编组归属均保留；新件继承对应原件的编组。
- 红、绿、黄色标记保留，新增围板为红色，新增甲板为灰色。深绿色围板 3696 不是本次绿色船体铺板对象，保持原状。

输入 SHA256：{STARTING_HASH}
交付 SHA256：{digest}

最终 XML、实际 701 三角面、正体积、外露面的平面度、接缝、甲板覆盖和编组检查通过。外倾上缘接点共同量化到 5 位小数；原件未作精度重写。一处原有接头的顶点不一致在新增件上用正确斜接处理，最大下缘角点改变量约 0.00386 m，竖向接触误差不超过 0.0000017 m。

窄灰色转角 3405/3412 原件不改动；其上方通过红色实心楔块收束外倾段。相关原生内部四边形为非平面界面，已逐个匹配两侧实际三角面的对角线和相反绕序。外露面最大非平面误差约 0.0000124 m。相邻板截面检测只剩量化尺度的数值交叠（最大约 0.000000383 m²）。

本次验证为离线几何和基础色预览，未在游戏中加载。预览保留 5153 件可解析 0/701 几何，省略 491 件其他原生/模组部件；这些部件完整保存在交付 .na 中。基础色预览不验证游戏材质、木纹或物理。

恢复资料在 recovery：原输入、构造脚本、原生解析/渲染工具、参数、映射和验证；预览在 previews。重建仅输出 recovery 内的候选，不覆盖游戏存档。需要 Python、numpy、scipy、shapely；Blender 4.1.1 用于已有预览。可按 study.py → topology.py → reference.py → build.py → validate.py 重建。继续编辑前应读取游戏当前文件，不能把本包冻结版本覆盖用户后续修改。
'''
    (OUTPUT/'说明.md').write_text(summary,encoding='utf-8')
    state=f'''# Frozen completed stage

Completed: {now}
Source: {SOURCE}
Source SHA256: {STARTING_HASH}
Final candidate: {candidate}
Final SHA256: {digest}
Installed new save: {target}
Delivery: {OUTPUT}
ZIP: {zippath}

5644 actual parts; 5372 original parts unchanged. Added 248 flared panels, 2 required corner wedges, and 22 gray deck plates.
Construction uses the current source native geometry in meters, identity transform and no OBJ multiplier.
Geometry and structural validation PASS; final render manifest bound to the final candidate hash.
Game runtime load NOT tested. All 491 unsupported preview parts are preserved.
Do not rerun or overwrite the installed save based on older project stages. For a new task, snapshot the actual requested current save and compare concurrent edits.
Earlier diagnostics/first_pass is rejected and not included as a deliverable.
'''
    (HERE/'STATE.md').write_text(state,encoding='utf-8')
    (recovery/'STATE.md').write_text(state,encoding='utf-8')
    files=sorted(p for p in OUTPUT.rglob('*') if p.is_file())
    checksums={p.relative_to(OUTPUT).as_posix():sha(p.read_bytes()) for p in files}
    save_json(OUTPUT/'files_sha256.json',checksums)
    files.append(OUTPUT/'files_sha256.json')
    with zipfile.ZipFile(zippath,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        for p in files:z.write(p,arcname=OUTPUT.name+'/'+p.relative_to(OUTPUT).as_posix())
    verified=0
    with zipfile.ZipFile(zippath) as z:
        assert z.testzip() is None
        for p in files:
            member=OUTPUT.name+'/'+p.relative_to(OUTPUT).as_posix()
            assert sha(z.read(member))==sha(p.read_bytes())
            verified+=1
    archive=dict(passed=True,file=str(zippath),sha256=sha(zippath.read_bytes()),members_verified=verified,crc_passed=True,
        installed_sha256=digest,original_save_unchanged=sha(SOURCE.read_bytes())==STARTING_HASH)
    save_json(HERE/'archive_verification.json',archive)
    save_json(OUTPUT.with_name(OUTPUT.name+'_archive_verification.json'),archive)
    print(json.dumps(dict(installation=installation,archive=archive),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
