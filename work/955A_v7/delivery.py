import json
from pathlib import Path
from shutil import copy2
from zipfile import ZipFile,ZIP_DEFLATED
import xml.etree.ElementTree as ET

from PIL import Image,ImageDraw,ImageFont

from build_v7 import HERE,digest,read


def deliver():
    out=HERE.parents[1]/'outputs'/'955A_V7'
    out.mkdir(exist_ok=True)
    report=json.loads((HERE/'Verification.json').read_text('utf-8'))
    prev,_=read(HERE/'Input_955A_V6.na')
    final,_=read(HERE/'955A_V7.na')
    changed=set(report['changed_original_ids'])
    assert all(ET.tostring(final[i])==ET.tostring(p) for i,p in prev.items() if i not in changed)
    saved=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/955A_V7.na'
    assert digest(saved)==report['candidate_sha256']
    w,h=1480,690
    page=Image.new('RGB',(2*w,65+2*(h+38)),(22,32,42))
    draw=ImageDraw.Draw(page)
    face=Path('C:/Windows/Fonts/msyh.ttc')
    title=ImageFont.truetype(str(face),30)
    detail=ImageFont.truetype(str(face),23)
    for i,label in enumerate(('修改前 · V6','贴合后 · V7')):
        draw.text((i*w+25,13),label,font=title,fill='white')
    for j,(key,label) in enumerate((('Marked','255 色标记处'),('Deck','两舷甲板盖勾线'))):
        for i,stage in enumerate(('Before','After')):
            y=65+j*(h+38)
            draw.text((i*w+25,y),label,font=detail,fill='white')
            png=Image.open(HERE/f'{key}_{stage}.png').convert('RGBA')
            assert png.size==(w,h) and png.getchannel('A').getbbox()
            flat=Image.alpha_composite(Image.new('RGBA',png.size,(185,200,211)),png)
            page.paste(flat.convert('RGB'),(i*w,y+38))
    image='955A_V7_Comparisons.png'
    page.save(out/image)
    names=('955A_V7.na','Installation.json','Verification.json','STATE.md')
    for n in names:
        copy2(HERE/n,out/n)
    archive=out/'955A_V7_Stage.zip'
    with ZipFile(archive,'w',ZIP_DEFLATED) as z:
        for n in (*names,image):
            z.write(out/n,n)
    with ZipFile(archive) as z:
        assert z.testzip() is None and z.read(saved.name)==saved.read_bytes()
    print('Verified V7 package and saved bytes.',digest(saved))


if __name__=='__main__':
    deliver()
