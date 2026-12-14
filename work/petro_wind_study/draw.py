from fit_cap import *
from profile import glom
from preview import render, font
from PIL import Image, ImageDraw

BUILD=ROOT/'outputs/Petropavlovsk_Wind_Deflector_OBJ_Study.png'
BG='#EDF2F5'
WHITE='#FFFFFF'
INK='#1B2D3A'
MUTED='#496171'
ORANGE='#C76111'
BLUE='#26647F'
GRAY='#879AA7'
RED='#A34A56'

def text(d,pos,s,size,color=INK,anchor=None):
    d.text(pos,s,font=font(size),fill=color,anchor=anchor)

def block(d,box,title,sub):
    d.rounded_rectangle(box,radius=16,fill=WHITE)
    x,y=box[:2]
    text(d,(x+24,y+16),title,25)
    text(d,(x+24,y+53),sub,17,MUTED)

def dash(d,a,b,color,w=2):
    v=np.array(b)-a
    length=np.linalg.norm(v)
    for i in np.arange(0,length,12):
        p=np.asarray(a)+i/length*v
        q=np.asarray(a)+min(i+6,length)/length*v
        d.line((tuple(p),tuple(q)),fill=color,width=w)

def source_triangles():
    strip,supports=support_groups()
    main=[]
    for t in strip:
        lo,hi=t.min(0),t.max(0)
        if min(abs(t[:,0]))>=3.318 or min(t[:,2])>=18.67 or (
            min(np.abs(t[:,0])+.70*t[:,2])>=14.68 and lo[2]>=16.28 and hi[2]<=18.7471
        ):
            main.append(t)
    main=np.array(main)
    assert len(main)>=80
    from study import M
    q=M[(M[:,:,1].min(1)>15.24)&(M[:,:,1].max(1)<17.22)]
    is_outer={tuple(sorted(map(tuple,t))) for t in main}
    is_rib={tuple(sorted(map(tuple,t))) for g in supports for t in g}
    cols=[]; owners=[]
    for t in q:
        key=tuple(sorted(map(tuple,t)))
        if key in is_outer:
            cols.append([239,152,67]);owners.append(1)
        elif key in is_rib:
            cols.append([88,179,216]);owners.append(2)
        else:
            cols.append([137,157,172]);owners.append(0)
    return q,np.array(cols),np.array(owners)

def overview():
    t,c,i=source_triangles()
    mask=clip(t,[-5,15.28,6.7],[5,17.22,19.1])
    image,owners=render(t[mask],c[mask],i[mask],(1460,320),
                        (.78,.255,.60),np.asarray([0,16.1,13.22]),92)
    assert (owners==1).sum()>3500 and (owners==2).sum()>300
    return image

def section_detail(d,x,y):
    # Side cut at an ordinary support, stbd +X.
    # Coordinates use x offset from the original exterior edge.
    scx,scy=731,198
    z=14.590
    def at(xx,yy):return (x+462+(xx-3.393)*scx,y+39+(Y1-yy)*scy)
    def draw_poly(arr,col,outline):
        d.polygon([at(*p) for p in arr],fill=col)
        d.line([at(*p) for p in arr+arr[:1]],fill=outline,width=2,joint='curve')
    # Source lower platform and recessed back wall.
    draw_poly([(2.9925,15.333),(3.393,15.333),(3.393,15.354),(2.9925,15.354)],'#DFE9EF',GRAY)
    d.line([at(2.9925,15.354),at(2.9925,16.5045),at(3.093,16.6845)],fill=GRAY,width=3,joint='curve')
    # Upper bracket geometry visible at the cut plane, plus the underlying vertical rib.
    seg=section(M,2,z).reshape(-1,2,3)
    q=seg[(seg[:,:,0].min(1)>=2.9909)&(seg[:,:,0].max(1)<=3.3721)&
          (seg[:,:,1].min(1)>=15.3539)&(seg[:,:,1].max(1)<=16.6636)]
    lines=glom(q[:,:,[0,1]])
    for line in lines:
        a,b=line
        if min(a[1],b[1])>=16.64 or (abs(a[0]-3.372)<.0001 and abs(b[0]-3.372)<.0001):
            d.line((at(*a),at(*b)),fill=BLUE,width=4)
    shell=[(3.372,Y0),(3.393,Y0),(3.342,16.4835),(3.342,16.584),
           (3.393,Y1),(3.372,Y1),(3.321,16.584),(3.321,16.4835)]
    draw_poly(shell,'#FFDAB4',ORANGE)
    # Existing hull outline, at this same station, from the saved 701 mesh.
    _,_,by,_=read_parts(BASE)
    v,f=ng.mesh(by[15623]); v=v[f]
    s=glom(section(v,2,z)[:,:,[0,1]])
    for a,b in s:
        dash(d,at(*a),at(*b),RED,2)
    dx=x+594
    for yy in (Y0,Y1):
        _,ay=at(3.393,yy)
        d.line((x+468,ay,dx+6,ay),fill='#BAC8D0',width=1)
    d.line((dx,at(0,Y0)[1],dx,at(0,Y1)[1]),fill=MUTED,width=2)
    text(d,(dx+12,at(0,(Y0+Y1)/2)[1]),'0.30 m',17,MUTED,anchor='lm')
    text(d,(x+66,y+28),'舷内',17,MUTED)
    text(d,(x+594,y+12),'舷外',17,MUTED)
    text(d,(x+192,y+18),'支撑筋顶  Y 16.6635',16,BLUE)
    text(d,(x+185,y+87),'原 OBJ 的空腔',18)
    text(d,(x+175,y+253),'下沿平台  Y 15.354',16,MUTED)
    text(d,(x+500,y+268),'V20 围板',17,RED)
    text(d,(x+193,y+129),'后侧挡壁',17,MUTED)
    text(d,(x+372,y+209),'外侧筋缘',16,BLUE)
    text(d,(x+483,y+103),'Y 16.3845',16,MUTED)

def plan(d,x,y):
    _,supports=support_groups()
    def at(a,b):return (x+40+49*(b-7.848),y+178-39*a)
    inner=[(-2.9925,7.848),(-2.9925,16.203),(-1.4775,18.3465),(1.4775,18.3465),(2.9925,16.203),(2.9925,7.848)]
    d.line([at(*p) for p in inner],fill=GRAY,width=2,joint='curve')
    for group in supports:
        q=group.reshape(-1,3);q=np.unique(q[np.isclose(q[:,1],16.6635)][:,[0,2]],axis=0)
        o=sorted(q,key=lambda p:abs(p[0])+.53*p[1])
        inner_end=(o[0]+o[1])/2
        outer_end=(o[2]+o[3])/2
        d.line((at(*inner_end),at(*outer_end)),fill=BLUE,width=3)
    d.line([at(*p) for p in PARAM],fill=ORANGE,width=4,joint='curve')
    for p in (PARAM[0],PARAM[-1]):
        xx,yy=at(*p)
        d.ellipse((xx-4,yy-4,xx+4,yy+4),fill=ORANGE)
    text(d,(x+225,y+23),'直舷段  8.48 m / 侧',17,MUTED,anchor='ma')
    text(d,(x+496,y+22),'斜段  2.95 m / 侧',16,MUTED,anchor='ma')
    text(d,(x+620,y+163),'正前段',17,MUTED,anchor='ma')
    text(d,(x+620,y+188),'3.40 m',17,MUTED,anchor='ma')
    text(d,(x+39,y+178),'艉端止于',16,MUTED,anchor='lm')
    text(d,(x+39,y+204),'Z 7.848',16,MUTED,anchor='lm')
    text(d,(x+320,y+177),'34 道常规筋位',21,BLUE,anchor='mm')
    text(d,(x+320,y+207),'直舷段筋距约 0.75 m',16,MUTED,anchor='mm')
    text(d,(x+520,y+312),'舰艏 →',17,MUTED,anchor='ma')

def main():
    im=Image.new('RGB',(1520,1016),BG)
    d=ImageDraw.Draw(im)
    text(d,(30,18),'彼得罗巴甫洛夫斯克 · 舰桥防风板',32)
    text(d,(31,63),'原始 OBJ ×15 与 V20 顶口比对 · 尺寸单位为模型中的米',18,MUTED)
    block(d,(30,104,1490,505),'原 OBJ 几何','橙色为外缘折板，蓝色为上部支撑筋')
    im.paste(overview(),(30,185))
    block(d,(30,527,770,970),'右舷实测截面','过直舷第 9 道常规筋位，Z = 14.590；水平比例放大')
    block(d,(790,527,1490,970),'外缘折板与筋位俯视','源模型为正前段、两段斜边和两段直舷边')
    section_detail(d,43,612)
    plan(d,807,590)
    text(d,(54,937),'V20 顶口 Y 16.3755，源折板底口 Y 16.3845',17,MUTED)
    text(d,(811,937),'两侧艉端设收口，和外侧圆弧围板分开',17,MUTED)
    text(d,(32,983),'原 OBJ 网格组 HP_MidBack_2  ·  V20 对照件 16、15623–15626',16,MUTED)
    im.save(BUILD,optimize=True)

if __name__=='__main__':
    main()


