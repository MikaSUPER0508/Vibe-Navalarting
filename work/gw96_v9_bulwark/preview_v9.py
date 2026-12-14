import json
import sys

from build_v9 import D, MODEL, np, read

sys.path.insert(0,str(D.parent/'gw96_v8_stock'))
from render import arrays, raster
from PIL import Image, ImageDraw, ImageFont


def preview():
    s=json.loads((D/'Build.json').read_text(encoding='utf8'))
    model=[read(D/'input.na')[1:],read(MODEL)[1:]]
    scenes=[arrays(p,g) for p,g in model]
    labels=[('UPPER-SIDE TRANSITION',([1.,.035,.06],[0,5.2,63.],[26.,3.0],17)),
            ('FOREDECK AND BULWARK',([.63,.73,.48],[0,9.,90.],[22.,9.7],20)),
            ('STEM CLOSURE',([.66,.74,.53],[0,10.7,103.],[7.4,3.1],59)),
            ('BOW SHELL COURSES',([1.,.0,.0],[0,2.35,73.],[35.,9.8],12.5))]
    base=Image.new('RGB',(1790,1480),(22,29,39)); dr=ImageDraw.Draw(base)
    regular=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',20)
    title=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',28)
    dr.text((12,12),'GW96  /  Thin deck, bulwarks and longer bow plates',font=title,fill='#ebf0f6')
    y=56
    for row,(label,view) in enumerate(labels):
        eye,center,half,scale=view
        for j in (0,1):
            im,basis,wh=raster(scenes[j],(eye,center,half,2*scale))
            if row==3:
                _,g=model[j]; w=ImageDraw.Draw(im)
                suffix='old' if j==0 else 'new'
                upper=s['upper_'+suffix]
                ids=upper+s['lower_'+suffix]
                for i in ids:
                    outline=g[i][[0,2,6,4,0]]
                    coords=(outline-center)@basis[:2].T*[2*scale,-2*scale]+wh/2
                    fill=(150,171,188) if i in upper else (153,94,86)
                    w.line([tuple(p) for p in coords],fill=fill,width=2)
            im=im.resize((im.width//2,im.height//2),Image.Resampling.LANCZOS)
            h=im.height
            x=10+890*j
            dr.text((x,y),f'V{8+j}  /  {label}',font=regular,fill='#cfd9e8')
            base.paste(im,(x,y+27))
        y+=h+37
    base.crop((0,0,1790,y)).save(D/'Comparison.png')


if __name__=='__main__':
    preview()
