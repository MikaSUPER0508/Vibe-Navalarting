import json
from pathlib import Path
from shutil import copy2
from zipfile import ZipFile,ZIP_DEFLATED

from PIL import Image,ImageDraw,ImageFont

from build_v8 import HERE,digest


def run():
    out=HERE.parents[1]/'outputs'/'955A_V8'
    out.mkdir(exist_ok=True)
    saved=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/955A_V8.na'
    report=json.loads((HERE/'Verification.json').read_text('utf-8'))
    assert digest(saved)==report['candidate_sha256']==digest(HERE/saved.name)
    header,row,w,h=65,37,1480,690
    overview=Image.new('RGB',(2*w,header+2*(h+row)),(22,32,42))
    draw=ImageDraw.Draw(overview)
    font=Path('C:/Windows/Fonts/msyh.ttc')
    names=ImageFont.truetype(str(font),29)
    tags=ImageFont.truetype(str(font),23)
    for col,label in enumerate(('修改前 · 游戏库实档 V7','修改后 · 955A V8')):
        draw.text((col*w+23,12),label,font=names,fill='white')
    for r,(view,label) in enumerate((('Fairing','红标壳面与围板'),('Cover','甲板勾线合并'))):
        y=header+r*(row+h)
        for c,status in enumerate(('Before','After')):
            draw.text((c*w+23,y),label,font=tags,fill='white')
            tile=Image.open(HERE/f'{view}_{status}.png').convert('RGBA')
            assert tile.size==(w,h) and tile.getchannel('A').getbbox()
            composite=Image.alpha_composite(Image.new('RGBA',tile.size,(189,202,212,255)),tile)
            overview.paste(composite.convert('RGB'),(c*w,y+row))
    compare='955A_V8_Comparisons.png'
    overview.save(out/compare)
    outputs=(saved.name,'Verification.json','Installation.json','STATE.md')
    for file in outputs:
        copy2(HERE/file,out/file)
    bundle=out/'955A_V8_Stage.zip'
    with ZipFile(bundle,'w',ZIP_DEFLATED) as z:
        for name in (*outputs,compare):
            z.write(out/name,name)
    with ZipFile(bundle) as z:
        assert z.testzip() is None and z.read(saved.name)==saved.read_bytes()
    print('Verified installed save and package',digest(saved))


if __name__=='__main__':
    run()
