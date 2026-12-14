import json

from build_v48 import BASE,D,MODEL,digest,mesh_assets,np,read,write_json
from render_v46 import FONT,Image,ImageDraw,ImageFont,scene,view

IMAGE=D/'Grozovoi_V48_Fittings.png'
BG='#E7EEF4'
INK='#193749'

def preview():
    qa=json.loads((D/'Verification.json').read_text('utf-8'))
    assert digest(MODEL)==qa['sha256']
    _,_,parts=read(MODEL)
    assets=mesh_assets()
    data,skipped=scene(parts,assets)
    before,_=scene(read(BASE)[2],assets)
    image=Image.new('RGB',(1480,1545),BG)
    draw=ImageDraw.Draw(image)
    draw.text((12,8),'雷暴 V48　甲板舾装与上层建筑细节',font=ImageFont.truetype(FONT,29),fill=INK)
    frames=[
        ('手改 V47 艉甲板',before,(1.22,1.00,-.92),[0,6.15,-64.7],[14.9,9.9],[-6.6,2.9,-69],[6.6,12.5,-60.8]),
        ('V48 艉旗杆、灯位与栏杆',data,(1.22,1.00,-.92),[0,6.15,-64.7],[14.9,9.9],[-6.6,2.9,-69],[6.6,12.5,-60.8]),
        ('右舷原版圆筒与托架',data,(1.1,.97,-.63),[5.5,4.1,-32.28],[8.15,5.35],[3.7,3.2,-35.4],[7.0,5.7,-29.15]),
        ('左舷原版圆筒与托架',data,(-1.1,.97,-.63),[-5.5,4.1,-32.28],[8.15,5.35],[-7.0,3.2,-35.4],[-3.7,5.7,-29.15]),
        ('两舷新增登踏环与救生圈',data,(-1.07,.69,-.81),[-3.30,4.42,-26.75],[10.5,6.95],[-6.,3.4,-31.1],[-2.6,7.2,-21.2]),
        ('前部舷灯、灯座与甲板舾装',data,(1.3,.91,-.46),[3.3,8.7,22.6],[10.9,7.2],[0.7,3.1,16.9],[6.8,12.5,28.1]),
    ]
    for j,(label,rows,eye,c,span,lo,hi) in enumerate(frames):
        x=(j%2)*736+9
        y=(j//2)*495+54
        draw.text((x,y),label,font=ImageFont.truetype(FONT,19),fill=INK)
        image.paste(view(rows,eye,c,span,lo,hi,(722,461)),(x,y+25))
    image.save(IMAGE,optimize=True)
    write_json(D/'Preview.json',{'sha256':qa['sha256'],'image_sha256':digest(IMAGE),
                                 'unrendered_codes':sorted(skipped,key=int)})

if __name__=='__main__':
    preview()

