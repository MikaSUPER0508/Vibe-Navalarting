from build_v32 import *
from survey_v32 import BV
from weapons_v32 import SOURCE_KEYS
from hydro_v32 import report
from PIL import Image,ImageDraw,ImageFont
import review_v8 as W

def set_stock():
    S.STOCK.update({key[1:]:(STOCK[key],STOCK['f'+key[1:]]) for key in STOCK.files if key.startswith('v')})

def as_mesh(keys):
    chosen=[]
    colors=[]
    for key in keys:
        if key in BV.C:
            v=V.source(key)
        else:
            from build_v27 import mesh_obj
            v=mesh_obj(key)
        chosen.extend(v)
        color=[83,100,113] if not key.startswith(('rgm','rga','rgt')) else [65,75,85]
        colors.extend([color]*len(v))
    return np.array(chosen),np.array(colors)

def current(p):
    t,colors=[],[]
    for i,a in p.items():
        v,f=S.actual(a)
        color=W.B.preview.color(a.find('color').get('hex'))
        t.extend(v[f])
        colors.extend([color]*len(f))
    return np.array(t),np.array(colors)

def image(scene,eye,center,span,density,water=False):
    cam=W.view(eye,center,span)
    t,c=scene
    # Crop entire triangles against the view rectangle in projected space.
    u,w,_,box=cam
    a,b=t@u,t@w
    keep=(a.min(1)<box[1])&(a.max(1)>box[0])&(b.min(1)<box[3])&(b.max(1)>box[2])
    img,buf=W.raster((t[keep],c[keep]),cam,density)
    px=np.asarray(img).copy()
    px[~np.isfinite(buf)]=[191,205,213]
    img=Image.fromarray(px)
    if water:
        py=round((box[3]-.125)*density)
        pen=ImageDraw.Draw(img)
        for x in range(0,img.width,20):
            pen.line((x,py,x+13,py),fill='#D7D776',width=2)
        pen.text((12,py+7),'Y = +0.125 m',fill='#ECECC3',font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',16))
    return img

def row(label,data,view,wid):
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',19)
    imgs=[image(g,*view) for g in data]
    h=round(imgs[0].height*wid/imgs[0].width)
    out=Image.new('RGB',((wid+8)*len(data)-8,h+32),(22,31,42))
    pen=ImageDraw.Draw(out)
    for j,im in enumerate(imgs):
        x=j*(wid+8)
        out.paste(im.resize((wid,h),Image.Resampling.LANCZOS),(x,31))
        pen.text((x+6,5),('OBJ x15' if j==0 else 'V32')+' / '+label,font=font,fill='white')
    return out

def render():
    geo_report=json.loads((D/'Geometry.json').read_text('utf-8'))
    set_stock()
    _,after,_=R.read(MODEL)
    # Keep the main structural OBJ objects in the comparison, plus the
    # directly corresponding mounting geometry. Fine loose fittings are omitted.
    keys=[k for k in BV.C if len(BV.C[k])>20 and (k.startswith(('midfront','midback')) or k in ('bow0','bow34','stern0','stern41'))]
    keys += [r['source'] for r in geo_report['weapons']]
    ref=as_mesh(keys)
    saved=current(after)
    views=[
        ('Forward galleries and mounts', [.70,.65,.32],[0,10.,26.5],[17.,10.5],39),
        ('Midships AA and torpedo platforms',[-.80,.68,.13],[0,5.2,-8.4],[14,6.4],47),
        ('Aft platform and mast',[-.8,.64,-.28],[0,10.2,-31.],[17,10.0],39),
        ('Foremast platforms', [.73,.56,-.21],[0,20.0,15.4],[7.5,6.5],64)]
    rows=[row(name,(ref,saved),(eye,center,span,density),720) for name,eye,center,span,density in views]
    out=Image.new('RGB',(rows[0].width,sum(r.height+8 for r in rows)),(22,31,42))
    y=0
    for r in rows:
        out.paste(r,(0,y));y+=r.height+8
    name=D/'Grozovoi_V32_Platforms_and_Weapons.png'
    out.save(name,optimize=True)
    line=image(saved,[1,0,0],[0,9.75,0],[69.1,15.25],12,water=True)
    wp=D/'Grozovoi_V32_Waterline.png'
    line.save(wp,optimize=True)
    images=[name,wp]
    (D/'Preview.json').write_text(json.dumps({'model_sha256':S.digest(MODEL),
        'input_sha256':S.digest(BASE),'file':name.name,'image_sha256':S.digest(name),
        'views':[p.name for p in images],'files_sha256':{p.name:S.digest(p) for p in images}},
        indent=2),encoding='utf-8')
    print([str(p) for p in images],flush=True)

if __name__=='__main__':render()


