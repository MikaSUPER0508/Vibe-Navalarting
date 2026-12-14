from survey_v41 import *
from build_v37 import top_faces
from build_v39 import height
from deliver_v38 import render
from PIL import Image,ImageDraw,ImageFont

_,ship,parts=read(BASE)
g=group_ids(ship)
stock=meshes()
frames=[]
for i,p in parts.items():
    code=p.get('id')
    if code not in stock and code not in ('0','701'):continue
    v,f=B.world_mesh(p,stock)
    lo,hi=v.min(0),v.max(0)
    if not (hi[2]>18 and hi[1]>1.0):continue
    paint=p.find('color').get('hex')
    frames.append((i,v[f],lo,hi,[int(paint[k:k+2],16) for k in (0,2,4)]))
views=[
 ('Bow / near overhead',(.65,1.16,.53),[0,5.0,57],[29,14],[ -8,1,37],[8,9,69]),
 ('Stem / three quarter',(.65,.43,1.12),[0,5.3,65.6],[10.,7.0],[-3.8,1,59],[3.8,7.5,69]),
 ('Port sheer',(-1,.23,0.10),[0,4.65,54.8],[32,9.5],[-7.8,1,37.5],[7.8,6.75,69]),
 ('Tip from above',(.058,2.4,.53),[0,5.75,66.10],[6.4,5.9],[-2.7,3.8,62.8],[2.7,6.4,69]),
]
page=Image.new('RGB',(1332,935),'#DCE6EC');draw=ImageDraw.Draw(page)
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',18)
for j,(label,look,center,span,ma,mb) in enumerate(views):
    t=[];colors=[]
    for i,src,lo,hi,color in frames:
        if np.all((hi>=ma)&(lo<=mb)):
            sel=src[np.all((src.max(1)>=ma)&(src.min(1)<=mb),axis=1)]
            t.extend(sel);colors.extend([color]*len(sel))
    x=9+(j%2)*662;y=9+(j//2)*463
    draw.text((x,y),label,fill='#253D49',font=font)
    page.paste(render((np.array(t),np.array(colors)),look,np.array(center),span,(653,427)),(x,y+29))
page.save(D/'Initial.png')
