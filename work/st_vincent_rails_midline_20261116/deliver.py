from pathlib import Path
from datetime import datetime,timezone,timedelta
import hashlib,json,os,shutil,tempfile,zipfile

HERE=Path(__file__).resolve().parent
SOURCE=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\HMS St Vincent V13.3 - Two-Line Railings.na')
START='251f11fe52415a3a4f31fa2135574dbdf72522ea9fe9f9df643dcc200411d36d'
OUTPUT=HERE.parent.parent/'outputs/St_Vincent_V13_4_Middle_Rail'
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save_json(path,data):Path(path).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')

def main():
    v=json.loads((HERE/'validation.json').read_text('utf-8'))
    c=json.loads((HERE/'clearance.json').read_text('utf-8'))
    render=json.loads((HERE/'previews/middle_render.json').read_text('utf-8'))
    candidate=Path(v['candidate']);digest=sha(candidate);target=SOURCE.parent/candidate.name
    zippath=OUTPUT.with_suffix('.zip')
    assert v['passed'] and c['passed'] and digest==v['sha256']==c['sha256']==render['sha256']
    assert sha(SOURCE)==START==sha(HERE/'input/original.na')
    assert not target.exists() and not OUTPUT.exists() and not zippath.exists()
    now=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    visual=dict(passed=True,sha256=digest,rendered_views=3,inspected_view='middle_rail_close',
        observed='Second rail passes the middle of the existing stanchions; top rail is retained',game_runtime_test=False)
    save_json(HERE/'visual_review.json',visual)
    OUTPUT.mkdir(parents=True,exist_ok=False)
    shutil.copy2(candidate,OUTPUT/candidate.name)
    (OUTPUT/'backup').mkdir();shutil.copy2(HERE/'input/original.na',OUTPUT/'backup'/SOURCE.name)
    recovery=OUTPUT/'recovery';recovery.mkdir()
    for name in ('adjust.py','clearance.py','geometry.py','deliver.py','adjustment.json','input_audit.json',
        'validation.json','structural_diff.json','clearance.json','visual_review.json','views.json'):
        shutil.copy2(HERE/name,recovery/name)
    shutil.copytree(HERE/'input',recovery/'input')
    shutil.copytree(HERE/'tools',recovery/'tools',ignore=shutil.ignore_patterns('__pycache__'))
    previews=OUTPUT/'previews';previews.mkdir()
    shutil.copy2(HERE/'previews/middle_render.json',previews/'middle_render.json')
    for item in render['views']:shutil.copy2(item['file'],previews/Path(item['file']).name)
    pending=None
    try:
        with tempfile.NamedTemporaryFile(prefix='.codex-mid-rail-',suffix='.pending',dir=target.parent,delete=False) as stream:
            pending=Path(stream.name);stream.write(candidate.read_bytes());stream.flush();os.fsync(stream.fileno())
        assert sha(pending)==digest and sha(SOURCE)==START
        os.link(pending,target)
    finally:
        if pending is not None:pending.unlink(missing_ok=True)
    assert sha(target)==digest and sha(SOURCE)==START
    record=dict(passed=True,created_at_china_time=now,installed_file=str(target),sha256=digest,input_file=str(SOURCE),
        input_sha256=START,input_left_unchanged=True,backup_file=str(OUTPUT/'backup'/SOURCE.name),
        parts=5873,moved_lower_rails=105,translation_y_m=.325,added_parts=0,removed_parts=0,byte_verified=True,game_runtime_test=False)
    save_json(HERE/'installation.json',record);save_json(OUTPUT/'installation.json',record)
    explanation=f'''# V13.4 第二道栏杆线上移

已基于本次读取的 V13.3，将舰体外沿 105 段较低的第二道横线上移 0.325 m，移到现有立柱实体的半高位置。最上方 105 段横线保持原样。

原横线约在立柱参考甲板面上方 0.20 m，现约为 0.525 m；以 1.1 m 立柱包含嵌入甲板部分的实体中点为准。横线保留原有曲线分段、倾角、长度和半径。

本次当前 V13.3 实际为 5873 件，包含用户在上一版交付后删去的 13 件；这些删除均保留。最终仍为 5873 件，没有增删零件。仅替换 105 个 position.y 的原始文本数值，其余原始 XML 字节保持原样，所有编组不变。

当前 V13.3 原档保留，副本位于 backup。新版本已放入游戏 ShipSaves：{target.name}

输入 SHA256：{START}
交付 SHA256：{digest}

离线检查通过：当前实际原生圆杆与上横线成对几何核对、变更范围、分组、完整网格竖直平移、实际立柱中点连接、全杆及半径对当前 0/701 几何的避障。保持原有拟合误差，立柱中点到中横线轴线最大距离约 0.0078 m，小于两者半径之和 0.0265 m。

预览仅显示基础色原生几何，491 件其他原生/模组部件完整保留但未解析其几何，也未纳入碰撞检查。本次没有在游戏内加载验证。

recovery 保存本次原输入、13.3 定位映射、字节修改位置、脚本、原生工具和验证报告；预览位于 previews。坐标单位为原生米制，变换为恒等，无 OBJ 或倍率处理。重建本地候选可运行 adjust.py，再运行 clearance.py，依赖 numpy/scipy/shapely；预览使用 Blender 4.1.1。继续编辑时应先读取当前游戏文件，不应以冻结文件覆盖用户后续保存。
'''
    (OUTPUT/'说明.md').write_text(explanation,encoding='utf-8')
    state=f'''# Completed and frozen

Completed: {now}
Current source: {SOURCE}
Input hash: {START}
Final candidate: {candidate}
Final hash: {digest}
Installed new save: {target}
Output: {OUTPUT}
ZIP: {zippath}

Current input has 5873 parts; user removed 13 parts since the old V13.3 delivery. Preserve these removals.
Moved 105 current lower wires up 0.325 m to stanchion middle. Kept all upper wires and all other original bytes unchanged.
No additions or removals; 5873 final parts. All groups unchanged. Native world coordinates in meters, identity transform.
Geometry, structural, whole-rod 0/701 clearance and close preview PASS; game load NOT tested.
Source V13.3 remains unchanged. A future task must re-read the requested current save before editing.
'''
    (HERE/'STATE.md').write_text(state,encoding='utf-8');(recovery/'STATE.md').write_text(state,encoding='utf-8')
    files=sorted(p for p in OUTPUT.rglob('*') if p.is_file())
    save_json(OUTPUT/'files_sha256.json',{p.relative_to(OUTPUT).as_posix():sha(p) for p in files})
    files.append(OUTPUT/'files_sha256.json')
    with zipfile.ZipFile(zippath,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        for p in files:z.write(p,arcname=OUTPUT.name+'/'+p.relative_to(OUTPUT).as_posix())
    with zipfile.ZipFile(zippath) as z:
        assert z.testzip() is None
        for p in files:assert hashlib.sha256(z.read(OUTPUT.name+'/'+p.relative_to(OUTPUT).as_posix())).hexdigest()==sha(p)
    archive=dict(passed=True,file=str(zippath),sha256=sha(zippath),members_verified=len(files),crc_passed=True,
        installed_sha256=sha(target),original_source_unchanged=sha(SOURCE)==START)
    save_json(HERE/'archive_verification.json',archive)
    print(json.dumps(dict(installation=record,archive=archive),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
