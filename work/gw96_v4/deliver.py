from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile

D=Path(__file__).resolve().parent
workspace=D.parents[1]
saves=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
input_path=saves/'GW96_Hull_Ends_Rework_V3.na'
source=Path.home()/'Downloads/gw96hull.obj'
stem='GW96_Hull_V4_Trapezoid_Deck'
name=stem+'.na'
report=(D/'Verification.json').read_bytes()
verified=json.loads(report)
model=(D/'candidate.na').read_bytes()
original=(D/'input.na').read_bytes()
preview=(D/'candidate.png').read_bytes()


def digest(data):
    return sha256(data).hexdigest()


assert digest(input_path.read_bytes())==digest(original)==verified['input_sha256']
assert digest(source.read_bytes())==verified['source_sha256']
assert digest(model)==verified['output_sha256']
assert verified['parts']==verified['abcd_forward_verified']==1200
assert verified['deck_trapezoid_count']==90

notes="""# GW96 V4

以游戏存档中的手改 V3 为输入，使用原尺寸 OBJ，前向为 +Z。
艉部水下以 3 段共用截面接回中体，龙骨收束处单独过渡。艏部蓝绿标记区域以 7 段斜截面完成，黑水线带沿用 0–0.75 米的标高。
红标棱线共用 273 件成形，保留连续折线，并沿源码轮廓调整间距及截面点。
木质铺面共 90 板，主甲板 60、艉部主甲板过渡 9、低位艉甲板 18、台阶平台 3。常规边缘留约 0.24 米金属边，艏尖与小平台按实际宽度内收。
最终存档逐件回读验证。原档范围外的 #1758、#1772、#2022 有局部折叠采样迹象，本轮保留其几何。
离线预览显示基础色与几何，游戏内加载和木纹显示待实机验证。

原存档位于 games ShipSaves/GW96_Hull_Ends_Rework_V3.na，截图由最终 V4 回读生成。
"""
notes=notes.replace('games ShipSaves','ShipSaves')

def deliver_new(path, data):
    # Existing versions are only accepted when byte-identical.
    if path.exists():
        assert path.read_bytes()==data, f'Refusing to replace {path}'
        return
    with path.open('xb') as stream:
        stream.write(data)
    assert path.read_bytes()==data


out=workspace/'OUTPUT'
target=saves/name
members={
    name:model,
    stem+'.png':preview,
    'Verification.json':report,
    'README.md':notes.encode('utf-8'),
    'stage/input.na':original,
    'stage/refit.py':(D/'refit.py').read_bytes(),
    'stage/study.py':(D/'study.py').read_bytes(),
    'stage/verify_final.py':(D/'verify_final.py').read_bytes(),
}
manifest={
    'input':str(input_path),
    'obj':str(source),
    'obj_world_transform':{'scale':1,'translation':[0,0,0],'axes':['X','Y','Z'],'forward':'+Z'},
    'output':str(out/name),
    'game_save':str(target),
    'file_sha256':{path:digest(data) for path,data in members.items()},
}
members['Manifest.json']=json.dumps(manifest,ensure_ascii=False,indent=2).encode('utf-8')
archive=io.BytesIO()
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
    for path,data in members.items():
        z.writestr(path,data)
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    assert all(digest(z.read(path))==digest(data) for path,data in members.items())

for path,data in [(out/name,model),(out/(stem+'.png'),preview),
                  (out/(stem+'_Delivery.zip'),archive.getvalue()),(target,model)]:
    deliver_new(path,data)
    print(f'{path} ({path.stat().st_size:,} bytes)')
assert digest(input_path.read_bytes())==verified['input_sha256']
