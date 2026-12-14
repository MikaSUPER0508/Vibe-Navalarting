from build_v8 import *
from PIL import Image,ImageDraw,ImageFont

VIEWS=[
    ('Hull profile',[1,.10,.06],[0,0,0],[69,7.2],12),
    ('Raked bow and foredeck sheer',[1,.38,.60],[0,2.2,60],[10.9,5.3],38),
    ('Starboard anchor seating',[1,.30,.36],[1.6,4.24,61.0],[2.85,1.72],121),
    ('Port anchor seating',[-1,.30,.36],[-1.6,4.24,61.0],[2.85,1.72],121),
    ('Stern, shaft exit and skeg',[1,-.39,-.63],[0,-.3,-56.4],[13.1,3.6],42),
    ('Stern transom and strut',[1,-.41,-.94],[0,1,-62.1],[8.4,3.5],59),
    ('Upper screen and deck edge',[1,.29,.12],[6.3,4.5,20],[6.5,2.25],66)
]

def view(eye,center,half):
    d=B.unit(np.asarray(eye))
    u=B.unit(np.cross([0,1,0],d))
    w=np.cross(d,u)
    a,b=half
    center=np.array(center)
    x,y=center@u,center@w
    return u,w,d,(x-a,x+a,y-b,y+b)

def scene(path, only=None):
    s=ET.parse(path).getroot().find('ship')
    groupby={i:g for g,ids in group_ids(s).items() for i in ids}
    tri=[]
    colors=[]
    for part in s.findall('part'):
        if only and groupby[int(part.get('instanceId'))] not in only:continue
        v,f=actual(part)
        tri.extend(v[f])
        colors.extend([B.preview.color(part.find('color').get('hex'))]*len(f))
    return np.array(tri),np.array(colors)

def raster(scene, cam, pixels):
    u,w,d,bounds=cam
    return B.preview.raster(*scene,u,w,bounds,pixels,d)

def preview():
    _,source,sc=B.preview.source_mesh()
    scenes=[(source,sc),scene(INPUT),scene(MODEL)]
    output=[]
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',17)
    for i,(name,eye,center,span,px) in enumerate(VIEWS):
        cam=view(eye,center,span)
        ps=[raster(x,cam,px) for x in scenes]
        if i==0:
            w,h=ps[0][0].size
            a=Image.new('RGB',(w,(h+30)*3),(23,30,41))
            d=ImageDraw.Draw(a)
            for k,((im,_),tag) in enumerate(zip(ps,['OBJ ×15','V4','V8'])):
                d.text((9,k*(h+30)+4),name+' / '+tag,fill='white',font=font)
                a.paste(im,(0,k*(h+30)+25))
        else:
            w,h=ps[0][0].size
            a=Image.new('RGB',(w*3+12,h+32),(23,30,41))
            d=ImageDraw.Draw(a)
            for k,((im,_),tag) in enumerate(zip(ps,['OBJ ×15','V4','V8'])):
                x=k*(w+6)
                d.text((x+8,4),name+' / '+tag,fill='white',font=font)
                a.paste(im,(x,26))
        output.append(a)
        print(name,'V4',B.preview.stats(ps[0][1],ps[1][1]),'V8',B.preview.stats(ps[0][1],ps[2][1]),flush=True)
    width=max(a.width for a in output)+12
    img=Image.new('RGB',(width,sum(a.height+7 for a in output)+9),(23,30,41))
    height=4
    for sub in output:
        img.paste(sub,((width-sub.width)//2,height))
        height+=sub.height+7
    img.save(OUT/'Grozovoi_V8_Comparison.png')

def anchor_qa():
    stocksrc=np.concatenate([tris_for(BOW_CROWN),tris_for(BOW_SHANK)])
    base=scene(INPUT,{'Bow Anchors'})
    new=scene(MODEL,{'Bow Anchors'})
    q=[]
    for sign in (-1,1):
        src=stocksrc*[sign,1,1]
        col=np.repeat(np.array([[54,62,70]]),len(src),axis=0)
        for eye in ([sign,.1,.1],[sign,.54,.38],[sign,-.46,-.27]):
            cam=view(eye,[sign*1.55,4.25,61.0],[2.38,1.9])
            masks=[np.isfinite(raster(t,cam,88)[1]) for t in [(src,col),base,new]]
            a,b,c=masks
            ratio=lambda s:float((a&s).sum()/(a|s).sum())
            q.append({'side':sign,'eye':eye,'V4_iou':ratio(b),'V8_iou':ratio(c)})
    return q

if __name__=='__main__':
    preview()
    print(anchor_qa())

