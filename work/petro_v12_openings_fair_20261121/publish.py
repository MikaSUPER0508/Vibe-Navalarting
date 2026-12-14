from datetime import datetime
import os
import zipfile

from common import *
from PIL import Image, ImageDraw, ImageFont


NAME='V13_Anchor_Fairing_Deck_Openings'
OUTPUTS=D.parent.parent/'outputs'
VIEWS=('anchor_starboard','anchor_port','stairwells_example','stairwells_port',
       'stairwells_forward','stairwell_bridge','round_platform_hatch')


def info(name):
    return json.loads((D/name).read_text('utf8'))


def copy_verified(p,destination):
    shutil.copy2(p,destination)
    assert sha(p)==sha(destination)


def comparison(view, left, right, crop, size, name):
    w,h=size
    surface=Image.new('RGB',(w*2+8,h+34),(49,57,67))
    text=ImageDraw.Draw(surface)
    font=ImageFont.truetype(str(Path(os.environ['WINDIR'])/'Fonts/msyh.ttc'),18)
    for col,preview,label in [(0,left,'V12 修改前'),(w+8,right,'V13 修改后')]:
        with Image.open(D/'renders'/f'{preview}.png') as img:
            surface.paste(img.convert('RGB').crop(crop).resize(size,Image.Resampling.LANCZOS),(col,34))
        text.text((col+12,5),label,font=font,fill=(239,242,246))
    surface.save(view/f'{name}.png')


def build_package(folder, checkpoint, metadata, total):
    folder.mkdir()
    backups=checkpoint/'before'
    backups.mkdir(parents=True)
    for p in LIVE.parent.glob(LIVE.stem+'.*'):
        if p.is_file():
            copy_verified(p,backups/p.name)
    assert sha(backups/LIVE.name)==metadata['input_sha256']
    shutil.copytree(backups,folder/'before')
    copy_verified(D/'candidate.na',folder/(NAME+'.na'))
    checks=folder/'checks';checks.mkdir()
    for filename in ('build.json','verified_deck.json','curves_final.json','anchor_markup.json','opening_survey.json'):
        copy_verified(D/filename,checks/filename)
    view=folder/'previews';view.mkdir()
    for name in VIEWS:
        copy_verified(D/'renders'/f'{name}.png',view/f'{name}.png')
    comparison(view,'anchor_before','anchor_starboard',(466,392,983,731),(540,354),'anchor_comparison')
    comparison(view,'stairwells_example_before','stairwells_example',(316,126,998,731),(540,479),'stairwell_comparison')
    recovery=folder/'recovery';recovery.mkdir()
    for filename in ('common.py','find_openings.py','fair_anchor.py','shape_anchor.py',
                     'cut_openings.py','verify_deck.py','check_curves.py','render_check.py','publish.py'):
        copy_verified(D/filename,recovery/filename)
    copy_verified(PRIOR/'evaluate_freeform.ps1',recovery/'evaluate_freeform.ps1')
    source=info('snapshot.json')
    prior_sources=json.loads((PRIOR/'sources.json').read_text('utf8'))
    source['obj_transform']=prior_sources['obj_transform']
    source['recovery_work_directory']=str(D)
    source['project_dependencies']=str(PRIOR)
    write_json(checks/'sources.json',source)
    write_json(view/'verification.json',dict(candidate_sha256=metadata['sha256'], views=list(VIEWS),
            anchor=info('renders/anchor_final.json'),deck=info('renders/deck.json')))
    (folder/'说明.txt').write_text(f'''彼得罗巴甫洛夫斯克 V13

本版以 V12_Upper_Structure_Anchor_Recess.na 为底稿，成品 {total} 件。
船首左右锚穴共用同一件对称的 1669。蓝框标出的两段内衬沿原开口和底部接合线重整曲面。锚、链及其固定件按原坐标保留。
对照完整 OBJ 打开 5 处梯道口和 3 处小舱口。截图中栏杆之间的梯道和另一舷梯道均开至下层甲板。舰桥梯道曾被下方实体挡住，已一并开通。
地板沿舰首舰尾分为矩形和梯形。3 处小舱口以倒角简化原圆角，其中一处舱口边缘仍有原桅杆通过。已检查原栏杆底脚支撑。

锚穴通过本机 NavalArt 的零件解析和样条求值。已完成开口净空、零件差异和离线预览检查，游戏内完整载入尚未测试。
before 中是本次使用的 V12 原件。recovery 中脚本依赖当前项目的原 OBJ 变换数据和 V12 工作目录，可在原项目中恢复。
''','utf8')


def main():
    build=info('build.json'); deck=info('verified_deck.json'); curves=info('curves_final.json')
    candidate=D/'candidate.na'
    digest=sha(candidate)
    assert digest==build['candidate_sha256']==deck['candidate_sha256']
    assert sha(D/'candidate_mesh.txt')==curves['evaluated_mesh_sha256']
    assert all(q['ratio']<.68 for q in curves['relative_curves'])
    assert curves['new_exposure_points_over_hull']==0 and all(q['new_intersections']==0 for q in curves['clearance'])
    assert len(deck['apertures'])==8
    for item in ('anchor_final','deck'):
        assert info(f'renders/{item}.json')['candidate_sha256']==digest
    input_digest=sha(SOURCE)
    assert input_digest==build['source_sha256']==sha(LIVE)
    reference=info('snapshot.json')['reference_obj']
    assert sha(reference['path'])==reference['sha256']
    total=len(load(candidate)[1]);assert total==deck['scope']['after']
    target=LIVE.with_name(NAME+'.na')
    folder=OUTPUTS/('Petropavlovsk_'+NAME)
    archive=folder.with_suffix('.zip')
    checkpoint=OUTPUTS/'checkpoints'/(datetime.now().strftime('%Y%m%d_%H%M%S')+'_Petropavlovsk_V13')
    assert all(not p.exists() for p in (target,folder,archive,checkpoint)), 'Existing deliverable needs review'
    metadata=dict(ship_file=str(target),sha256=digest,parts=total,input_file=str(LIVE),input_sha256=input_digest,
                  backup_file=str(checkpoint/'before'/LIVE.name),output_folder=str(folder),archive=str(archive),
                  native_geometry_checked=True,game_runtime_test=False)
    build_package(folder,checkpoint,metadata,total)
    write_json(folder/'delivery.json',metadata)
    files={p.relative_to(folder).as_posix():sha(p) for p in folder.rglob('*') if p.is_file()}
    write_json(folder/'files_sha256.json',files)
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as bundle:
        for entry in [*files,'files_sha256.json']:
            bundle.write(folder/entry,entry)
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        assert all(hashlib.sha256(bundle.read(k)).hexdigest()==value for k,value in files.items())

    pending=target.with_suffix('.pending')
    with pending.open('xb') as f:
        f.write(candidate.read_bytes());f.flush();os.fsync(f.fileno())
    assert sha(pending)==digest and sha(LIVE)==input_digest and not target.exists()
    os.rename(pending,target)
    assert sha(target)==digest and sha(LIVE)==input_digest
    metadata.update(installed=True,archive_sha256=sha(archive))
    write_json(checkpoint/'STATE.json',metadata)
    write_json(D/'STATE.json',metadata)
    print(json.dumps(metadata,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
