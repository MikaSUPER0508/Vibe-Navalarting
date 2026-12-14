from prototype import *
from preview import render, font
from PIL import Image,ImageDraw

ROOT_OUT=ROOT/'outputs/Petropavlovsk_Wind_Deflector_Native_Method.png'
BG='#ECF1F4'; INK='#20323E'; SECOND='#4D6675'; ORANGE='#A95510'; BLUE='#256480'

def overlay(label,pix,dest,origin,color=INK):
    d=ImageDraw.Draw(dest)
    d.text(origin,label,font=font(pix),fill=color)

def clip_x(tri):
    poly=[]
    for v,w in zip(tri,np.roll(tri,-1,axis=0)):
        if v[0]>=0:poly.append(v)
        if ((v[0]>0 and w[0]<0) or (v[0]<0 and w[0]>0)):
            poly.append(v+(w-v)*(-v[0]/(w[0]-v[0])))
    return [np.array([poly[0],poly[i],poly[i+1]]) for i in range(1,len(poly)-1)]

def rgb(hexcode):return tuple(int(hexcode[i:i+2],16) for i in (0,2,4))

def src_triangles():
    selected,c=[],[]
    limit=1e-6
    g,supports=support_groups()
    # Select the actual outer fold; the former source study's adjacent
    # inner-front lip does not share the four outer profile levels.
    outer=g[(g[:,:,2].min(1)>16.300)&(g[:,:,2].max(1)>16.33)]
    valid_levels=np.array(LEVELS)
    for t in outer:
        if np.max(np.min(abs(t[:,1,None]-valid_levels),axis=1))>limit:continue
        if np.min(abs(t[:,0])+0.70*t[:,2])<13.047:continue
        if np.min(np.minimum(abs(t[:,2]-18.747),abs(t[:,2]-18.7275)))<limit:
            pass
        elif np.min(abs(t[:,0])+0.70*t[:,2])<14.69 and t[:,2].min()<18.67:
            continue
        if (t[:,0].min()<-.01 and t[:,0].max()<=.01):continue
        for tri in clip_x(t):
            selected.append(tri);c.append(rgb(COLOR['deflector']))

    def profile_clip(t,wall_intercept,tol=.00035):
        # Exact aft cut follows the chosen OBJ corner ends, with little room
        # to admit ancillary equipment simply crossing the same bounding box.
        return ((t[:,:,2].min(1)>16.168)&(t[:,:,0].min(1)>=-2.994)&
                (t[:,:,0].max(1)<=3.393+tol))

    lo,hi=M.min(1),M.max(1)
    shelf=M[(lo[:,1]>SHELF_BOTTOM-1e-6)&(hi[:,1]<APERTURE+1e-6)&
            (lo[:,2]>16.198)&(hi[:,2]>18.31)&(hi[:,2]<18.748)]
    for t in shelf:
        if np.any(np.abs(t[:,0])>3.394):continue
        for tri in clip_x(t):
            selected.append(tri);c.append(rgb(COLOR['floor']))
    wall=M[(lo[:,1]>=APERTURE-1e-6)&(hi[:,1]<=LEVELS[-1]+1e-6)&
           (lo[:,2]>=16.200)&(hi[:,2]>17.5)&(hi[:,2]<18.448)&(np.abs(M[:,:,0]).max(1)<=3.094)]
    for t in wall:
        if (np.all(np.min(np.abs(t[:,1,None]-np.array([APERTURE,UPPER_WALL,LEVELS[-1]])),axis=1)<limit)
           and t[:,0].max()>.01):
            for tri in clip_x(t):
                selected.append(tri);c.append(rgb(COLOR['wall']))
    for rib,rows in source_ribs():
        selected.extend(rib)
        c.extend([rgb(COLOR['rib'])]*len(rib))
    return np.asarray(selected),np.asarray(c)

def proto_triangles():
    _,_,by,_=read_parts(FILE)
    trees=[];colors=[]
    for p in by.values():
        v,f=ng.mesh(p)
        trees.extend(v[f])
        colors.extend([rgb(p.find('color').get('hex'))]*len(f))
    return np.asarray(trees),np.asarray(colors)

def panel_image(mesh,col,view,scale):
    picture,idx=render(mesh,col,np.arange(len(mesh),dtype='int32')+1,(640,382),view,np.array([1.68,15.98,17.58]),scale)
    assert (idx>0).sum()>15000
    return picture

def box(d,xy,title,subtitle=None):
    a,b=xy[0],xy[1]
    d.rounded_rectangle(xy,radius=14,fill='#FFFFFF')
    d.text((a+21,b+12),title,font=font(23),fill=INK)
    if subtitle:d.text((a+22,b+45),subtitle,font=font(16),fill=SECOND)

def diagram(d,x,y):
    outer=[(3.393,16.3845),(3.342,16.4835),(3.342,16.584),(3.393,16.6845)]
    inner=[(3.372,16.3845),(3.321,16.4835),(3.321,16.584),(3.372,16.6845)]
    def pt(q):return x+(q[0]-3.32)*950,y+(16.6845-q[1])*340
    for i,col in enumerate(['#F7BD86','#FFCFA5','#F6AB66']):
        q=[pt(j) for j in [outer[i],outer[i+1],inner[i+1],inner[i]]]
        d.polygon(q,fill=col)
        d.line(q+[q[0]],fill=ORANGE,width=2)
        d.text((x+103,(q[0][1]+q[1][1])/2-10),['下斜段','中直段','上斜段'][i],font=font(15),fill=INK)
    d.text((x-6,y+114),'各段以同一条边接合',font=font(16),fill=SECOND)

def shared_section(d,x,y):
    def pt(z,xx):return x+(z-11.3)*29,y+(4.3-xx)*13
    z=[11.3,14.,17.5];w=[2.4,7.,8.55]
    a=[pt(z[0],-w[0]/2),pt(z[0],w[0]/2),pt(z[1],w[1]/2),pt(z[1],-w[1]/2)]
    b=[pt(z[1],-w[1]/2),pt(z[1],w[1]/2),pt(z[2],w[2]/2),pt(z[2],-w[2]/2)]
    d.polygon(a,fill='#D5E4EB',outline='#4D7285')
    d.polygon(b,fill='#B8D2DF',outline='#4D7285')
    d.line([pt(14,-3.5),pt(14,3.5)],fill='#B76824',width=3)
    d.text((x+208,y+25),'共用截面\\nZ 14 m，宽 7 m'.replace('\\n','\n'),font=font(16),fill=INK)
    d.text((x+1,y+114),'原存档实例 2538、2539',font=font(16),fill=SECOND)

def main():
    im=Image.new('RGB',(1340,850),BG)
    d=ImageDraw.Draw(im)
    overlay('舰桥防风板 · NavalArt 原生实现',32,im,(26,18))
    overlay('彼得罗巴甫洛夫斯克    原 OBJ ×15    右前转角验证样段',18,im,(28,64),SECOND)
    for x,title,subtitle,fn in [(20,'原 OBJ 几何','正前半段与右斜边，按原网格选段',src_triangles),
                                (680,'701 实体样段','按同一组轮廓点建模后，从 XML 回读',proto_triangles)]:
        box(d,(x,105,x+640,570),title,subtitle)
        t,c=fn()
        im.paste(panel_image(t,c,(.73,.63,1),192),(x,183))
    box(d,(20,592,440,821),'参考存档 · 共用截面')
    shared_section(d,48,655)
    box(d,(460,592,880,821),'外缘折板 · 三个实体')
    diagram(d,495,656)
    box(d,(900,592,1320,821),'样段检查')
    for j,(a,b) in enumerate([('36 个','闭合 701 零件'),('30 处','共用接合面'),('7 处','筋间探针贯通至下沿平台')]):
        yy=649+49*j
        overlay(a,24,im,(924,yy),BLUE)
        overlay(b,16,im,(1010,yy+5),INK)
    im.save(ROOT_OUT,optimize=True)

if __name__=='__main__':
    main()

