from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile

stage=Path(__file__).resolve().parent
root=stage.parents[1]
saves=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
live=saves/'GW96_Hull_V5_Faired_Bow_Thin_Deck.na'
stem='GW96_Hull_V6_Smooth_Bow_Join'
report=(stage/'Verification.json').read_bytes()
data=json.loads(report)
source=(stage/'input.na').read_bytes()
model=(stage/'candidate.na').read_bytes()
preview=(stage/'Preview.png').read_bytes()


def sha(body):
    return sha256(body).hexdigest()


assert sha(source)==sha(live.read_bytes())==data['input_sha256']
assert sha(model)==data['candidate_sha256']
assert data['parts']==data['abcd_forward_count']==1184


def publish(path,body):
    if path.exists():
        assert path.read_bytes()==body, str(path)
    else:
        with path.open('xb') as stream:
            stream.write(body)
    assert path.read_bytes()==body
    print(path,sha(body))


notes="""# GW96 V6

基于手改标红的 V5。将艏端与后段的折角分摊到已有斜截面，共用外板点按同一横向位移调整。总计 1184 件，沿用原分段和黑水线高度。
红标接缝的最大外板法线夹角由 15.09° 降到 5.19°。其中舷侧最大约 1.99°，剩余最大夹角在甲板边附近。修整区域最大接合偏差约 0.61 毫米。
四块艏端薄甲板随金属边收窄，原 8 毫米厚度保持。艏尖甲板板底横向净空抽检至少 27 毫米。全部 701 ABCD 面朝 +Z。游戏内载入与光照效果待实机查看。
"""
members={
    stem+'.na':model,
    stem+'.png':preview,
    'Verification.json':report,
    'README.md':notes.encode('utf-8'),
    'stage/input_V5_marked.na':source,
    'stage/fair.py':(stage/'fair.py').read_bytes(),
    'stage/checks.py':(stage/'checks.py').read_bytes(),
}
members['SHA256.json']=json.dumps({n:sha(b) for n,b in members.items()},indent=2).encode('utf-8')
archive=io.BytesIO()
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as bundle:
    for name,body in members.items():
        bundle.writestr(name,body)
with zipfile.ZipFile(archive) as bundle:
    assert bundle.testzip() is None
    assert all(sha(bundle.read(name))==sha(body) for name,body in members.items())
dest=root/'OUTPUT'
publish(dest/(stem+'.na'),model)
publish(dest/(stem+'.png'),preview)
publish(dest/(stem+'_Delivery.zip'),archive.getvalue())
publish(saves/(stem+'.na'),model)
assert sha(live.read_bytes())==data['input_sha256']
