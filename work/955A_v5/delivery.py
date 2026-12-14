from pathlib import Path
from shutil import copy2
from zipfile import ZipFile, ZIP_DEFLATED

from PIL import Image, ImageDraw, ImageFont

from build_v5 import HERE, digest


def run():
    render=HERE/'ReviewFinal'
    out=HERE.parents[1]/'outputs'/'955A_V5'
    width,height=1480,690
    title_height,row_header=67,40
    views=[('Sail','围壳前端'),('Deck','甲板闭合盖'),('Bow','艏部勾线与白线'),
           ('Walkway','水线与步道斜纹')]
    image=Image.new('RGB',(2*width,title_height+len(views)*(height+row_header)),(23,33,42))
    draw=ImageDraw.Draw(image)
    fonts=Path('C:/Windows/Fonts')
    title=ImageFont.truetype(str(fonts/'msyh.ttc'),32)
    label=ImageFont.truetype(str(fonts/'msyh.ttc'),25)
    for i,name in enumerate(('原贴图潜航 OBJ','NavalArt 955A V5')):
        draw.text((i*width+28,15),name,font=title,fill=(235,239,245))
    for index,(key,name) in enumerate(views):
        y=title_height+index*(height+row_header)
        for i,variant in enumerate(('OBJ','V5')):
            tile=Image.open(render/f'{key}_{variant}.png').convert('RGBA')
            assert tile.size==(width,height) and tile.getchannel('A').getbbox()
            draw.text((i*width+28,y+1),name,font=label,fill=(223,230,238))
            backing=Image.new('RGBA',tile.size,(189,200,209,255))
            image.paste(Image.alpha_composite(backing,tile).convert('RGB'),
                        (i*width,y+row_header))
    image.save(out/'955A_V5_Comparisons.png')
    blend='955A_V5_Review.blend'
    assert (render/blend).stat().st_size>1000000
    copy2(render/blend,out/blend)
    for name in ['955A_V5_Render.obj','955A_V5_Render.mtl',blend]:
        assert digest(render/name)==digest(out/name)
    names=['955A_V5.na','Verification.json','Installation.json','STATE.md',
           '955A_V5_Comparisons.png','955A_V5_Render.obj','955A_V5_Render.mtl']
    with ZipFile(out/'955A_V5_Stage.zip','w',ZIP_DEFLATED) as archive:
        for name in names:
            archive.write(out/name,name)
    saved=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/955A_V5.na'
    with ZipFile(out/'955A_V5_Stage.zip') as archive:
        assert archive.testzip() is None and archive.read(saved.name)==saved.read_bytes()
    print('Verified render sheet, review scene, and installed save.',digest(saved))


if __name__=='__main__':
    run()
