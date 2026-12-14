from analyze import *
from io import BytesIO

def parse(f):
    v,uv,fv,ft,parts,mats=[],[],[],[],[],[]
    name=mat=''
    for raw in f:
        line=raw.decode('utf-8',errors='replace')
        if line.startswith('v '):v.append(tuple(map(float,line.split()[1:4])))
        elif line.startswith('vt '):uv.append(tuple(map(float,line.split()[1:3])))
        elif line.startswith(('o ','g ')):name=line.split(None,1)[1].strip()
        elif line.startswith('usemtl '):mat=line.split(None,1)[1].strip()
        elif line.startswith('f '):
            face=[s.split('/') for s in line.split()[1:]]
            ix=[int(s[0])-1 for s in face]
            iu=[int(s[1])-1 if len(s)>1 and s[1] else 0 for s in face]
            for j in range(1,len(face)-1):
                fv.append((ix[0],ix[j],ix[j+1]));ft.append((iu[0],iu[j],iu[j+1]))
                parts.append(name);mats.append(mat)
    return np.asarray(v)*15,np.asarray(uv),np.asarray(fv),np.asarray(ft),np.asarray(parts),np.asarray(mats)

def material(z):
    s=z.read(next(i for i in z.infolist() if i.filename.endswith('.mtl'))).decode('utf-8-sig',errors='replace')
    d={}
    for l in s.splitlines():
        a=l.split()
        if not a:continue
        if a[0]=='newmtl':key=a[1];d[key]={}
        elif d:d[key][a[0]]=a[1:]
    return d

def load():
    target=HERE/'textures.npz'
    z=zipfile.ZipFile(SRC.with_suffix('.zip'))
    if not target.exists():
        v,uv,fv,ft,part,mat=parse(z.open(next(i for i in z.infolist() if i.filename.endswith('.obj'))))
        tri=v[fv]
        mask=clip(tri,[-7,7,-28],[7,26,39])
        np.savez_compressed(target,t=tri[mask],uv=uv[ft[mask]],part=part[mask],mat=mat[mask])
    return z,np.load(target)

def raster(t,uv,ids,tex,size,view,center,scale):
    from preview import norm
    camera=norm(np.array(view,float))
    hor=norm(np.cross([0,1.,0],camera))
    up=np.cross(camera,hor)
    w,h=size
    q=(t-center)@np.stack((hor,-up,camera)).T
    q[:,:,:2]=q[:,:,:2]*scale+[w/2,h/2]
    normals=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    normals/=np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-15)
    light=norm(np.array([-.1,.8,.57]))
    shade=.70+.24*np.abs(normals@light)+.12*np.abs(normals@camera)
    canvas=np.full((h,w,3),[46,62,74],dtype=np.uint8)
    zbuf=np.full((h,w),-1e9)
    tbuf=np.full((h,w),-1,dtype='int32')
    for idx,(poly,u,key,s) in enumerate(zip(q,uv,ids,shade)):
        x0,y0=np.maximum(np.floor(poly[:,:2].min(0)).astype(int),0)
        x1,y1=np.minimum(np.ceil(poly[:,:2].max(0)).astype(int)+1,[w,h])
        if x1<=x0 or y1<=y0:continue
        a,b,c=poly
        x,y=np.meshgrid(np.arange(x0,x1)+.5,np.arange(y0,y1)+.5)
        det=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(det)<1e-10:continue
        ma=((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1]))/det
        mb=((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1]))/det
        mc=1-ma-mb
        z=ma*a[2]+mb*b[2]+mc*c[2]
        block=zbuf[y0:y1,x0:x1]
        update=(ma>=-1e-8)&(mb>=-1e-8)&(mc>=-1e-8)&(z>block)
        if not update.any():continue
        if key in tex:
            image=tex[key];th,tw=image.shape[:2]
            coords=ma[update,None]*u[0]+mb[update,None]*u[1]+mc[update,None]*u[2]
            col=image[((1-coords[:,1])*th).astype(int)%th,(coords[:,0]*tw).astype(int)%tw]
        else:col=np.array([153,164,172])
        block[update]=z[update]
        canvas[y0:y1,x0:x1][update]=np.minimum(col*s,255).astype('uint8')
        tbuf[y0:y1,x0:x1][update]=idx
    return Image.fromarray(canvas),tbuf

def render_src(z,tri,uv,mat,size,view,center,scale):
    materials=material(z)
    textures={}
    for key in np.unique(mat):
        path=materials.get(key,{}).get('map_Kd',[])
        if not path:continue
        path=path[-1]
        full=next((f for f in z.namelist() if f.endswith(path)),None)
        if full:
            textures[key]=np.asarray(Image.open(BytesIO(z.read(full))).convert('RGB'))
    return raster(tri,uv,mat,textures,size,view,center,scale)

if __name__=='__main__':
    z,p=load()
    t,uv,part,mat=[p[k] for k in ('t','uv','part','mat')]
    print('alt bridge main',[(s,int((part==s).sum())) for s in np.unique(part) if 'MidBack' in s or 'MidFront' in s])
    for b in np.unique(part):
        if b.startswith(('HP_Mid','HP_Bow','HP_Stern')):
            m=material(z)
            print(b, len(t[part==b]),[(k,m.get(k,{}).get('map_Kd')) for k in np.unique(mat[part==b])])
    options=[
        ('front',(.34,.10,1),[0,15.8,16.2],115,[-6,9,8],[6,22,22]),
        ('side',(1,.04,.09),[0,15.75,13.1],117,[-6,9,6],[6,23,22]),
        ('rear',(.50,.09,-1),[0,15.3,11.7],106,[-6,8,5],[6,23,22]),
        ('all_side',(1,.035,.02),[0,11,2],37,[-20,3,-28],[20,26,39]),
    ]
    for name,view,center,scale,lo,hi in options:
        use=clip(t,lo,hi)
        pic,_=render_src(z,t[use],uv[use],mat[use],(1450 if name=='all_side' else 1150,690),view,np.array(center),scale)
        pic.save(HERE/f'obj_{name}.png')

