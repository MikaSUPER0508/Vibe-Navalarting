from datetime import datetime
import hashlib
import os
import zipfile

from basis import *
from PIL import Image, ImageDraw, ImageFont


NAME='V14_Anchor_Bottom_Aligned'
OUTPUTS=D.parent.parent/'outputs'


def report(path):
    return json.loads((D/path).read_text('utf8'))


def exact_copy(source,target):
    shutil.copy2(source,target)
    assert sha(target)==sha(source)


def make_comparison(path):
    size=(606,380)
    board=Image.new('RGB',(size[0]*2+8,size[1]+36),(44,51,60))
    ink=ImageDraw.Draw(board)
    font=ImageFont.truetype(str(Path(os.environ['WINDIR'])/'Fonts/msyh.ttc'),19)
    for col,name,label in [(0,'before','V13 修改前'),(size[0]+8,'candidate','V14 修改后')]:
        with Image.open(D/'renders'/f'{name}_starboard.png') as picture:
            crop=picture.convert('RGB').crop((298,159,1175,709))
            board.paste(crop.resize(size,Image.Resampling.LANCZOS),(col,36))
        ink.text((col+12,6),label,font=font,fill=(241,244,249))
    board.save(path)


def stage(folder,backup,target,metadata):
    folder.mkdir()
    backup.mkdir(parents=True)
    for file in LIVE.parent.glob(LIVE.stem+'.*'):
        if file.is_file():
            exact_copy(file,backup/file.name)
    assert sha(backup/LIVE.name)==metadata['baseline_sha256']
    shutil.copytree(backup,folder/'before')
    exact_copy(D/'candidate.na',folder/target.name)
    checks=folder/'checks';checks.mkdir()
    for name in ('snapshot.json','candidate_build.json','validation.json','support_obj_survey.json'):
        exact_copy(D/name,checks/name)
    preview=folder/'previews';preview.mkdir()
    for name in ('candidate_starboard.png','candidate_port.png','candidate_low.png','obj_reference.png'):
        exact_copy(D/'renders'/name,preview/name)
    exact_copy(D/'renders'/'candidate.json',preview/'manifest.json')
    make_comparison(preview/'anchor_bottom_comparison.png')
    recovery=folder/'recovery';recovery.mkdir()
    for name in ('basis.py','align_liner.py','fit_bottom.py','validate.py','render_join.py','publish_v14.py'):
        exact_copy(D/name,recovery/name)
    exact_copy(NATIVE/'evaluate_freeform.ps1',recovery/'evaluate_freeform.ps1')
    (folder/'说明.txt').write_text(f'''彼得罗巴甫洛夫斯克 V14

V13 的 1669 自由船体底缘与原船壳有高差。V14 用原蓝色船壳和后方斜唇的实际边线重做了两侧下沿。底部约 0.039 米嵌入原船壳，外表面沿原开口轮廓平顺收口。
对照 OBJ 的锚位、支承斜面和实际零件网格，四件 6 号三角支撑的上下接面与内衬贴合，因此保留原安装尺寸。锚、链、甲板梯道沿用 V13。
全船 {metadata['parts']} 件，改动为一件 1669。检查用本机 NavalArt 的原生曲面求值和离线渲染，实际游戏内载入尚未测试。

before 包含本次使用的 V13 原存档。恢复脚本依赖本项目的前一阶段和原 OBJ 坐标数据。
''','utf8')
    write_json(folder/'delivery.json',metadata)


def main():
    c=D/'candidate.na';digest=sha(c);source=sha(SOURCE)
    checks=report('validation.json');visual=report('renders/candidate.json');build=report('candidate_build.json')
    assert visual['input_sha256']==checks['candidate_sha256']==build['candidate_sha256']==digest
    assert visual['native_mesh_sha256']==checks['actual_mesh_sha256']==sha(D/'candidate_mesh.txt')
    assert source==sha(LIVE)==checks['input_sha256']==STATE['sha256']
    assert sha(OBJ_SOURCE['path'])==OBJ_SOURCE['sha256']
    target=LIVE.with_name(NAME+'.na')
    out=OUTPUTS/('Petropavlovsk_'+NAME)
    archive=out.with_suffix('.zip')
    ckpt=OUTPUTS/'checkpoints'/(datetime.now().strftime('%Y%m%d_%H%M%S')+'_Petropavlovsk_V14')
    backup=ckpt/'before'
    pending=target.with_suffix('.pending')
    assert all(not p.exists() for p in (target,out,archive,ckpt,pending))
    metadata=dict(ship_file=str(target),sha256=digest,parts=checks['parts'],baseline_file=str(LIVE),
                  baseline_sha256=source,rollback_file=str(backup/LIVE.name),archive=str(archive),
                  output_folder=str(out),native_geometry_checked=True,game_runtime_test=False)
    stage(out,backup,target,metadata)
    files={p.relative_to(out).as_posix():sha(p) for p in out.rglob('*') if p.is_file()}
    write_json(out/'files_sha256.json',files)
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in [*files,'files_sha256.json']:
            z.write(out/name,name)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert all(hashlib.sha256(z.read(name)).hexdigest()==h for name,h in files.items())
    with pending.open('xb') as f:
        f.write(c.read_bytes());f.flush();os.fsync(f.fileno())
    assert sha(pending)==digest and sha(LIVE)==source
    os.rename(pending,target)
    assert sha(target)==digest and sha(LIVE)==source
    metadata.update(installed=True,archive_sha256=sha(archive))
    write_json(ckpt/'STATE.json',metadata)
    write_json(D/'STATE.json',metadata)
    print(json.dumps(metadata,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
