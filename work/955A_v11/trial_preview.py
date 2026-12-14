from PIL import Image,ImageDraw,ImageFont
import numpy as np

from test_1669 import HERE,OUT,FROM,TO,section


COLORS=['#99acbb','#f0ae6c','#5bddc7']
FONT='C:/Windows/Fonts/msyh.ttc'


def render():
    p=np.load(HERE/'Trial1669Preview.npz')
    image=Image.new('RGB',(1600,710),'#111b24')
    d=ImageDraw.Draw(image)
    title=ImageFont.truetype(FONT,31)
    label=ImageFont.truetype(FONT,23)
    compact=ImageFont.truetype(FONT,19)
    d.text((42,23),'955A · 1669 主艇壳试验',font=title,fill='#f1f2ef')
    for k,name in enumerate(('原 VMF 壳体','潜航版 OBJ','1669 试验壳')):
        x=890+k*205
        d.line((x,45,x+27,45),fill=COLORS[k],width=3)
        d.text((x+38,30),name,font=compact,fill='#f1f2ef')
    d.text((42,83),'正俯视轮廓',font=label,fill='#f1f2ef')
    def top(z,x):
        return (800+z*8.15,232-x*16)
    d.rectangle((*top(FROM,7.1),*top(TO,-7.1)),fill='#17313b')
    d.line((top(-84,0),top(85,0)),fill='#405766',width=1)
    for z in (FROM,0,TO):
        d.line((top(z,-7.1),top(z,7.1)),fill='#405766')
        d.text(top(z,-7.7),str(round(z)),font=compact,anchor='mt',fill='#a9bbc5')
    for n,name in enumerate(('old','source','new')):
        t=p[name]
        lo=t[:,:,2].min(1)
        hi=t[:,:,2].max(1)
        zs=np.linspace(lo.min()+.005,hi.max()-.005,750)
        bounds=[]
        for z in zs:
            cut=section(t[(lo<z)&(hi>=z)],2,z,[0,1])
            bounds.append(cut[:,:,0].max() if len(cut) else 0.)
        for sign in (-1,1):
            d.line([top(z,sign*x) for z,x in zip(zs,bounds)],fill=COLORS[n],width=2)
    for ix,z in enumerate((-35.,0.,29.)):
        x=326+ix*474
        y=528
        d.text((x,389),f'横截面  Z = {z:g} m',font=label,fill='#f1f2ef',anchor='mt')
        d.line((x-155,y,x+155,y),fill='#405766')
        d.line((x,y-83,x,y+127),fill='#405766')
        for k in range(3):
            row=p['cuts'][k,int(np.argmin(abs(p['z']-z)))]
            for sign in (-1,1):
                for a,b in zip(row,row[1:]):
                    if np.isfinite([a,b]).all():
                        d.line(((x+sign*a[0]*16,y-a[1]*13),(x+sign*b[0]*16,y-b[1]*13)),fill=COLORS[k],width=2)
    d.text((43,665),'阴影范围为替换区域。俯视图横向放大约 2 倍，以便辨认轮廓。',font=compact,fill='#a9bbc5')
    image.save(OUT/'955A_1669_Top_Comparison.png')


if __name__=='__main__':
    render()
