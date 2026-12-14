from pathlib import Path
import sys,json
import numpy as np
from PIL import Image,ImageDraw
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V26'))
import build_v26 as V
from build_v26 import A,R,S,ET
from texture_v20 import load_source

SOURCE_TEX=A.OBJ.parent/'textures'/'rsd021_grozovoy_1945_a_pcep120_erusp44.jpg'
GROUPS=('Hull Midbody','Stern Hull','Bow Hull','Anchor Recesses','Deck Edges')
Z0,Z1,Y0,Y1=-69.,69.,-5.7,6.3
SCALE=14
W,H=int((Z1-Z0)*SCALE),int((Y1-Y0)*SCALE)
BG=(220,225,228)

def raster(triangles,sign,uv=None):
    shadow=np.full((H,W),-np.inf)
    owner=np.full((H,W),-1,dtype=np.int32)
    tex=np.full((H,W,2),0.,dtype=np.float32) if uv is not None else None
    u=triangles.copy()
    u[:,:,[0,1,2]]=np.stack([(u[:,:,2]-Z0)*SCALE,(Y1-u[:,:,1])*SCALE,u[:,:,0]*sign],axis=-1)
    for k,t in enumerate(u):
        x,y,d=t.T
        x0,x1=max(0,int(np.floor(x.min()))),min(W,int(np.ceil(x.max())))
        y0,y1=max(0,int(np.floor(y.min()))),min(H,int(np.ceil(y.max())))
        if x0>=x1 or y0>=y1:continue
        denom=(y[1]-y[2])*(x[0]-x[2])+(x[2]-x[1])*(y[0]-y[2])
        if abs(denom)<1e-10:continue
        px=np.arange(x0,x1)[None,:]+.5-x[2]
        py=np.arange(y0,y1)[:,None]+.5-y[2]
        a=((y[1]-y[2])*px+(x[2]-x[1])*py)/denom
        b=((y[2]-y[0])*px+(x[0]-x[2])*py)/denom
        c=1-a-b
        depth=a*d[0]+b*d[1]+c*d[2]
        z=shadow[y0:y1,x0:x1]
        ok=(a>=-1e-9)&(b>=-1e-9)&(c>=-1e-9)&(depth>z)
        z[ok]=depth[ok]
        owner[y0:y1,x0:x1][ok]=k
        if tex is not None:
            tex[y0:y1,x0:x1][ok]=a[ok,None]*uv[k,0]+b[ok,None]*uv[k,1]+c[ok,None]*uv[k,2]
    return shadow,owner,tex

def source():
    # Match only the designated reference hull faces to the UV records.
    v,uv,materials=load_source()
    reg={}
    names={}
    mt=None
    for line in A.OBJ.with_suffix('.mtl').open(encoding='utf-8-sig'):
        s=line.split(maxsplit=1)
        if not s:continue
        if s[0]=='newmtl':mt=s[1].strip()
        if s[0]=='map_Kd':names[mt]=Path(s[1].strip()).name
    for mat,faces in materials.items():
        if names.get(mat)!=SOURCE_TEX.name:continue
        loc=v[faces[:,:,0]]
        for xyz,face in zip(loc,faces):
            reg[tuple(sorted(map(tuple,xyz.round(5))))]=face
    f=np.array([reg[tuple(sorted(map(tuple,t.round(5))))] for t in A.T])
    return v[f[:,:,0]],uv[f[:,:,1]]

def model(parts,groups):
    use=[i for g in (*GROUPS,'Deck') for i in groups[g] if parts[i].get('id') in ('701','0')]
    ids=[]; triangles=[]
    for i in use:
        v,f=R.geom(parts[i]);t=v[f]
        ids.extend([i]*len(t));triangles.extend(t)
    return np.array(ids),np.array(triangles)

def inspect(path):
    _,parts,groups=R.read(path)
    t,uv=source()
    tex=np.array(Image.open(SOURCE_TEX).convert('RGB'))
    ids,native=model(parts,groups)
    ny=np.cross(native[:,1]-native[:,0],native[:,2]-native[:,0])
    ny/=np.maximum(np.linalg.norm(ny,axis=1,keepdims=True),1e-13)
    output=[]
    evidence=[]
    for sign in (1,-1):
        sx,sowner,tu=raster(t,sign,uv)
        xs,i,_=raster(native,sign)
        ij=np.rint(np.mod(tu*[1,-1],1)*[tex.shape[1]-1,tex.shape[0]-1]).astype(int)
        rgb=tex[ij[:,:,1],ij[:,:,0]]
        rgb[sowner<0]=BG
        shades={n:np.array([int(parts[n].find('color').get('hex')[j:j+2],16) for j in (0,2,4)]) for n in set(ids)}
        target=np.tile(BG,(H,W,1)).astype(np.uint8)
        ok=i>=0
        target[ok]=np.array([shades[n] for n in ids])[i[ok]]
        q=ok&(sowner>=0)&(abs(ny[i,1])<.68)&(ny[i,0]*sign>.14)
        width=np.zeros_like(xs); width[q]=abs(xs[q]-sx[q])
        q&=width<.40
        yy=Y1-(np.arange(H)+.5)/SCALE
        zz=Z0+(np.arange(W)+.5)/SCALE
        planes=[]
        for z0,z1 in [(-64,-52),(-52,-36),(-36,-20),(-20,0),(0,20),(20,42),(42,52),(52,63),(63,68)]:
            cell=[]
            for y0,y1 in [(-5.5,.124),(.125,.252),(.252,.319),(.319,1.5),(1.5,3.),(3.,6.05)]:
                m=q&(yy[:,None]>y0)&(yy[:,None]<y1)&(zz[None,:]>z0)&(zz[None,:]<z1)
                c=rgb[m]
                cell.append([len(c),np.median(c,axis=0).astype(int).tolist()] if len(c) else [0,[]])
            planes.append([[z0,z1],cell])
        output.extend([(f'OBJ UV side {sign:+d}',rgb),(f'Native V26 side {sign:+d}',target)])
        evidence.append((sign,q,rgb,ids[i]))
        print(sign,planes,flush=True)
    view(D/'Hull_Texture_Survey.png',output)
    return evidence

def view(path,rows):
    image=Image.new('RGB',(W,(H+22)*len(rows)),BG)
    draw=ImageDraw.Draw(image)
    for j,(name,a) in enumerate(rows):
        y=j*(H+22)
        draw.text((10,y+4),name,fill='#253845')
        image.paste(Image.fromarray(a),(0,y+22))
    image.save(path)

if __name__=='__main__':
    inspect(D/'input_live_V26.na')
