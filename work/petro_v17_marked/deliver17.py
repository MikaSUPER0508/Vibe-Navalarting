from pathlib import Path
import hashlib
import json
import os
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
NAME='V17_Bridge_and_Marked_Decks'
OUTPUTS=D.parent.parent/'outputs'
OUT=OUTPUTS/('Petropavlovsk_'+NAME)
REPORT='V17_工作交接报告.md'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(name):
    return json.loads((D/name).read_text('utf8'))

def write_once(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        assert path.read_bytes()==data,path
        return
    with tempfile.NamedTemporaryFile(dir=path.parent,suffix='.pending',delete=False) as out:
        pending=Path(out.name)
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    try:
        pending.rename(path)
    finally:
        pending.unlink(missing_ok=True)
    assert path.read_bytes()==data

def copy(src,dst):
    write_once(dst,src.read_bytes())

def make_report(m,v,target):
    red=m['colored']
    return '\n'.join([
        '# 彼得罗巴甫洛夫斯克 V17 工作交接报告',
        '',
        '## 存档和来源',
        '',
        f'- 新存档 `{target}`，共 {v["parts"]} 件，基于玩家修改后的 4800 件 V16。新增 {len(m["added"])} 件，移除 {len(m["removed"])} 件，改动 {len(m["changed"])} 个原实例。其中 44 个 V16 交付后由玩家删除的实例仍保持删除状态。',
        f'- V16 原件 `{m["input"]}`，备份见 `before/`。输入 SHA-256 为 `{m["input_sha256"]}`。',
        f'- V17 SHA-256 为 `{v["sha256"]}`。',
        f'- OBJ 路径为 `{m["obj"]["path"]}`，SHA-256 为 `{m["obj"]["sha256"]}`。参考坐标使用 15 倍缩放，X 横向、Y 向上、正 Z 朝舰首。',
        '',
        '## 标色处理',
        '',
        f'- 六段新增红色标记实例 {", ".join(map(str,red["red"]))}。Y=6.3255 m 的合计投影面积 {red["red_footprint_m2"]:.2f} m²，沿用原有铺面并补上 {red["red_floor_fill_m2"]:.2f} m² 的缺铺区域。铺面厚 0.01 m、颜色 #503435。六个基础块恢复原建筑色。',
        '- 黄色实例 16075 在原位置和原组内换成原生 0 号直立方体。读回尺寸为 5.982 × 2.300 × 8.949 m，表面色恢复 #81919A。',
        '- Y=17.5755 m 后部平台的六片新增蓝标围板原位换为 800/803 号可编辑栏杆，高 1.000 m。沿现有甲板边布置，最大柱脚平面偏差小于 0.001 m。标色识别依据交付版 V16 与手改版的变化，另有历史蓝色地板和红色细节。',
        '',
        '## 舰桥局部',
        '',
        '- 以 OBJ 在 Y=13.35、14.34、15.121 m 等高度的截面重构驾驶室外轮廓。保留前部两侧折角、下层收窄和窗带外倾，保留七扇窗的位置，用深色薄面表现窗面。',
        '- 圆台周边在 Y=15.3255 m 依围板内缘重做可通行地板，补齐截图中的细长缺口。Y=13.0755 m 窗下外壳凸缘取消棕色面层，由建筑本体形成灰蓝色外缘。',
        '- 两层弧形外沿的三小条接缝并入相邻面。拆除 15601、15636 两段残留短端板，并将 17.5755 m 层梯旁墙片按原通道整理为平顺边线。',
        '- 从最终 XML 校对全部 13 跑楼梯的抽样净空及既有栏杆支点。细分记录和编号见 `checks/build17.json`、`checks/verification17.json`。',
        '',
        '## 接续修改',
        '',
        '- 下一次从 ShipSaves 中现存的 V17 开始。若玩家已再次修改，以其最新存档为起点。',
        '- 包内有实际输入备份、交付存档、预览和改件表。恢复脚本仍依赖原工程前序零件缓存及本机 OBJ。',
        '- 以上为存档读回、几何采样和离线预览结果。游戏内加载待核验。',
        '',
    ])

def main():
    m=read('build17.json');v=read('verification17.json')
    preview=read('renders/candidate_manifest.json')
    source=Path(m['input'])
    candidate=D/'candidate.na'
    target=source.with_name(NAME+'.na')
    assert sha(source)==sha(D/'input.na')==m['input_sha256']==v['input_sha256']
    assert sha(candidate)==v['sha256']==m['candidate_sha256']==preview['sha256']
    assert len(ET.parse(candidate).findall('./ship/part'))==v['parts']
    assert max(s['foot_plan_gap_m'] for s in v['rails'])<.001
    if target.exists():
        assert sha(target)==sha(candidate),target
    copy(candidate,OUT/target.name)
    copy(D/'input.na',OUT/'before'/source.name)
    for file in source.parent.glob(source.stem+'.*'):
        if file.is_file() and file!=source:
            copy(file,OUT/'before'/file.name)
    for name in ('build17.json','verification17.json'):
        copy(D/name,OUT/'checks'/name)
    for view in ('profile','director','nose','recess','aft','landing'):
        for prefix in ('input','candidate'):
            name=f'{prefix}_{view}.png'
            copy(D/'renders'/name,OUT/'previews'/name)
    for name in ('basis17.py','geom17.py','build17.py','verify17.py','views17.py'):
        copy(D/name,OUT/'recovery'/name)
    write_once(OUT/REPORT,make_report(m,v,target).encode('utf-8'))
    record=dict(input=str(source),input_sha256=m['input_sha256'],OBJ=m['obj'],version=str(target),sha256=sha(candidate),parts=v['parts'],
                game_tested=False)
    write_once(OUT/'manifest.json',json.dumps(record,ensure_ascii=False,indent=2).encode('utf-8'))
    files={p.relative_to(OUT).as_posix():sha(p) for p in OUT.rglob('*') if p.is_file()}
    packed=OUT.with_suffix('.zip')
    if not packed.exists():
        with ZipFile(packed,'x',compression=ZIP_DEFLATED,compresslevel=5) as z:
            for f in files:z.write(OUT/f,f)
    with ZipFile(packed) as z:
        assert z.testzip() is None and set(z.namelist())==set(files)
        assert all(hashlib.sha256(z.read(f)).hexdigest()==digest for f,digest in files.items())
    assert sha(source)==m['input_sha256']
    copy(candidate,target)
    assert sha(target)==sha(candidate) and sha(source)==m['input_sha256']
    record.update(archive=str(packed),archive_sha256=sha(packed),report=str(OUT/REPORT))
    write_once(D/'STATE.json',json.dumps(record,ensure_ascii=False,indent=2).encode('utf-8'))
    print(json.dumps(record,ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()

