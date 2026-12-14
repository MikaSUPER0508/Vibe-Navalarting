from pathlib import Path
from shutil import copy2
import json
import os
import sys
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED

from PIL import Image, ImageDraw, ImageFont

from build_v6 import HERE,digest
from install import install


def files():
    out=HERE.parents[1]/'outputs'/'955A_V6'
    out.mkdir(exist_ok=True)
    saved=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/955A_V6.na'
    return out,saved


def publish():
    out,saved=files()
    candidate=HERE/'955A_V6.na'
    installation=HERE/'Installation.json'
    review=HERE/'Verification.json'
    if saved.exists():
        previous=json.loads(installation.read_text('utf-8'))
        verified=json.loads(review.read_text('utf-8'))
        assert previous['sha256']==digest(saved)
        assert verified['candidate_sha256']==digest(candidate)
        assert verified['baseline_sha256']==digest(saved.parent/'955A_V5.na')
        with NamedTemporaryFile(dir=saved.parent,suffix='.pending',delete=False) as f:
            stage=Path(f.name)
            f.write(candidate.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        try:
            assert previous['sha256']==digest(saved) and digest(stage)==digest(candidate)
            stage.replace(saved)
        finally:
            stage.unlink(missing_ok=True)
        assert digest(saved)==verified['candidate_sha256']
        previous.update(sha256=digest(saved),parts=verified['parts'])
        installation.write_text(json.dumps(previous,indent=2,ensure_ascii=False),'utf-8')
    else:
        install(saved,candidate,installation,source_name='955A_V5.na',verification_path=review)
    models=Path('E:/海军素材/模型/3468260539/3468260539/ships/wp_ssbn_borei_a')
    for name in ('955A_V6_Render.obj','955A_V6_Render.mtl'):
        file=HERE/'FinalBow'/name
        if (models/name).exists():
            assert digest(models/name)==digest(out/name)
        copy2(file,models/name)
        assert digest(file)==digest(models/name)
        copy2(file,out/name)
    for name in ('955A_V6.na','Verification.json','Installation.json','STATE.md'):
        copy2(HERE/name,out/name)


def assemble():
    out,saved=files()
    title,row,w,h=67,39,1480,690
    views=[('ForwardFrames','艏侧原版围板与格栅'),
           ('RecessFrame','凹面处围板落座'),
           ('AftFrames','艉侧原版围板'),
           ('Walkway','白色格栅与独立主线'),
           ('Bow','艏尖水线')]
    sheet=Image.new('RGB',(w*2,title+len(views)*(h+row)),(23,33,42))
    draw=ImageDraw.Draw(sheet)
    font=Path('C:/Windows/Fonts/msyh.ttc')
    head=ImageFont.truetype(str(font),32)
    small=ImageFont.truetype(str(font),24)
    for i,label in enumerate(('潜航 OBJ 与原贴图','NavalArt V6 存档回读')):
        draw.text((i*w+25,13),label,font=head,fill='white')
    for j,(key,label) in enumerate(views):
        version=HERE/('FinalBow' if key=='Bow' else 'ReviewFinal')
        y=title+j*(h+row)
        for i,variant in enumerate(('OBJ','V6')):
            patch=Image.open(version/f'{key}_{variant}.png').convert('RGBA')
            assert patch.size==(w,h) and patch.getchannel('A').getbbox()
            draw.text((i*w+25,y+1),label,font=small,fill='white')
            matte=Image.new('RGBA',patch.size,(190,204,215,255))
            sheet.paste(Image.alpha_composite(matte,patch).convert('RGB'),(i*w,y+row))
    sheet.save(out/'955A_V6_Comparisons.png')
    blend=HERE/'FinalBow'/'955A_V6_Review.blend'
    assert blend.stat().st_size>1_000_000
    copy2(blend,out/blend.name)
    names=('955A_V6.na','Verification.json','Installation.json','STATE.md',
           '955A_V6_Comparisons.png','955A_V6_Render.obj','955A_V6_Render.mtl')
    archive=out/'955A_V6_Stage.zip'
    with ZipFile(archive,'w',ZIP_DEFLATED) as z:
        for n in names:
            z.write(out/n,n)
    with ZipFile(archive) as z:
        assert z.testzip() is None and z.read(saved.name)==saved.read_bytes()
    assert digest(out/blend.name)==digest(blend)
    print('Verified V6 save, Blender scene, visual evidence and archive.',digest(saved))


if __name__=='__main__':
    (assemble if '--assemble' in sys.argv else publish)()
