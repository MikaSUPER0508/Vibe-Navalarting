from build_v2 import *
from PIL import Image,ImageDraw,ImageFont

def get(path, decolor=False):
    s=ET.parse(path).find('ship')
    tri=[]
    col=[]
    tags=[]
    groups={int(i):g.get('name') for g in s.findall('./partGroups/group') for i in g.get('ids').split(',')}
    for p in s.findall('part'):
        if p.get('id')=='1669':
            payload=json.loads(p.findtext('./advancedHullDesign/payload'))
            shape=payload['shape'];scale=np.array([shape['axisScale'][a] for a in 'xyz'])
            rings=np.array([[np.array([q['modelPosition'][a] for a in 'xyz'])*scale
                             for q in ring['points']] for ring in shape['rings']])
            rings+=np.array([float(p.find('position').get(a)) for a in 'xyz'])
            faces=[]
            for ri in range(len(rings)-1):
                for ci in range(rings.shape[1]):
                    cj=(ci+1)%rings.shape[1]
                    faces.extend([[ri*rings.shape[1]+ci,(ri+1)*rings.shape[1]+ci,
                                   (ri+1)*rings.shape[1]+cj],
                                  [ri*rings.shape[1]+ci,(ri+1)*rings.shape[1]+cj,
                                   ri*rings.shape[1]+cj]])
            v,f=rings.reshape(-1,3),np.asarray(faces)
        else:
            v,f=N.mesh(p)
        tri.extend(v[f])
        c=p.find('color').get('hex')
        if decolor and c in MARK:
            c=HULL
        col.extend([preview.color(c)]*len(f))
        tags.extend([groups[int(p.get('instanceId'))]]*len(f))
    return np.array(tri),np.array(col),np.array(tags)

def angle(v):
    d=unit(np.array(v))
    u=unit(np.cross([0,1,0],d))
    return u,np.cross(d,u),d

def layout():
    before=get(INPUT,True)
    after=get(MODEL)
    _,src,col=preview.source_mesh()
    side = ([0,0,-1],[0,1,0],[1,0,0])
    views=[
        ('Hull profile',side,(-69,68,-5.8,7.4),10),
        ('Stern fairing, shafts and rudder',angle([.88,-.34,-.36]),(22,65,-1,14),27),
        ('Bow plating and raked stem',angle([.73,.37,.61]),(-56,-30,-21,-5),39),
        ('Starboard anchor and recess',side,(-64.8,-57.7,2.63,5.90),110),
        ('Upper screen and deck edge',side,(-25.5,-14.3,3.25,6.95),75)
    ]
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',18)
    little=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',14)
    ims=[]
    for k,(title,(u,w,d),lim,scale) in enumerate(views):
        seq=[(src,col),before[:2],after[:2]]
        ps=[preview.raster(t,c,u,w,lim,scale,d) for t,c in seq]
        if k==0:
            a=Image.new('RGB',(ps[0][0].width,sum(im.height+30 for im,_ in ps)+34),(23,30,41))
            draw=ImageDraw.Draw(a)
            draw.text((7,3),title,fill='white',font=font)
            y=28
            for (im,_),label in zip(ps,['Original OBJ','Marked save','Grozovoi V2']):
                draw.text((7,y),label,fill='white',font=little)
                a.paste(im,(0,y+21));y+=im.height+30
        else:
            w0,h=ps[0][0].size
            a=Image.new('RGB',(3*w0+14,h+55),(23,30,41))
            draw=ImageDraw.Draw(a)
            draw.text((7,3),title,fill='white',font=font)
            for i,((im,_),label) in enumerate(zip(ps,['Original OBJ','Marked save','Grozovoi V2'])):
                draw.text((i*(w0+7)+7,30),label,fill='white',font=little)
                a.paste(im,(i*(w0+7),50))
        ims.append(a)
        d0,d1,d2=[p[1] for p in ps]
        print(title,preview.stats(d0,d1),preview.stats(d0,d2))
    canvas=Image.new('RGB',(max(im.width for im in ims)+20,sum(im.height+12 for im in ims)+8),(23,30,41))
    y=6
    for im in ims:
        canvas.paste(im,((canvas.width-im.width)//2,y));y+=im.height+12
    if canvas.width>2200:
        canvas.thumbnail((2200,3000),Image.Resampling.LANCZOS)
    canvas.save(OUT/'Grozovoi_V2_Comparison.png')

def anchor_detail():
    _,source,source_colors=preview.source_mesh()
    before=get(INPUT,True)
    after=get(MODEL)
    axis=([0,0,-1],[0,1,0],[1,0,0])
    limits=(-62.45,-59.70,3.10,5.35)
    views=[source,before[0],after[0]]
    colors=[source_colors,before[1],after[1]]
    rendered=[preview.raster(t,c,*axis[:2],limits,250,axis[2])[0] for t,c in zip(views,colors)]
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',16)
    pad=8
    canvas=Image.new('RGB',(sum(im.width for im in rendered)+pad*2,rendered[0].height+34),(23,30,41))
    draw=ImageDraw.Draw(canvas)
    for i,(im,label) in enumerate(zip(rendered,['OBJ x15','Marked save','Grozovoi V2'])):
        x=i*(im.width+pad)
        draw.text((x+4,2),label,fill='white',font=font)
        canvas.paste(im,(x,30))
    canvas.save(OUT/'Grozovoi_V2_Anchor_Detail.png')
    
def verify_native():
    sr=ET.parse(MODEL).find('ship')
    parts={int(p.get('instanceId')):p for p in sr.findall('part')}
    ids=[int(i) for g in sr.findall('./partGroups/group') for i in g.get('ids').split(',')]
    assert sorted(ids)==sorted(parts) and len(ids)==len(sr.findall('part'))
    bad=[]
    folds=[]
    volume=[]
    d=[]
    ns=[]
    for i,p in parts.items():
        if p.get('id')=='1669':
            payload=json.loads(p.findtext('./advancedHullDesign/payload'))
            shape=payload['shape']
            assert len(shape['rings'])==8 and len(shape['columns'])==32
            assert all(len(r['points'])==32 for r in shape['rings'])
            assert np.isfinite(np.array([[q['modelPosition'][a] for a in 'xyz']
                                         for r in shape['rings'] for q in r['points']])).all()
            continue
        assert p.find('color').get('hex') not in MARK
        v,f=N.mesh(p)
        vol=N.volume(v,f)
        if vol<=1e-9:bad.append((i,vol))
        volume.append(vol)
        if p.get('id')=='701':
            delta=v[:4,2].mean()-v[4:,2].mean()
            n=normal(v[f[:2]]).sum(0)[2]
            d.append(delta);ns.append(n)
            if delta<=0 or n<=0:bad.append((i,delta,n))
            j=jacobian_min(v[:4],v[4:])
            if j<-1e-8:folds.append((i,j))
    print('parts',len(parts),'total incl. upper',len(parts)+443,'bad',bad,'folds',folds)
    print('minimum',min(volume),min(d),min(ns))
    assert not bad and not folds
    return dict(parts=len(parts),types=Counter(p.get('id') for p in parts.values()),groups=len(sr.findall('./partGroups/group')),
                original_parts=len([i for i in parts if i<=1548]), min_abcd_distance_m=min(d),min_abcd_forward_normal=min(ns),
                min_native_piece_volume_m3=min(volume), game_runtime_test=False)

if __name__=='__main__':
    print(verify_native())
    layout()
    anchor_detail()

