import json
import sys

from refit import D, MODEL, native, np, read, sections

sys.path.insert(0,str(D.parent/'gw96_v8_stock'))
from render import arrays, raster
from PIL import Image, ImageDraw, ImageFont


def preview():
    l0=json.loads((D/'V9_layout.json').read_text())
    l1=json.loads((D/'Build.json').read_text())
    sources=[read(D/'input.na')[1:],read(MODEL)[1:]]
    shots=[arrays(p,g) for p,g in sources]
    wall_ids=[l0['walls'],sum(l1['walls'].values(),[])]
    base=Image.new('RGB',(1648,1250),'#161d27'); d=ImageDraw.Draw(base)
    large=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',25)
    regular=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',19)
    d.text((12,12),'GW96  /  Bulwarks seated on the actual shell edge',font=large,fill='#eef2f5')
    views=[('AFT SHOULDER',([.77,.58,.57],[10.,8.1,-63.5],[5.,2.0],80)),
           ('BOW',([.75,.60,.54],[.7,10.5,103.],[8.,3.2],50))]
    y=55
    for label,view in views:
        for j,shot in enumerate(shots):
            x=12+820*j
            d.text((x,y),f'V{9+j}  /  {label}',font=regular,fill='#dce5ef')
            eye,center,half,px=view
            im,_,_=raster(shot,(eye,center,half,2*px))
            im=im.resize((im.width//2,im.height//2),Image.Resampling.LANCZOS)
            base.paste(im,(x,y+26))
        y+=im.height+34
    # Orthographic section cut constructed from the saved 701 triangle faces.
    for j,(p,g) in enumerate(sources):
        x=12+820*j
        d.text((x,y),f'V{9+j}  /  SECTION AT Z = -63 M',font=regular,fill='#dce5ef')
        im=Image.new('RGB',(800,310),'#161d27')
        lines=ImageDraw.Draw(im)
        z=-63.; center=np.array([10.28,8.09]); scale=275.
        for i,q in g.items():
            if not(q[:,2].min()<z<q[:,2].max()) or q[:,0].max()<8.8 or q[:,1].max()<7.3:
                continue
            cut=sections(q[native.F],z)
            if not len(cut):
                continue
            pairs=((cut[:,[0,1]]-center)*[scale,-scale]+[400,155]).reshape(-1,2,2)
            color='#e7b46c' if i in wall_ids[j] else '#72869a'
            for a,b in pairs:
                lines.line([tuple(a),tuple(b)],fill=color,width=3 if i in wall_ids[j] else 2)
        base.paste(im,(x,y+26))
    base.crop((0,0,1648,y+341)).save(D/'Comparison.png')


if __name__=='__main__':
    preview()
