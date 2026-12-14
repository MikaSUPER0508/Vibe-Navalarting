from PIL import Image, ImageDraw, ImageFont
from orth_probe import load
from orthogonal import D,F,SourceHull,np
from preview import raster


VIEWS=[('Stem side',[1,0,0],[0,2,100],[11,11],31),('Stem from ahead',[.23,.12,.98],[0,2,100],[11,11],31),
       ('Raked transom', [.40,.14,-1.],[0,2,-100],[9,8],40),('Stern quarter', [.84,.53,-1.],[0,3,-89],[20,10.5],23),
       ('Stern from below',[.68,-.7,-.65],[0,-3,-91],[17,10],26),('Aft deck step',[.4,.70,-.84],[0,7,-72],[12,7],32)]


def draw_pair(source,scenes,path):
    rows=[]
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',20)
    for name,eye,origin,size,scale in VIEWS:
        items=[(label,raster(t,c,eye,origin,size,scale)[0]) for label,t,c in scenes]
        w,h=items[0][1].size
        im=Image.new('RGB',(len(items)*(w+8)-8,h+35),'#18202B')
        d=ImageDraw.Draw(im)
        for k,(label,im2) in enumerate(items):
            x=k*(w+8)
            d.text((x+8,7),f'{name} / {label}',font=font,fill='white')
            im.paste(im2,(x,35))
        rows.append(im)
    for i,im in enumerate(rows):
        im.save(path / f'End_{i+1}.png')


if __name__=='__main__':
    src=SourceHull()
    parts,w,_=load()
    palette=np.array([[int(p.find('color').get('hex')[i:i+2],16) for i in (0,2,4)] for p in parts])
    folder=D/'end_review'
    folder.mkdir(exist_ok=True)
    draw_pair(src,[('OBJ',src.tris,np.tile([113,140,154],(len(src.tris),1))),
                   ('Current NA',w[:,F].reshape(-1,3,3),np.repeat(palette,12,axis=0))],folder)
