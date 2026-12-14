from build_v3 import *
from PIL import Image,ImageDraw,ImageFont

MESH=D/'Grozovoi_V3_1669_evaluated_mesh.txt'
PREFABS=D/'v3_anchor_meshes.npz'

def assets():
    sys=B.sys
    sys.path.insert(0,str(D.parent/'petro_v14_full_audit_20261121'))
    from read_prefabs import read_meshes, find_records, UnityPy, GAME
    environment=UnityPy.load(str(GAME/'globalgamemanagers'),str(GAME/'resources.assets'))
    archive={};coverage={};errors={}
    read_meshes(find_records(environment,{'893','894'}),archive,coverage,errors)
    assert set(coverage)=={'893','894'},errors
    np.savez_compressed(PREFABS,**archive)

def evaluated(path):
    meshes={}
    with path.open(encoding='utf-8-sig') as source:
        for header in source:
            _,identifier,nv,nf=header.split()
            v=np.array([list(map(float,next(source).split()[1:])) for _ in range(int(nv))])
            f=np.array([list(map(int,next(source).split()[1:4])) for _ in range(int(nf))])
            meshes[int(identifier)]=(v,f)
    return meshes

def all_meshes(path,freeform,stock):
    for part in ET.parse(path).findall('./ship/part'):
        i=int(part.get('instanceId'))
        kind=part.get('id')
        if kind in ('0','701'):
            v,f=B.N.mesh(part)
        else:
            if kind=='1669':
                v,f=freeform[i]
            else:
                v,f=stock['v'+kind],stock['f'+kind]
            vector=lambda name:np.array([float(part.find(name).get(a)) for a in 'xyz'])
            scale=vector('scale')
            v=(v*scale)@B.N.rotation(part.find('rotation')).T+vector('position')
            if np.prod(scale)<0:
                f=f[:,[0,2,1]]
        yield part,v,f

def scene(path,freeform,stock):
    triangles=[];colors=[]
    for part,v,f in all_meshes(path,freeform,stock):
        triangles.append(v[f]);colors.extend([B.preview.color(part.find('color').get('hex'))]*len(f))
    return np.concatenate(triangles),np.array(colors)

def preview():
    from review_v2 import angle
    stock=np.load(PREFABS)
    freeform=evaluated(MESH)
    before=scene(INPUT,freeform,stock)
    after=scene(MODEL,freeform,stock)
    _,source_tri,source_color=B.preview.source_mesh()
    source=(source_tri,source_color)
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',18)
    def row(title,eye,center,span,scale):
        u,w,d=angle(eye)
        c=np.array(center);a,b=span
        bounds=(c@u-a,c@u+a,c@w-b,c@w+b)
        images=[B.preview.raster(t,col,u,w,bounds,scale,d)[0]
                for t,col in (source,before,after)]
        out=Image.new('RGB',(images[0].width*3+16,images[0].height+31),(23,30,41))
        draw=ImageDraw.Draw(out)
        for i,(label,im) in enumerate(zip(('OBJ x15','V2 marked','V3'),images)):
            x=i*(im.width+8);draw.text((x+6,4),title+' / '+label,font=font,fill='white')
            out.paste(im,(x,31))
        return out
    rows=[
        row('Bow', [1,.4,.55],[0,3,61],[11,4.9],39),
        row('Stern',[1,-.42,-.85],[0,1,-62.5],[10,4],42),
        row('Screen and deck',[1,.5,.15],[5,4,20],[7,2.1],57),
        row('Anchor above',[1,.52,.36],[1.55,4.25,61.25],[2.4,1.8],145),
        row('Anchor below',[1,-.40,-.35],[1.55,4.25,61.25],[2.4,1.8],145),
    ]
    out=Image.new('RGB',(max(i.width for i in rows),sum(i.height+9 for i in rows)),(23,30,41))
    y=0
    for im in rows:
        out.paste(im,((out.width-im.width)//2,y));y+=im.height+9
    out.save(D/'v3_review.png')

if __name__=='__main__':
    if not PREFABS.exists():assets()
    preview()
