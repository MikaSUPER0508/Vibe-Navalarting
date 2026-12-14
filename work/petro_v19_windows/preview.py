# -*- coding: utf-8 -*-
from build import OUT, PARTS
from probe import *
from study import M, T, names, section
from wind import wind_selection
from PIL import Image, ImageDraw, ImageFont

D = Path(__file__).resolve().parent
FONT = Path('C:/Windows/Fonts/msyh.ttc')
W = 1370
ACCENT = (251,181,84)
INK = (31,47,60)

def font(s):
    return ImageFont.truetype(str(FONT),s)

def norm(x):
    return x/np.linalg.norm(x)

def render(tris,colors,owner,size,view,center,scale):
    camera=norm(np.array(view,float))
    horizontal=norm(np.cross([0,1.,0],camera))
    up=np.cross(camera,horizontal)
    w,h=size
    q=(tris-center)@np.stack((horizontal,-up,camera)).T
    q[:,:,:2]=q[:,:,:2]*scale+[w/2,h/2]
    normals=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
    normals/=np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-15)
    light=norm(np.array([-.1,.8,.57]))
    shade=.64+.25*np.abs(normals@light)+.11*np.abs(normals@camera)
    colors=np.minimum(np.asarray(colors)*shade[:,None],255).astype(np.uint8)
    canvas=np.full((h,w,3),[46,62,74],dtype=np.uint8)
    zbuf=np.full((h,w),-1e9)
    buf=np.zeros((h,w),dtype=np.int32)
    for poly,col,key in zip(q,colors,owner):
        low=np.maximum(np.floor(poly[:,:2].min(0)).astype(int),0)
        high=np.minimum(np.ceil(poly[:,:2].max(0)).astype(int)+1,[w,h])
        x0,y0=low
        x1,y1=high
        if x1<=x0 or y1<=y0:
            continue
        a,b,c=poly
        x,y=np.meshgrid(np.arange(x0,x1)+.5,np.arange(y0,y1)+.5)
        det=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(det)<1e-10:continue
        ma=((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1]))/det
        mb=((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1]))/det
        mc=1-ma-mb
        z=ma*a[2]+mb*b[2]+mc*c[2]
        block=zbuf[y0:y1,x0:x1]
        update=(ma>=-1e-8)&(mb>=-1e-8)&(mc>=-1e-8)&(z>block)
        block[update]=z[update]
        canvas[y0:y1,x0:x1][update]=col
        buf[y0:y1,x0:x1][update]=key
    return Image.fromarray(canvas),buf

def native(path,view,center,size):
    _,_,by,_=read_parts(path)
    tt=[]; cc=[]; ids=[]
    for i,p in by.items():
        if p.get('id') not in ('701','0') or max(abs(vec(p)[0])-8,10-vec(p)[1],vec(p)[1]-20,9-vec(p)[2],vec(p)[2]-27)>0:
            continue
        v,f=ng.mesh(p)
        if not clip(v[None,:,:],[-7,11,9],[7,19,24])[0]:continue
        col=p.find('color').get('hex')
        rgb=[int(col[j:j+2],16) for j in (0,2,4)]
        tt.extend(v[f])
        cc.extend([rgb]*len(f))
        ids.extend([i]*len(f))
    return render(np.array(tt),np.array(cc),np.array(ids),size,view,center,180)

def wind_source():
    mask=clip(T,[-5,13,6],[5,19,21])
    t=T[mask];src=names[mask]
    highlight=(src=='HP_MidBack_2')&wind_selection(t)
    rgb=np.where(highlight[:,None],ACCENT,(160,175,184))
    return render(t,rgb,highlight.astype(int),(745,340),(.70,.32,.85),[1.0,15.75,16.8],112)[0]

def draw_section(d,x,y):
    # Coordinates in metres at OBJ X=0.431; view is transverse to the front run.
    q=section(M,0,.431)
    q=q[(q[:,:,2].min(1)>18.64)&(q[:,:,1].min(1)>16.383)&(q[:,:,1].max(1)<16.686)]
    def pos(z,height):
        return x+(z-18.60)*630,y+(16.70-height)*720
    x1,yy=pos(18.82734-.08034,16.3845)
    x0,_=pos(18.72734-.08034,16.3845)
    d.rounded_rectangle([x0,yy,x1,yy+44],radius=1,fill=(150,173,181),outline=(77,113,129),width=2)
    for a,b in q:
        d.line([pos(a[2],a[1]),pos(b[2],b[1])],fill=(171,104,21),width=3)
    htop=pos(18.747,16.6845)[1]
    d.line([(x1+25,htop),(x1+25,yy)],fill=INK,width=2)
    for at in [htop,yy]:
        d.line([(x1+17,at),(x1+33,at)],fill=INK,width=2)
    d.text((x1+41,(htop+yy)/2-13),'0.30 m',font=font(19),fill=INK)
    d.text((x1+138,htop+12),'上折边',font=font(18),fill=INK)
    d.text((x1+138,htop+102),'中段内收约 0.05 m',font=font(18),fill=INK)
    d.text((x1+138,htop+190),'下折边',font=font(18),fill=INK)
    d.text((x1+138,yy+17),'与现有围板顶口对齐',font=font(18),fill=INK)
    d.text((x-1,htop+31),'内',font=font(15),fill=INK)
    d.text((x1+48,htop+31),'外',font=font(15),fill=INK)

def label(d, x,y,text):
    box=d.textbbox((0,0),text,font=font(20))
    d.rounded_rectangle([x-9,y-3,x+box[2]+10,y+30],radius=7,fill=(29,43,55))
    d.text((x,y),text,font=font(20),fill=(244,247,250))

def main():
    p=Image.new('RGB',(W,1098),(235,241,244))
    d=ImageDraw.Draw(p)
    d.text((30,22),'彼得罗巴甫洛夫斯克 · 舰桥窗户与防风板',font=font(32),fill=INK)
    d.text((32,65),'V19 存档几何对照 / 原 OBJ ×15',font=font(19),fill=(74,96,110))
    view=(.82,.065,.50)
    center=np.array([1.08,14.84,16.5])
    for j,(path,text) in enumerate(((NA,'修改前'),(OUT,'修改后'))):
        pic,ids=native(path,view,center,(1306,283))
        y=107+j*300
        p.paste(pic,(32,y))
        label(d,51,y+15,text)
        if j:
            for keys,label_text in [([17591,17593,17595],'斜侧面 · 3 扇'),([17597,17599],'直侧面 · 2 扇')]:
                pix=np.where(np.isin(ids,keys))
                assert all(np.sum(ids==k)>300 for k in keys)
                col=int(np.mean(pix[1]))+32
                bot=int(max(pix[0]))+y
                end=y+235
                d.line([(col,bot+5),(col,end-5)],fill=ACCENT,width=2)
                label(d,col-57,end,label_text)
    d.text((32,712),'原 OBJ 防风板',font=font(24),fill=INK)
    p.paste(wind_source(),(32,746))
    d.text((803,712),'正前段截面与围板接合位置',font=font(24),fill=INK)
    draw_section(d,828,769)
    p.save(ROOT/'outputs/Petropavlovsk_V19_Bridge_Comparison.png',optimize=True)

if __name__=='__main__':
    main()
