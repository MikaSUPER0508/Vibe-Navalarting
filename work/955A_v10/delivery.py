import json
from pathlib import Path
from shutil import copy2
import tempfile
from zipfile import ZipFile,ZIP_DEFLATED

from PIL import Image,ImageDraw,ImageFont

from build_v10 import CANDIDATE,HERE,digest,read


OUT=HERE.parents[1]/'outputs/955A_V10'
SAVES=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
PUBLISHED_DRAFT='40f08e4f6e548fc571aece9d18ec9da40ab8022cce722176eb5749a60f38760f'


def install_final(report):
    target=SAVES/CANDIDATE.name
    final_hash=report['candidate_sha256']
    assert digest(CANDIDATE)==final_hash
    actual=digest(target)
    if actual!=final_hash:
        assert actual==PUBLISHED_DRAFT, 'V10 was edited after the initial publication'
        assert digest(SAVES/'955A_V9.na')==report['baseline_sha256'],'The V9 source changed'
        with tempfile.NamedTemporaryFile(dir=SAVES,prefix='.955A-V10-',suffix='.pending',
                                         delete=False) as file:
            stage=Path(file.name)
        try:
            copy2(CANDIDATE,stage)
            assert digest(stage)==final_hash and digest(target)==PUBLISHED_DRAFT
            stage.replace(target)
        finally:
            stage.unlink(missing_ok=True)
    assert digest(target)==final_hash and len(read(target)[0])==report['parts']
    (HERE/'Installation.json').write_text(json.dumps({
        'path':str(target),'sha256':final_hash,'parts':report['parts'],
        'source_sha256':report['baseline_sha256'],'byte_verified':True,
        'game_runtime_test':False
    },ensure_ascii=False,indent=2),encoding='utf-8')
    return target


def preview():
    panel=Image.new('RGB',(1264,1352),(20,28,34))
    draw=ImageDraw.Draw(panel)
    title=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',31)
    label=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',24)
    draw.text((22,11),'955A V10 · 围壳与艉舵数字水尺',font=title,fill=(241,242,238))
    for row,(name,region) in enumerate((('Sail','围壳'),('Rudder','艉部上方垂直舵'))):
        for col,(side,suffix) in enumerate(((-1,'左舷'),(1,'右舷'))):
            x,y=16+col*620,65+row*639
            image=Image.open(HERE/f'{name}_Draft_Scale_{side}.png').convert('RGBA')
            assert image.size==(900,900) and image.getchannel('A').getbbox()
            image=image.crop((0,0,900,882)).resize((612,600),Image.Resampling.LANCZOS)
            backing=Image.new('RGBA',image.size,(106,117,126,255))
            panel.paste(Image.alpha_composite(backing,image).convert('RGB'),(x,y+31))
            draw.text((x+5,y-1),f'{region} · {suffix}',font=label,fill=(222,226,226))
    panel.save(OUT/'955A_V10_数字水尺.png')


def run():
    report=json.loads((HERE/'Verification.json').read_text('utf-8'))
    installed=install_final(report)
    preview()
    for name in (installed.name,'Verification.json','Installation.json'):
        copy2(HERE/name,OUT/name)
    document='NavalArt_核潜艇制作经验.md'
    names=[installed.name,document,'955A_V10_数字水尺.png','Verification.json','Installation.json']
    bundle=OUT/'955A_V10_阶段交付.zip'
    with ZipFile(bundle,'w',ZIP_DEFLATED) as archive:
        for name in names:
            archive.write(OUT/name,name)
    with ZipFile(bundle) as archive:
        assert archive.testzip() is None and archive.read(installed.name)==installed.read_bytes()
    print(f'{installed} {report["candidate_sha256"]}')


if __name__=='__main__':
    run()
