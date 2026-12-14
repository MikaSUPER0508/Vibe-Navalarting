from collections import Counter
from pathlib import Path
import sys

D=Path(__file__).resolve().parent
V34=D.parent/'alaska_v34'
sys.path.insert(0,str(V34))
from survey_v34 import ROOT, V3, geometry, groups, ids, load, meshes, native, np, xml_xyz, Image, ImageDraw
from study import texture
from layout import unit

INPUT=D/'input.na'
MODEL=D/'Alaska_Hull_V3.5.na'


def paint_view(tri,uv,atlas,eye,center,half,px):
    eye=unit(eye)
    right=unit(np.cross([0.,1.,0.],eye)) if abs(eye[1])<.999 else np.array([0,0,-1.])
    up=np.cross(eye,right)
    p=tri-np.asarray(center)
    u=(p@right+half[0])*px
    v=(half[1]-p@up)*px
    z=p@eye
    w,h=[int(2*x*px) for x in half]
    depth=np.full((h,w),-np.inf)
    rgb=np.full((h,w,3),[24,32,43],dtype=np.uint8)
    index=np.full((h,w),-1,int)
    bary=np.zeros((h,w,2),np.float32)
    th,tw=atlas.shape[:2]
    for i,(xs,ys,ds,tx) in enumerate(zip(u,v,z,uv)):
        a,b=max(0,int(np.floor(min(xs)))),min(w,int(np.ceil(max(xs))))
        c,d=max(0,int(np.floor(min(ys)))),min(h,int(np.ceil(max(ys))))
        if b<=a or d<=c:
            continue
        den=(xs[1]-xs[0])*(ys[2]-ys[0])-(xs[2]-xs[0])*(ys[1]-ys[0])
        if abs(den)<1e-12:
            continue
        xx,yy=np.meshgrid(np.arange(a,b)+.5-xs[0],np.arange(c,d)+.5-ys[0])
        s=(xx*(ys[2]-ys[0])-yy*(xs[2]-xs[0]))/den
        t=(yy*(xs[1]-xs[0])-xx*(ys[1]-ys[0]))/den
        zs=ds[0]+s*(ds[1]-ds[0])+t*(ds[2]-ds[0])
        dd=depth[c:d,a:b]; mask=(s>=-1e-7)&(t>=-1e-7)&(s+t<=1+1e-7)&(zs>dd)
        if not mask.any():
            continue
        xy=tx[0]+s[mask,None]*(tx[1]-tx[0])+t[mask,None]*(tx[2]-tx[0])
        image=atlas[(np.mod(1-xy[:,1],1)*th).astype(int),(np.mod(xy[:,0],1)*tw).astype(int)]
        dd[mask]=zs[mask];rgb[c:d,a:b][mask]=image
        index[c:d,a:b][mask]=i
        bary[c:d,a:b][mask]=np.stack([s[mask],t[mask]],axis=1)
    return Image.fromarray(rgb),index,bary


def survey():
    objs,meta,t,_=geometry()
    print(meta)
    for i,o in objs.items():
        print(i,o.name,o.material,len(o.faces),np.round(o.vertices.min(0),2),np.round(o.vertices.max(0),2))
    m=objs[2]
    np.set_printoptions(precision=4,suppress=True)
    with (D/'Source.txt').open('w',encoding='utf-8') as out:
        for i,c in enumerate(m.components()):
            v=np.unique(t[c].reshape(-1,3),axis=0)
            print(i,len(c),v.min(0),v.max(0),file=out)
    tree,parts=load(INPUT)
    with (D/'Deck.txt').open('w',encoding='utf-8') as out:
        for i in (1327,1334,1336,1337,1338,1339,1340,1341,1342,1343,1344,1345,1346,1347,1348,1349,1464,1467):
            p=parts.get(i)
            if p is not None:
                print(i,p.find('color').attrib,native.mesh(p)[0],file=out)
        for k,g in groups(tree.find('ship')).items():
            print(k,len(ids(g)),file=out)
    atlas=texture('usn_cgn_alaska_tx.jpg')
    views=[('forward_side',[1,.0,0],[0,12,56],[51,10],18),
           ('center_side',[1,0,0],[0,16,0],[40,14],25),
           ('aft_side',[1,0,0],[0,11,-73],[35,10],22),
           ('center_quarter',[.88,.50,.31],[0,19,-2],[45,15],18),
           ('port_side',[-1,0,0],[0,16,0],[40,14],25)]
    for caption,eye,c,half,px in views:
        im,_,_=paint_view(t,m.uv,atlas,np.array(eye),c,half,px)
        im.save(D/f'{caption}.png')


if __name__=='__main__':
    survey()
