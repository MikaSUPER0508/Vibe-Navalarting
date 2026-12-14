from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile

stage=Path(__file__).resolve().parent
root=stage.parents[1]
saves=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
live=saves/'GW96_Hull_V4_Trapezoid_Deck.na'
stem='GW96_Hull_V5_Faired_Bow_Thin_Deck'
report=(stage/'Verification.json').read_bytes()
data=json.loads(report)
source=(stage/'input.na').read_bytes()
part=(stage/'candidate.na').read_bytes()
preview=(stage/'Preview.png').read_bytes()


def sha(body):
    return sha256(body).hexdigest()


assert sha(source)==sha(live.read_bytes())==data['input_sha256']
assert sha(part)==data['candidate_sha256']
assert data['count']==data['forward_abcd_count']==1184
assert len(data['red_marked_removed'])==39


def publish(path,body):
    if path.exists():
        assert path.read_bytes()==body, str(path)
    else:
        with path.open('xb') as stream:
            stream.write(body)
    assert path.read_bytes()==body
    print(path,sha(body))


notes="""# GW96 V5

输入为本次手改标红的 V4。沿用第一版较长的斜分面。39 件红标及 24 件接合区旧件重组为 8 件双舷斜段和 4 件艏部甲板承面。
甲板参考 HMAS Perth 的 5 毫米木质贴面，以及 USSR Petropavlovsk 的长梯形甲板和金属边。GW96 主甲板与两层艉平台约 8 毫米。低位艉甲板约 52 毫米，艉部过渡约 77 毫米，随基面拱度贴合。艏段末两块整幅梯形板止于 Z=106.65，距离艏端约 0.25 米。
整船 1184 件。全部 701 已按前向 +Z 复核。验证与预览基于原生网格回读，游戏内加载和木纹待实机查看。
"""
archive=io.BytesIO()
members={
    stem+'.na':part,
    stem+'.png':preview,
    'Verification.json':report,
    'README.md':notes.encode('utf-8'),
    'stage/input_V4_marked.na':source,
    'stage/rework.py':(stage/'rework.py').read_bytes(),
    'stage/validate.py':(stage/'validate.py').read_bytes(),
}
members['SHA256.json']=json.dumps({name:sha(body) for name,body in members.items()},indent=2).encode('utf-8')
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as bundle:
    for name,body in members.items():
        bundle.writestr(name,body)
with zipfile.ZipFile(archive) as bundle:
    assert bundle.testzip() is None
    assert all(sha(bundle.read(name))==sha(body) for name,body in members.items())
dest=root/'OUTPUT'
publish(dest/(stem+'.na'),part)
publish(dest/(stem+'.png'),preview)
publish(dest/(stem+'_Delivery.zip'),archive.getvalue())
publish(saves/(stem+'.na'),part)
assert sha(live.read_bytes())==data['input_sha256']
print(json.dumps({'shared_vertices_m':data['shared_node_delta_max_m'],
                  'largest_mating_edge_m':max(b['max_m'] for a in data['join_edges'].values() for b in a.values()),
                  'deck_tip':data['nose_below_deck']},indent=2))
