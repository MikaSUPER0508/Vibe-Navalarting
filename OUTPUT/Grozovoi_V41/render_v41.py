from build_v41 import *
from render_v39 import meshes
from deliver_v38 import render
from PIL import Image, ImageDraw, ImageFont

PREVIEW=D/'Grozovoi_V41_Deck_Edge_Comparison.png'
FONT='C:/Windows/Fonts/msyh.ttc'


def scene(path,stock):
    _,_,parts=read(path)
    out=[]
    missing=set()
    for i,p in parts.items():
        code=p.get('id')
        if code not in ('0','701') and code not in stock:
            missing.add(code)
            continue
        v,f=B.world_mesh(p,stock)
        lo,hi=v.min(0),v.max(0)
        if hi[2]<23 or hi[1]<.4:
            continue
        paint=p.find('color').get('hex')
        out.append((v[f],lo,hi,[int(paint[k:k+2],16) for k in (0,2,4)]))
    return out,missing


def draw_panel(view,items):
    label,eye,center,span,lo,hi=view
    high,low=np.array(hi),np.array(lo)
    triangles=[]; colors=[]
    for t,a,b,rgb in items:
        if np.all((a<=high)&(b>=low)):
            t=t[np.all((t.min(1)<=high)&(t.max(1)>=low),axis=1)]
            triangles.extend(t)
            colors.extend([rgb]*len(t))
    size=(718,416)
    image=render((np.array(triangles),np.array(colors)),eye,np.array(center),span,(2*size[0],2*size[1]))
    return image.resize(size,Image.Resampling.LANCZOS)


def preview():
    stock=meshes()
    before,missing0=scene(BASE,stock)
    after,missing1=scene(MODEL,stock)
    views=[
        ('艏甲板及两舷勾边',(.76,1.40,.60),[0,4.98,56.8],[26.,14.],[-8,.4,38],[8,9,69]),
        ('艏尖与主甲板收口',(-.10,2.18,.60),[0,5.82,66.97],[7.3,4.7],[-4.2,3.6,62.8],[4.2,8,69]),
        ('左舷外板与艏缘接缝',(-1.24,.215,.70),[0,4.88,61.8],[15.,8.],[-6.9,.3,52.0],[6.9,8.5,69.0]),
    ]
    page=Image.new('RGB',(1465,1442),'#E3ECF1')
    pen=ImageDraw.Draw(page)
    pen.text((12,10),'雷暴 V41  艏甲板外缘贴合',font=ImageFont.truetype(FONT,26),fill='#254353')
    for j,view in enumerate(views):
        y=55+461*j
        for k,items in enumerate((before,after)):
            x=10+728*k
            prefix=('V40 用户红标','V41 修整后')[k]
            pen.text((x+4,y),prefix+'　'+view[0],font=ImageFont.truetype(FONT,18),fill='#254353')
            page.paste(draw_panel(view,items),(x,y+28))
    page.save(PREVIEW,optimize=True)
    write_json(D/'Preview.json',{'sha256':digest(MODEL),'image':PREVIEW.name,'image_sha256':digest(PREVIEW),
                                'native_ids_without_mesh':sorted(missing0|missing1,key=int)})


if __name__=='__main__':preview()
