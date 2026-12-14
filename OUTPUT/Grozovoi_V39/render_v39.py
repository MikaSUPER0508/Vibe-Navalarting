import sys

from build_v39 import B, D, MODEL, N, np, read, digest, write_json
sys.path.insert(0,str(D.parent/'Grozovoi_V38'))
from deliver_v38 import render
from PIL import Image, ImageDraw, ImageFont

IMAGE=D/'Grozovoi_V39_Details.png'
FONT='C:/Windows/Fonts/msyh.ttc'


def meshes():
    out={}
    for p in (B.P/'Grozovoi_V32/Native_Meshes.npz',D/'Stock_Deck_Fittings.npz',
              D/'Weapon_Render_Meshes.npz',D/'User_Fittings_Meshes.npz'):
        with np.load(p) as z:
            out.update({k[1:]:(z[k],z['f'+k[1:]]) for k in z.files if k.startswith('v')})
    return out | B.PREFABS


def render_stage():
    stock=meshes()
    _,_,parts=read(MODEL)
    values=[]
    missing=set()
    for i,p in parts.items():
        if p.get('id') not in ('0','701') and p.get('id') not in stock:
            missing.add(p.get('id'));continue
        v,f=B.world_mesh(p,stock)
        color=p.find('color').get('hex')
        values.append((v[f],v.min(0),v.max(0),[int(color[j:j+2],16) for j in (0,2,4)]))
    views=[('前桅与舰桥侧梯',(1.28,.47,-.88),[0.,16.4,14.8],[13,20],[-6.8,5,5],[6.8,28,25]),
           ('后桅三脚支撑与直梯',(1.6,.52,-.52),[0.,12.25,-20.25],[13,16.8],[-6,3,-26],[6,22,-14]),
           ('艏炮挡浪板与背撑',(.52,1.48,.25),[0.,5.4,50.8],[14.1,7.7],[-7,2,40],[7,10,60]),
           ('3 号主炮后方甲板凸台',(1.05,1.45,-.62),[0.,5.4,-48.5],[15,8.2],[-6.4,2,-56],[6.4,11,-41]),
           ('中部防空平台与弹药箱',(1.10,1.5,-.84),[4.0,5.6,-7.03],[11,6.7],[-.9,3,-12],[8,11,-2]),
           ('前部上层建筑栏杆',(1.75,.73,-.56),[0.8,9.9,16.9],[13,7.75],[-6,5,9],[7,16,26])]
    sheet=Image.new('RGB',(1472,1600),'#E7EEF4')
    draw=ImageDraw.Draw(sheet)
    draw.text((14,9),'雷暴 V39  桅杆、通道与甲板舾装',font=ImageFont.truetype(FONT,28),fill='#193749')
    for j,(label,cam,center,span,lo,hi) in enumerate(views):
        x=10+729*(j%2); y=54+515*(j//2)
        pts=[]; rgb=[]
        for t,l,h,c in values:
            if np.all((h>=lo)&(l<=hi)):
                tt=t[np.all((t.max(1)>=lo)&(t.min(1)<=hi),axis=1)]
                pts.extend(tt); rgb.extend([c]*len(tt))
        draw.text((x+2,y),label,font=ImageFont.truetype(FONT,17),fill='#193749')
        image=render((np.array(pts),np.array(rgb)),cam,np.array(center),span,(721,482))
        sheet.paste(image,(x,y+26))
    sheet.save(IMAGE,optimize=True)
    write_json(D/'Preview.json',{'model_sha256':digest(MODEL),'file':IMAGE.name,'image_sha256':digest(IMAGE),
                                 'mesh_codes_without_preview':sorted(missing,key=int)})


if __name__=='__main__':
    render_stage()
