from base import *
import hashlib,os,zipfile,tempfile
b=json.loads((WD/'build.json').read_text('utf8'))
v=json.loads((WD/'validation.json').read_text('utf8'))
preview=json.loads((WD/'renders/manifest.json').read_text('utf8'))
candidate=WD/'candidate.na'
h=sha(candidate);start=sha(snap)
assert start==sha(live)==v['input_sha256']==b['source_sha256']
assert h==v['sha256']==b['candidate_sha256']==preview['sha256']
assert not v['new_rail_outliers'] and len(v['openings'])==8
title='V15_Superstructure_Decks_and_Rails'
outputs=WD.parent.parent/'outputs'
folder=outputs/('Petropavlovsk_'+title)
target=SAVES/(title+'.na')
zipname=outputs/(folder.name+'.zip')
if target.exists():assert sha(target)==h
def copyfile(src,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():assert sha(src)==sha(dest);return
    with dest.open('xb') as output:
        output.write(src.read_bytes())
    assert sha(dest)==sha(src)
folder.mkdir(exist_ok=True)
copyfile(candidate,folder/target.name)
for companion in live.parent.glob(live.stem+'.*'):
    if companion.is_file(): copyfile(snap if companion==live else companion,folder/'before'/companion.name)
assert sha(folder/'before'/live.name)==start
for f in ('build.json','validation.json','rail_foot_check.json'):copyfile(WD/f,folder/'checks'/f)
for name in ('base.py','systems.py','floors.py','make.py','verify.py','preview.py','board.py','extract_extra.py','deliver.py'):
    copyfile(WD/name,folder/'recovery'/name)
for f in (WD/'renders').iterdir():
    if f.suffix.lower() in ('.png','.jpg','.json'):copyfile(f,folder/'previews'/f.name)
metadata=dict(source=str(live),input_sha256=start,output=str(target),version_sha256=h,parts=v['parts'],
    offline_tolerance_m=.001,in_game_tested=False,source_OBJ=b['obj'],source_to_save='(x,y,z) x 15, +Z bow, +Y up',
    annotated_examples=['00FF00','FF00FF'],comparison='Funnel mouth contacts tested against 36 topmost structural 701 panels per funnel.',
    recovery_dependencies=[str(P),str(AUD),str(WD.parent/'petro_funnels_20261116'),str(WD.parent/'petro_v12_openings_fair_20261121'),str(WD.parent/'petro_superstructure_v11_20261116')])
(folder/'说明.txt').write_text('彼得罗巴甫洛夫斯克 V15\n\n原始 V14 为本次读取的 3963 件手改版，副本在 before。V15 共 4235 件。\n三处挡浪板各自的外端支撑按手工版本恢复，内侧新增 16 件垂直加固。\n依绿色样例将直段围板底部延至结构地板以下，顶面另铺 0.05 米可改色面层。无围板处按紫色样例接齐外缘。圆台、完整圆弧栏杆及梯道开口保留。\n两个由结构件拼出的烟囱各使用 40 个黑色 0 号件组成八节中心环、16 根带折点的辐条。用实际结构件口沿校对了全部 32 个外端接点。\n舷侧 124 件散杆、立柱换为 20 件栏杆。离线以 0.001 米校对共边，读回存档核对了开口、栏杆脚和面层。\n预览以存档的可编辑件生成。烟囱近景单独显示拼装筒体和线框，便于检查接点。本版尚未在游戏内载入。\n','utf8')
(folder/'manifest.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),'utf8')
members={str(p.relative_to(folder)).replace(os.sep,'/'):sha(p) for p in folder.rglob('*') if p.is_file()}
if not zipname.exists():
    with zipfile.ZipFile(zipname,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for rel in members:z.write(folder/rel,rel)
with zipfile.ZipFile(zipname) as z:
    assert z.testzip() is None and set(z.namelist())==set(members)
    assert all(hashlib.sha256(z.read(f)).hexdigest()==d for f,d in members.items())
assert sha(live)==start and sha(candidate)==h
if not target.exists():
    with tempfile.NamedTemporaryFile(dir=SAVES,delete=False,suffix='.pending') as tmp:
        tmp.write(candidate.read_bytes());tmp.flush();os.fsync(tmp.fileno());pending=Path(tmp.name)
    assert sha(pending)==h and sha(live)==start and not target.exists()
    pending.rename(target)
assert sha(target)==h and len(load(target)[1])==v['parts'] and sha(live)==start
js('STATE.json',dict(**metadata,zip=str(zipname),zip_sha256=sha(zipname),preview=str(folder/'previews/details.jpg'),installed=True))
print(target,zipname,v['parts'],sha(target))

