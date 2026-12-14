from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

D = Path(__file__).resolve().parent
STEM = 'V16_Forward_Platforms_and_Stairwells'
OUT = D.parent.parent / 'outputs' / ('Petropavlovsk_' + STEM)
REPORT = 'V16_工作交接报告.md'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(name):
    return json.loads((D / name).read_text(encoding='utf-8'))

def attach(src, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = src.read_bytes() if isinstance(src, Path) else src.encode('utf-8')
    if dest.exists():
        assert dest.read_bytes() == data, dest
    else:
        with dest.open('xb') as f:
            f.write(data)

def report(b, v, proof, target):
    count = Counter(b['added'].values())
    walls = [s for s in b['walls'] if s['action'] == 'wall']
    blocked = sum(bool(r['obstructions']) for r in v['stairs_before'])
    prefabs = Counter(s['rail_type'] for s in b['walls'] if s['action'] == 'low_rail')
    lines = [
        '# 彼得罗巴甫洛夫斯克 V16 工作交接报告',
        '',
        '2026-11-21',
        '',
        '## 接续基线',
        '',
        f'- 已另存至 `{target}`。V16 共 **{v["parts"]} 件**，相对手改 V15 净增 {v["parts"]-b["previous_count"]} 件。',
        f'- V16 SHA-256 为 `{v["sha256"]}`。',
        f'- 起点是用户实际修改后的 `{b["input"]}`，共 {b["previous_count"]} 件。SHA-256 为 `{v["input_sha256"]}`，原件副本在 `before/`。',
        f'- 对比历史 V15 生成稿，用户删掉的实例 `{", ".join(map(str,proof["v15_user_removed"]))}` 已沿用删除结果。用户给实例 96、657 改的 `#503435` 已沿用。657 所在舱体参与了梯道切分。',
        f'- 原始参考 `{b["obj"]["path"]}`，SHA-256 为 `{b["obj"]["sha256"]}`。转换一次使用 15 倍比例，X 为横向、Y 向上、正 Z 指向舰首。',
        '',
        '## 本次改动',
        '',
        '### 地板、围板和矮栏杆',
        '',
        '- 依 OBJ 的地板水平截面、实体舱顶和梯道落脚面重建前部平台的轮廓与标高。平台面以沿船长的矩形和梯形分段，局部为减少零件数使用横向分段。无围板外缘与平台对齐。',
        '- 按 Example 的剖面关系，实体结构顶面直接贴一层独立可改色、厚 0.01 m 的面层。悬空部分补 0.05 m 结构薄板，再铺 0.01 m 面层。以各层的原涂色和所属分组重铺。',
        '- Example 中实例 0 为 6 m 厚结构、实例 3 为 0.01 m 面层，实例 1、4 为 0.10 m 薄板，实例 2、5 为相应面层。Project.24 中实例 12134 的顶面约为 Y=22.6310 m，实例 12152 的围板底约为 Y=22.5310 m，两者在平面上贴合。参考副本见 `references/`。',
        f'- 前部实体围板重建范围涉及 {len(set(s["source"] for s in walls))} 个原实例，输出 {len(walls)} 段。直段约厚 0.10 m，围板底低于结构地面 0.10 m，顶高沿用原对应围板，梯道入口让开。Y=22.0755 m 层两舷各三段围板移回 OBJ 标高处的平台边。',
        f'- 用 {prefabs[1277]} 件 1277 和 {prefabs[1278]} 件 1278 替换 16 个纯红标记围板。两组栏杆所在结构标高为 Y=28.8255 和 33.1395 m。基础模型高约 0.330 m，存档中按实测几何缩放至 1.000 m。14 对相邻栏杆的轴线端点重合，柱脚全部落在铺面内。',
        '',
        '### 挡浪板和一号烟囱',
        '',
        f'- 舰首第一道挡浪板内撑由每舷 3 件增至 6 件，合计 12 件。新增实例为 {", ".join(str(s["id"]) for s in b["braces"])}。原挡浪板和支撑的存档内容已逐件校对。',
        f'- 一号拼装烟囱基底的结构地板位于 Y=8.5755 m，成品地面为 Y=8.5855 m。烟囱筒体实例 {", ".join(map(str,proof["funnel"]["instances"]))} 的投影面共 {proof["funnel"]["footprint_m2"]:.3f} m²，其中原铺面覆盖 {proof["funnel"]["painted_area_before_m2"]:.3f} m²，现覆盖 {proof["funnel"]["painted_area_after_m2"]:.3f} m²。',
        '',
        '## 梯道定位',
        '',
        f'从 OBJ 的连续踏步定位了 13 跑楼梯。存档中原有 {blocked} 跑在抽样范围内遇到舱顶、平台或铺面挡住通道，现已清出。其余梯道沿用已有通道或平台外缘。每跑抽样 117 个垂直截点，校对原生结构件在表中两层之间的净空。梯段留给用户安装。',
        '',
        '表内 Y 为结构标高。加工后的成品步行面通常高出 0.01 m。X、Z 为梯口在存档中的包络范围，单位均为米。',
        '',
        '| 编号 | 原 OBJ 踏步数 | 始层 Y | 终层 Y | X 范围 | Z 范围 |',
        '| --- | ---: | ---: | ---: | --- | --- |',
    ]
    stairs = read('stair_runs.json')
    for s, raw in zip(b['stairs'], stairs):
        x, z = zip(*s['outline'])
        lines.append(f'| {s["index"]+1:02} | {raw["n"]} | {s["lower"]:.4f} | {s["upper"]:.4f} | {min(x):.3f} 至 {max(x):.3f} | {min(z):.3f} 至 {max(z):.3f} |')
    lines.extend([
        '',
        '## 地板清单',
        '',
        '| 结构标高 Y（m） | 结构薄板件数 | 独立涂色面件数 | 实体顶面面积（m²） | 薄板面积（m²） |',
        '| ---: | ---: | ---: | ---: | ---: |',
    ])
    for f in b['floors']:
        lines.append(f'| {f["y"]:.4f} | {len(f["slab"])} | {len(f["finish"])} | {f["solid_area"]:.3f} | {f["cantilever_area"]:.3f} |')
    lines.extend([
        '',
        f'V16 新增 {len(b["added"])} 件，移除 {len(b["removed"])} 件，改动 {len(v["changed"])} 个既有实例。{v["unchanged"]} 个实例的存档内容完全一致。新增件主要来自悬空薄板与实体面层分开拼接、实体舱体开孔。新增面层 {count["platform_finish"]} 件，新增薄板 {count["platform_slab"]} 件，舱体切分新增 {count["stairwell_solid"]} 件。',
        '',
        '## 已核验范围与接续资料',
        '',
        f'- 从保存后的文件读回几何，按 0.001 m 校对地板与承托面、两组低栏杆和既有栏杆柱脚。12 层的面层均有承托，实体上没有重复加铺结构板。比对已有 800–815 栏杆 {proof["existing_rails_checked"]} 件，原先在 0.001 m 容差内有接触的脚均保有接触。',
        '- 8 处旧开口的原抽样净空没有缩小。旧开口探针在 Y=22.0755 检得 399/441 个清空采样点，在 Y=28.8255 检得 318/325 个清空采样点，后者与 V15 一样。OBJ 梯道另有独立净空检查，采用实际踏步范围和落脚高度。',
        '- 游戏内载入和实装楼梯尚待验证。附图为最终存档的离线预览。烟囱基底图临时隐藏了烟囱筒体，以显示铺面。',
        '- 接续时以 ShipSaves 中的 V16 为基线。如果用户有后续手改，先复制最新存档再编辑。改色可按 `checks/build.json` 中每层的 `finish` 实例定位。梯口、舱体切块与围板分别可在其中的 `stairs`、`body_cuts` 和 `walls` 定位。',
        '- `checks/validation.json` 记录逐层地板、梯道前后及栏杆的几何检查。`checks/release_checks.json` 记录烟囱覆盖、既有开口、既有栏杆及矮栏杆端点检查。`previews/V16_细部.jpg` 汇总重点局部。',
        f'- 原工程临时模型和建模脚本位于 `{D}`。包内 `recovery/` 保留本版脚本，运行仍引用本工程前序版本的辅助脚本、零件缓存及本机 OBJ。继续修改可直接使用最新版 .na 及零件对照清单。',
        '',
    ])
    return '\n'.join(lines)

def main():
    b = read('build.json')
    v = read('validation.json')
    proof = read('release_checks.json')
    preview = read('renders/manifest.json')
    candidate = D / 'candidate.na'
    source = Path(b['input'])
    target = source.with_name(STEM + '.na')
    result_hash = sha(candidate)
    assert result_hash == b['candidate_sha256'] == v['sha256'] == proof['sha256'] == preview['sha256']
    assert sha(source) == sha(D / 'input.na') == b['input_sha256'] == v['input_sha256']
    if target.exists():
        assert sha(target) == result_hash, target

    attach(candidate, OUT / target.name)
    attach(D / 'input.na', OUT / 'before' / source.name)
    for companion in source.parent.glob(source.stem + '.*'):
        if companion.is_file() and companion != source:
            attach(companion, OUT / 'before' / companion.name)
    for f, name in zip(b['references'], ('example.na', 'altfater.na')):
        copy = D / name
        assert sha(copy) == f['sha256'] == sha(Path(f['path']))
        attach(copy, OUT / 'references' / Path(f['path']).name)
    for name in ('build.json', 'validation.json', 'release_checks.json', 'stair_runs.json'):
        attach(D / name, OUT / 'checks' / name)
    for name in ('basis.py','objgeom.py','steps.py','layout.py','walls.py','bearing.py','reduce.py',
                 'build16.py','verify16.py','release_checks.py','render16.py','board.py','deliver16.py','rails.npz'):
        attach(D / name, OUT / 'recovery' / name)
    for name in [*(view + '.png' for view in preview['views']), 'manifest.json', 'V16_细部.jpg']:
        attach(D / 'renders' / name, OUT / 'previews' / name)
    attach(report(b, v, proof, target), OUT / REPORT)

    result = dict(input=str(source), version=str(target), input_sha256=b['input_sha256'], sha256=result_hash,
                  parts=v['parts'], obj=b['obj'], references=b['references'], report=str(OUT / REPORT),
                  preview=str(OUT / 'previews' / 'V16_细部.jpg'), tolerance_m=proof['tolerance_m'], in_game_tested=False)
    attach(json.dumps(result, ensure_ascii=False, indent=2), OUT / 'manifest.json')
    members = {p.relative_to(OUT).as_posix(): sha(p) for p in OUT.rglob('*') if p.is_file()}
    archive = OUT.with_suffix('.zip')
    if not archive.exists():
        with ZipFile(archive, 'x', compression=ZIP_DEFLATED, compresslevel=6) as zip_file:
            for name in members:
                zip_file.write(OUT / name, name)
    with ZipFile(archive) as zip_file:
        assert zip_file.testzip() is None and set(zip_file.namelist()) == set(members)
        assert all(hashlib.sha256(zip_file.read(name)).hexdigest() == digest for name, digest in members.items())
    assert sha(source) == b['input_sha256']
    if not target.exists():
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False, suffix='.pending') as f:
            f.write(candidate.read_bytes())
            f.flush()
            os.fsync(f.fileno())
            pending = Path(f.name)
        try:
            assert sha(pending) == result_hash and sha(source) == b['input_sha256']
            pending.rename(target)
        finally:
            pending.unlink(missing_ok=True)
    assert sha(target) == result_hash and sha(source) == b['input_sha256']
    result.update(archive=str(archive), archive_sha256=sha(archive), installed=True)
    (D / 'STATE.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()

