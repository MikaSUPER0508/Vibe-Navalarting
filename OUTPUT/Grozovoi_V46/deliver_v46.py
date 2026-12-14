from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED
import json
import os

from build_v46 import BASE, D, LIVE, MODEL, PART_LIMIT, SOURCE_HASH, digest, write_json
from render_v46 import ANCHORS, OVERVIEW

def publish():
    verification=D/'Verification.json'
    preview=D/'Preview.json'
    qa=json.loads(verification.read_text('utf-8'))
    pictures=json.loads(preview.read_text('utf-8'))
    assert digest(LIVE)==digest(BASE)==SOURCE_HASH==qa['input_sha256']
    assert digest(MODEL)==qa['sha256']==pictures['sha256']
    assert qa['parts']==PART_LIMIT and all(digest(D/f)==h for f,h in pictures['images'].items())
    target=LIVE.with_name(MODEL.name)
    if not target.exists():
        with NamedTemporaryFile(dir=target.parent,prefix='.Grozovoi_V46_',suffix='.tmp',delete=False) as handle:
            temporary=Path(handle.name)
            handle.write(MODEL.read_bytes())
            handle.flush()
            os.fsync(handle.fileno())
        try:
            assert digest(LIVE)==SOURCE_HASH and digest(temporary)==qa['sha256']
            temporary.rename(target)
        finally:
            temporary.unlink(missing_ok=True)
    assert digest(target)==qa['sha256']
    installation=D/'Installation.json'
    write_json(installation,{'target':str(target),'source':str(LIVE),'sha256':qa['sha256'],
                              'input_sha256':SOURCE_HASH,'parts':qa['parts'],'game_load_checked':False})
    notes=D/'README.md'
    notes.write_text(
        '# 雷暴 V46\n\n'
        '以玩家手改的 4,358 件 V44 存档为基础，对照放大 15 倍的 OBJ 施工。'
        'V46 共 4,600 件，新增 289 件，拆除 47 件。21 件来自同属性相邻船壳合并。\n\n'
        '- 红标艉板与甲板沿实际壳缘闭合，保留两处下沉锚槽。18 组接合回读误差低于 0.008 mm。\n'
        '- 两舷内外导轨按 OBJ 补齐，外轨沿坡进入艉部锚槽。导轨使用共截面的 701，回读接点在 1 mm 内。\n'
        '- 增加四艘小艇、八个 1422 原版托架、两座长吊机、四个 1503 吊架和原版卷扬机。'
        '小艇采用尺寸匹配的游戏原版艇体。\n'
        '- 两舷艏锚链的末节直接接到原锚干的尾环。补原版锚机、止链器，艉部补绞盘、锚链与分体锚。\n'
        '- 甲板及上层建筑共补 104 处舾装，含原版舱盖、通风管和消防栓。新增件中有 135 件采用专用原版编号，其余主要为导轨、圆杆与支座。\n\n'
        '成品已回读存档、检查 701 面朝向并检查预览。游戏内加载待验证。\n',
        encoding='utf-8')
    paths=[MODEL,BASE,notes,verification,preview,installation,OVERVIEW,ANCHORS]
    archive=D/'Grozovoi_V46_Delivery.zip'
    with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=8) as out:
        for f in paths:
            out.write(f,f.name)
    with ZipFile(archive) as out:
        assert out.testzip() is None and out.read(MODEL.name)==target.read_bytes()
    print(target,qa['sha256'],digest(archive),flush=True)

if __name__=='__main__':
    publish()

