from build_v46 import B, BASE, D, MODEL, digest, np, prefab_meshes, read, write_json
from render_v39 import render, Image, ImageDraw, ImageFont, FONT
import json

OVERVIEW=D/'Grozovoi_V46_Details.png'
ANCHORS=D/'Grozovoi_V46_Anchor_Tails.png'
BG='#E7EEF4'
INK='#193749'

def scene(parts,assets):
    rows=[]
    skipped=set()
    for p in parts.values():
        code=p.get('id')
        if p.get('isCustomPart')=='true' or code not in assets.keys()|{'701','0'}:
            skipped.add(code)
            continue
        v,f=B.world_mesh(p,assets)
        color=p.find('color').get('hex')
        rgb=[int(color[k:k+2],16) for k in (0,2,4)]
        rows.append((v[f],v.min(0),v.max(0),rgb))
    return rows,skipped


def view(scene,eye,center,span,lo,hi,size):
    tri=[]; paint=[]
    for t,a,b,color in scene:
        if np.all((b>=lo)&(a<=hi)):
            sub=t[np.all((t.max(1)>=lo)&(t.min(1)<=hi),axis=1)]
            tri.extend(sub)
            paint.extend([color]*len(sub))
    return render((np.array(tri),np.array(paint)),eye,np.array(center),span,size)


def board(scene):
    image=Image.new('RGB',(1494,1500),BG)
    pen=ImageDraw.Draw(image)
    size=(730,454)
    pen.text((12,9),'雷暴 V46　艉部、导轨与甲板舾装',font=ImageFont.truetype(FONT,28),fill=INK)
    views=[
        ('艉板闭合与锚槽',(.09,1.4,-.95),[0,3.43,-66],[12.5,7.45],[-6.3,1.3,-69],[6.3,5.2,-61.5]),
        ('完整内外导轨',(1.1,7.,.04),[0,3.5,-55.95],[24.6,15.30],[-7,2.5,-68],[7,5.5,-44.4]),
        ('右舷小艇、托架与吊机',(1.19,1.35,-.84),[1.5,6.,11.3],[18.5,11.1],[-8,3.3,4],[8,10.6,18]),
        ('左舷小艇、托架与吊机',(-1.1,1.35,-.74),[-1.55,6.,11.3],[18.5,11.1],[-8,3.3,4],[8,10.6,18]),
        ('两舷艏锚机、止链器和锚链',(.75,1.7,.38),[0,5.5,57.9],[12.5,7.48],[-5.3,4.6,51.8],[5.3,7.0,62.4]),
        ('艉绞盘、锚链与甲板舾装',(.35,1.7,-1.0),[0,3.9,-61.4],[12.5,7.46],[-5.7,3.4,-67.8],[5.7,6,-55.4]),
    ]
    for j,(title,eye,center,span,lo,hi) in enumerate(views):
        x=(j%2)*746+10
        y=(j//2)*480+50
        pen.text((x,y),title,font=ImageFont.truetype(FONT,19),fill=INK)
        if j==1:
            top=view(scene,eye,center,span,lo,hi,(size[0]*2,size[1]*2))
            image.paste(top.resize(size,Image.Resampling.LANCZOS),(x,y+25))
        else:
            image.paste(view(scene,eye,center,span,lo,hi,size),(x,y+25))
    image.save(OVERVIEW,optimize=True)


def anchor_board(scene):
    image=Image.new('RGB',(1410,828),BG)
    pen=ImageDraw.Draw(image)
    pen.text((14,9),'雷暴 V46　艏锚尾环连接',font=ImageFont.truetype(FONT,28),fill=INK)
    for j,sign in enumerate((-1,1)):
        x=12+j*700
        pen.text((x,56),('左舷' if sign<0 else '右舷')+'锚尾环',
                 font=ImageFont.truetype(FONT,20),fill=INK)
        overhead=view(scene,(sign*.18,2.3,-.10),[sign*1.93,5.40,59.30],
                      [3.78,2.0],[sign*1.93-1.15,4.6,57.7],[sign*1.93+1.15,6.3,61.3],(686,357))
        low=view(scene,(sign*.25,1.0,.75),[sign*1.99,5.44,59.29],
                 [2.31,1.20],[sign*1.99-1.,4.7,58.1],[sign*1.99+1.,6.3,60.65],(686,357))
        image.paste(overhead,(x,86))
        image.paste(low,(x,453))
    image.save(ANCHORS,optimize=True)


def preview():
    q=json.loads((D/'Verification.json').read_text('utf-8'))
    assert digest(MODEL)==q['sha256']
    _,_,parts=read(MODEL)
    view_scene, skipped=scene(parts,prefab_meshes())
    board(view_scene)
    anchor_board(view_scene)
    write_json(D/'Preview.json',{'sha256':q['sha256'],'images':{p.name:digest(p) for p in (OVERVIEW,ANCHORS)},
                                 'unrendered_codes':sorted(skipped,key=int)})

if __name__=='__main__':
    preview()

