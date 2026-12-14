import json
import os
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED

from build_v38 import B, BASE, D, MODEL, N, SOURCE, digest, np, read, write_json
from PIL import Image, ImageDraw, ImageFont

PREVIEW = D/'Grozovoi_V38_Aft_Deck_Seams.png'
FONT = 'C:/Windows/Fonts/msyh.ttc'


def view_parts(parts):
    geometry, colors = [], []
    for part in parts.values():
        kind = part.get('id')
        if kind in ('0','701'):
            v,f = N.mesh(part)
        elif kind in B.PREFABS:
            v,f = B.world_mesh(part, B.PREFABS)
        else:
            continue
        lo, hi = v.min(0), v.max(0)
        if lo[2]>-57.4 or hi[2]<-68.6 or hi[1]<2.5 or lo[1]>5.0:
            continue
        paint = part.find('color').get('hex')
        color = np.array([int(paint[k:k+2],16) for k in (0,2,4)])
        geometry.extend(v[f])
        colors.extend([color]*len(f))
    return np.array(geometry),np.array(colors)


def render(scene, eye, center, span, resolution):
    direction = np.array(eye)/np.linalg.norm(eye)
    right = np.cross([0.,1.,0.],direction)
    right /= np.linalg.norm(right)
    up = np.cross(direction,right)
    vertices, colors = scene
    q = vertices-center
    width,height = resolution
    px = (q@right/span[0]+.5)*width
    py = (.5-q@up/span[1])*height
    depths = q@direction
    screen = np.stack([px,py],axis=-1)
    norm = np.cross(vertices[:,1]-vertices[:,0],vertices[:,2]-vertices[:,0])
    scale = np.linalg.norm(norm,axis=1)
    light = np.array([-.45,.80,-.39])
    intensity = .56+.42*np.abs(norm@light)/np.maximum(scale,1e-10)
    pic = np.broadcast_to(np.array([222,233,238],dtype=np.uint8),(height,width,3)).copy()
    zmap = np.full((height,width),-np.inf)
    for idx,t in enumerate(screen):
        a,b = np.maximum(0,np.floor(t.min(0))).astype(int)
        c,d = np.minimum([width,height],np.ceil(t.max(0))+1).astype(int)
        if c<=a or d<=b:
            continue
        x,y = np.meshgrid(np.arange(a,c)+.5,np.arange(b,d)+.5)
        u,v = t[1]-t[0], t[2]-t[0]
        det = u[0]*v[1]-u[1]*v[0]
        if abs(det)<1e-10:
            continue
        e,g = x-t[0,0],y-t[0,1]
        w1,w2 = (e*v[1]-g*v[0])/det, (u[0]*g-u[1]*e)/det
        contact = (w1>=-1e-8)&(w2>=-1e-8)&(w1+w2<=1+1e-8)
        m = depths[idx]
        zz = m[0]+w1*(m[1]-m[0])+w2*(m[2]-m[0])
        region = zmap[b:d,a:c]
        paint = contact & (zz>region)
        region[paint] = zz[paint]
        pic[b:d,a:c][paint] = np.clip(colors[idx]*intensity[idx]+21,0,255)
    return Image.fromarray(pic)


def preview():
    _,_,before = read(BASE)
    _,_,after = read(MODEL)
    scenes = (view_parts(before),view_parts(after))
    size = (740,372)
    views = [('艉甲板与两侧勾边',(.45,1.65,-1.23),[0.,3.2,-62.9],(12.1,6.08)),
             ('艉尖中线接缝',(.09,2.3,-.61),[0.,3.55,-66.70],(5.3,2.66))]
    page = Image.new('RGB',(1510,875),'#E6EDF2')
    pen = ImageDraw.Draw(page)
    pen.text((10,10),'雷暴 V38  艉甲板与船尾外缘',font=ImageFont.truetype(FONT,26),fill='#173547')
    for row,(label,eye,center,span) in enumerate(views):
        y = 55+405*row
        for c,scene in enumerate(scenes):
            x=10+c*750
            title = ('V37 红标' if c==0 else 'V38 修复')+'　'+label
            pen.text((x,y),title,font=ImageFont.truetype(FONT,17),fill='#173547')
            page.paste(render(scene,eye,np.array(center),span,size),(x,y+24))
    page.save(PREVIEW,optimize=True)


def deliver():
    check = D/'Verification.json'
    audit = json.loads(check.read_text('utf-8'))
    assert digest(SOURCE)==digest(BASE)==audit['input_sha256']
    assert digest(MODEL)==audit['sha256']
    preview()
    target = SOURCE.with_name(MODEL.name)
    if not target.exists():
        with NamedTemporaryFile(dir=target.parent,prefix='.Grozovoi_V38_',suffix='.tmp',delete=False) as f:
            tmp = target.parent/f.name
            f.write(MODEL.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        try:
            assert digest(SOURCE)==audit['input_sha256'] and digest(tmp)==audit['sha256']
            tmp.rename(target)
        finally:
            tmp.unlink(missing_ok=True)
    assert target.read_bytes()==MODEL.read_bytes()
    installation = D/'Installation.json'
    write_json(installation,{'target':str(target),'input':str(SOURCE),'sha256':audit['sha256'],
                             'input_sha256':audit['input_sha256'],'game_load_checked':False})
    files = [MODEL,BASE,PREVIEW,check,installation,D/'build_v38.py',D/'deliver_v38.py']
    manifest = D/'Manifest.json'
    write_json(manifest,{'model_sha256':audit['sha256'],'sha256_by_file':{p.name:digest(p) for p in files}})
    archive = D/'Grozovoi_V38_Delivery.zip'
    with ZipFile(archive,'w',compression=ZIP_DEFLATED,compresslevel=8) as package:
        for p in (*files,manifest):
            package.write(p,p.name)
    with ZipFile(archive) as package:
        assert package.testzip() is None
        assert all(p.read_bytes()==package.read(p.name) for p in (*files,manifest))
    print(target,audit['sha256'],digest(archive),flush=True)


if __name__ == '__main__':
    deliver()
