import json

from build_v47 import BASE, D, MODEL, digest, np, read, v46, write_json
from render_v46 import board, scene, view, Image, ImageDraw, ImageFont, FONT

IMAGE=D/'Grozovoi_V47_Deck_Tracks_Stairs.png'

def preview():
    qa=json.loads((D/'Verification.json').read_text('utf-8'))
    assert digest(MODEL)==qa['sha256'] and digest(BASE)==qa['input_sha256']
    assets=v46.prefab_meshes()
    orig,_=scene(read(BASE)[2],assets)
    final,skip=scene(read(MODEL)[2],assets)
    sheet=Image.new('RGB',(1490,1634),'#E7EEF4')
    pen=ImageDraw.Draw(sheet)
    pen.text((14,7),'雷暴 V47　艉甲板、导轨与后甲板室斜梯',
             font=ImageFont.truetype(FONT,29),fill='#193749')
    panes=[
        ('手改 V46 艉部',orig,(.53,1.62,-1.),[0,3.34,-64.24],[13.7,9.38],[-6.5,2.25,-68.5],[6.5,5,-59.0]),
        ('V47 艉部闭合',final,(.53,1.62,-1.),[0,3.34,-64.24],[13.7,9.38],[-6.5,2.25,-68.5],[6.5,5,-59.0]),
        ('手改 V46 艉甲板导轨',orig,(1.1,7.,.04),[0,3.5,-55.95],[24.6,16.5],[-7,2.5,-68],[7,5.5,-44.4]),
        ('V47 艉甲板导轨',final,(1.1,7.,.04),[0,3.5,-55.95],[24.6,16.5],[-7,2.5,-68],[7,5.5,-44.4]),
    ]
    for sign, side in ((1,'右舷'),(-1,'左舷')):
        c=np.array([3.14*sign,4.96,-29.25]);lim=np.array([1.7,2.25,2.55])
        panes.append((side+'斜梯、外伸平台及扶手',final,(1.34*sign,.74,-.59),c,[4.9,3.36],c-lim,c+lim))
    for j,(label,values,eye,c,span,lo,hi) in enumerate(panes):
        x=(j%2)*741+10
        y=(j//2)*525+50
        pen.text((x,y),label,font=ImageFont.truetype(FONT,19),fill='#193749')
        size=(728,490)
        large=j in (2,3)
        canvas=view(values,eye,c,span,lo,hi,(size[0]*2,size[1]*2) if large else size)
        if large:
            canvas=canvas.resize(size,Image.Resampling.LANCZOS)
        sheet.paste(canvas,(x,y+25))
    sheet.save(IMAGE,optimize=True)
    write_json(D/'Preview.json',{'sha256':qa['sha256'],'image_sha256':digest(IMAGE),
                                 'unrendered_codes':sorted(skip,key=int)})

if __name__=='__main__':
    preview()

