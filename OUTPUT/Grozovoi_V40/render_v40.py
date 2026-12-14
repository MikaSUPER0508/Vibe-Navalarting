from build_v40 import *
from check_v40 import local_parts, section, surface_index
from deliver_v38 import render
from render_v39 import meshes
from PIL import Image, ImageDraw, ImageFont

IMAGE=D/'Grozovoi_V40_Masts_and_Access.png'
FLOOR_IMAGE=D/'Grozovoi_V40_Deck_Openings.png'
FONT='C:/Windows/Fonts/msyh.ttc'


def font(height):
    return ImageFont.truetype(FONT,height)


def scene(parts,stock):
    geo=local_parts(parts,stock)
    palette={}
    for i in geo:
        paint=parts[i].find('color').get('hex')
        palette[i]=[int(paint[j:j+2],16) for j in (0,2,4)]
    return geo,surface_index(geo),palette


def draw_view(canvas,origin,view,current,size):
    camera,center,span,lo,hi=view
    geo,bb,palette=current
    use=[]; cols=[]
    for i,(a,b) in bb.items():
        if np.all((a<=hi)&(b>=lo)):
            t=geo[i]
            t=t[np.all((t.max(1)>=lo)&(t.min(1)<=hi),axis=1)]
            use.extend(t); cols.extend([palette[i]]*len(t))
    canvas.paste(render((np.array(use),np.array(cols)),camera,np.array(center),span,size),origin)


def deck_diagrams(cards,before,after):
    img=Image.new('RGB',(1320,1045),'#E3ECF1')
    draw=ImageDraw.Draw(img)
    draw.text((14,10),'雷暴 V40  梯口 · 甲板剖面',font=font(26),fill='#1D3546')
    draw.text((14,48),'每组左侧为 V39，右侧为 V40。浅色区域为切空位置，青色为穿行的梯段。舰艏朝上。',font=font(16),fill='#29485D')
    for k,((label,h),x,y) in enumerate(zip(cards,[12,338,664,990,12,338,664],[94,94,94,94,557,557,557])):
        y0=h['y_max']-.007
        x0,z0,x1,z1=h['xz_bounds']
        cx,cz=(x0+x1)/2,(z0+z1)/2
        draw.text((x+4,y-12),label,font=font(17),fill='#244A60')
        for stage,(geo,bb,col) in enumerate((before,after)):
            left=x+155*stage
            top=y+21
            draw.rectangle((left,top,left+150,top+310),fill='#E9F2F7')
            s=133
            def screen(a,b):
                return left+75+(a-cx)*s,top+155-(b-cz)*s
            clip=rectangle(cx-.56,cz-1.15,cx+.56,cz+1.15)
            for cat in (False,True):
                for i,(lo,hi) in bb.items():
                    ladder=i in (16054,16055,16056,16057,16058,16059,16060,16061,16062,16063,16064,16220)
                    if ladder!=cat or not (lo[1]<y0<hi[1] and hi[0]>cx-.56 and lo[0]<cx+.56 and hi[2]>cz-1.15 and lo[2]<cz+1.15):
                        continue
                    if not ladder and hi[1]-lo[1]>.32:
                        continue
                    if ladder:
                        for t in geo[i]:
                            crossings=[]
                            for a,b in zip(t,np.roll(t,-1,axis=0)):
                                if (a[1]-y0)*(b[1]-y0)<0:
                                    crossings.append((a+(b-a)*((y0-a[1])/(b[1]-a[1])))[[0,2]])
                            if len(crossings)==2:
                                draw.line([screen(*point) for point in crossings],fill='#307F89',width=2)
                    else:
                        poly=section(geo[i],y0).intersection(clip)
                        for q in get_parts(poly):
                            if q.geom_type=='Polygon' and not q.is_empty:
                                draw.polygon([screen(a,b) for a,b in q.exterior.coords],fill='#7F493F')
            corners=[screen(x0,z1),screen(x1,z0)]
            draw.rectangle((*corners[0],*corners[1]),outline='#177785',width=1)
            draw.text((left+15,top+317),('V39','V40')[stage],font=font(16),fill='#29485D')
        draw.text((x+4,y+369),f"{(x1-x0)*1000:.0f} × {(z1-z0)*1000:.0f} mm",font=font(16),fill='#29485D')
    img.save(FLOOR_IMAGE,optimize=True)


def preview():
    _,_,old=read(BASE); _,_,new=read(MODEL)
    stock=meshes()
    before,after=scene(old,stock),scene(new,stock)
    report=json.loads((D/'Build.json').read_text('utf8'))
    page=Image.new('RGB',(1518,1770),'#E3ECF1')
    draw=ImageDraw.Draw(page)
    draw.text((14,8),'雷暴 V40  桅杆、天线与梯道',font=font(27),fill='#1D3546')
    views=[
        ('前桅与舰桥梯道',((1.64,.62,-.81),[0,16.20,14.42],[14.5,20.8],[-6.8,5.1,4.3],[6.8,27.5,25])),
        ('后桅、梯道与桅间天线',((1.12,.61,-.33),[0,13.50,-17.4],[14.8,17.7],[-6,4.3,-27.7],[6,22,-9])),
        ('前桅顶平台梯口',((.69,1.30,-1.15),[0,23.56,13.14],[5.7,4.30],[-1.9,20.9,10.02],[1.9,26.3,17.0])),
        ('后桅顶平台梯口',((.82,1.35,.92),[0,17.88,-20.08],[5.8,4.05],[-1.5,15.3,-23.3],[1.5,19.8,-17.5])),
        ('前后天线走向',((1.60,.55,-.17),[0,14.1,-5.06],[50.2,31.9],[-8,3.4,-30],[8,27,20])),
        ('鞭状天线的座板与斜撑',((1.1,.70,-.41),[2.58,10.80,-26.41],[8.2,7.3],[.4,6.7,-30],[4.7,15.6,-23.5])),
    ]
    for j,(title,view) in enumerate(views):
        x=10+752*(j%2); y=53+568*(j//2)
        draw.text((x+4,y),title,font=font(18),fill='#29485D')
        draw_view(page,(x,y+27),view,after,(743,520))
    page.save(IMAGE,optimize=True)
    labels=['舰桥 8.336 m','舰桥 10.546 m','舰桥 15.792 m','前桅 22.019 m','前桅顶 24.134 m','后桅 15.287 m','后桅顶 18.515 m']
    deck_diagrams(list(zip(labels,report['deck_openings'])),before,after)
    rec={'sha256':digest(MODEL),'images':{p.name:digest(p) for p in (IMAGE,FLOOR_IMAGE)},
         'mesh_codes_without_preview':sorted(set(p.get('id') for p in new.values())-stock.keys()-{'0','701'})}
    write_json(D/'Preview.json',rec)


if __name__=='__main__':
    preview()
