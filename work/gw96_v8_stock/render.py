from build import D, MODEL, color, native, np, read
from bow import evaluated_meshes
from PIL import Image, ImageDraw, ImageFont


def arrays(parts, shapes, mesh_path=None):
    tris,normals,colors = [],[],[]
    for i,q in shapes.items():
        vertices,faces,n = native.native701_sides(q)
        tris.extend(vertices[faces]); normals.extend(n[faces])
        paint = {'FF0000':'65727B','6F6F6F':'675B4A'}.get(color(parts[i]),color(parts[i]))
        rgb = [int(paint[k:k+2],16) for k in (0,2,4)]
        colors.extend([rgb]*len(faces))
    if mesh_path:
        for i,(v,f,k) in evaluated_meshes(mesh_path,parts).items():
            tf=v[f]
            n=np.cross(tf[:,1]-tf[:,0],tf[:,2]-tf[:,0]); n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-12)
            tris.extend(tf); normals.extend(np.repeat(n[:,None,:],3,axis=1))
            colors.extend([[int(color(parts[i])[j:j+2],16) for j in (0,2,4)]]*len(f))
    return np.asarray(tris),np.asarray(normals),np.asarray(colors)


def raster(scene,view):
    tris,normals,colors = scene
    eye,center,half,px = view
    eye=np.array(eye); eye=eye/np.linalg.norm(eye)
    right=np.cross([0.,1.,0.],eye); right/=np.linalg.norm(right)
    up=np.cross(eye,right)
    basis=np.array([right,up,eye])
    wh=np.round(2.0*np.array(half)*px).astype(int)
    xyz=(tris-center)@basis.T
    screen=xyz[:,:,:2]*[px,-px]+wh/2
    w,h=wh
    depth=np.full((h,w),-np.inf)
    canvas=np.full((h,w,3),[22,29,39],dtype=np.uint8)
    sun=eye*.32+up*.85+right*.36; sun/=np.linalg.norm(sun)
    light=.81+.42*np.clip(normals@sun,0.,1.)
    for xy,z,sh,c in zip(screen,xyz[:,:,2],light,colors):
        a=np.maximum(0,np.floor(xy.min(0)).astype(int)); b=np.minimum(wh,np.ceil(xy.max(0)).astype(int))
        if np.any(a>=b):
            continue
        r,s=xy[1:]-xy[0]
        denom=r[0]*s[1]-r[1]*s[0]
        if abs(denom)<1e-8:
            continue
        i,j=np.meshgrid(np.arange(a[0],b[0])+.5-xy[0,0],np.arange(a[1],b[1])+.5-xy[0,1])
        u=(i*s[1]-j*s[0])/denom; v=(r[0]*j-r[1]*i)/denom
        current=z[0]+u*(z[1]-z[0])+v*(z[2]-z[0])
        field=depth[a[1]:b[1],a[0]:b[0]]
        m=(current>field)&(u>=0)&(v>=0)&(u+v<=1.)
        field[m]=current[m]
        lighting=sh[0]+u[m]*(sh[1]-sh[0])+v[m]*(sh[2]-sh[0])
        canvas[a[1]:b[1],a[0]:b[0]][m]=np.clip(lighting[:,None]*c[None,:],0,255)
    return Image.fromarray(canvas),basis,wh


def plank_edges(im,world,basis,wh,view):
    _,center,_,px=view
    draw=ImageDraw.Draw(im)
    for q in world:
        ordered=q[[0,1,5,4,0]]
        p=(ordered-center)@basis[:2].T*[px,-px]+wh/2
        draw.line([tuple(xy) for xy in p],fill='#d3b277',width=2)


def render():
    _,p0,g0=read(D/'input.na')
    _,p1,g1=read(MODEL)
    scenes=[arrays(p0,g0,D/'V7_original.mesh'),arrays(p1,g1)]
    views=[('HULL EDGE  /  SCREENSHOT BAY',([.49,.22,.85],[10.5,7.65,-24.],[8.6,3.3],52)),
           ('CENTER DECK  /  PART BOUNDARIES',([.20,1.,.38],[0,9.3,87.],[9.6,6.3],46)),
           ('BOW SHELL  /  BOTH SIDES OF THE WATERLINE',([.94,.12,.31],[0,2.6,90.],[20.,9.3],22))]
    canvas=Image.new('RGB',(1810,1480),(22,29,39)); draw=ImageDraw.Draw(canvas)
    regular=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',20)
    bold=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',28)
    draw.text((12,11),'GW96  /  Flush rim and full-width center deck',font=bold,fill='#ebf0f6')
    y=60
    for n,(label,view) in enumerate(views):
        for j,s in enumerate(scenes):
            x=12+900*j
            im,basis,wh=raster(s,view)
            if n==1:
                if j==0:
                    ids=[i for i,q in g0.items() if i>=2805 and q[:,2].min()>=69.999 and q[:,2].max()<100 and abs(q[:,0]).min()<.001]
                    plank_edges(im,[g0[i] for i in ids],basis,wh,view)
                else:
                    ids=[i for i,q in g1.items() if i>=2922 and q[:,2].min()>=69.999 and q[:,2].max()<100 and q[:,0].min()<0<q[:,0].max()]
                    plank_edges(im,[g1[i] for i in ids],basis,wh,view)
            draw.text((x,y),f'V{7+j}  /  {label}',font=regular,fill='#cfd9e8')
            canvas.paste(im,(x,y+27))
        y+=im.height+36
    canvas.crop((0,0,1810,y)).save(D/'Comparison.png')


if __name__=='__main__':
    render()
