from build_v43 import *
from PIL import Image,ImageDraw,ImageFont

IMAGE=D/'Grozovoi_V43_Underwater_Bow.png'

def render(scene,eye,center,span,size):
    triangles,colors,normals=scene
    eye=np.array(eye)/np.linalg.norm(eye)
    right=np.cross([0,1,0],eye)
    right/=np.linalg.norm(right)
    up=np.cross(eye,right)
    vertices=triangles-center
    width,height=size
    screen=np.stack([(vertices@right/span[0]+.5)*width,
                     (.5-vertices@up/span[1])*height],axis=-1)
    depth=vertices@eye
    light=np.array([-.45,.80,-.39])
    zmap=np.full((height,width),-np.inf)
    canvas=np.full((height,width,3),[222,233,238],dtype=np.uint8)
    for xy,zz,nn,rgb in zip(screen,depth,normals,colors,strict=True):
        i,j=np.maximum(0,np.floor(xy.min(0))).astype(int)
        k,l=np.minimum([width,height],np.ceil(xy.max(0))+1).astype(int)
        if k<=i or l<=j:
            continue
        u,v=xy[1:]-xy[0]
        det=u[0]*v[1]-u[1]*v[0]
        if abs(det)<1e-10:
            continue
        x,y=np.meshgrid(np.arange(i,k)+.5-xy[0,0],np.arange(j,l)+.5-xy[0,1])
        a,b=(x*v[1]-y*v[0])/det,(u[0]*y-u[1]*x)/det
        limit=zmap[j:l,i:k]
        z=zz[0]+a*(zz[1]-zz[0])+b*(zz[2]-zz[0])
        show=(a>=-1e-8)&(b>=-1e-8)&(a+b<=1+1e-8)&(z>limit)
        limit[show]=z[show]
        n=nn[0]+a[show,None]*(nn[1]-nn[0])+b[show,None]*(nn[2]-nn[0])
        intensity=.56+.42*abs(n@light)/np.maximum(np.linalg.norm(n,axis=1),1e-10)
        canvas[j:l,i:k][show]=np.clip(intensity[:,None]*rgb+21,0,255)
    return Image.fromarray(canvas)

def render_pair():
    patches=[]
    for file in (BASE,MODEL):
        _,s,p=read(file)
        selected=group_ids(s)['Bow Hull']+group_ids(s)['Hull Midbody']
        geometry=[]; colors=[]; normals=[]
        for i in selected:
            if p[i].get('id')!='701':continue
            v,f,n=N.native701_sides(N.mesh(p[i])[0])
            t=v[f]
            mask=(t[:,:,1].min(1)<.45)&(t[:,:,2].max(1)>50.)
            t=t[mask]
            if len(t):
                color=p[i].find('color').get('hex')
                geometry.extend(t)
                normals.extend(n[f[mask]])
                colors.extend([[int(color[j:j+2],16) for j in (0,2,4)]]*len(t))
        patches.append((np.array(geometry),np.array(colors),np.array(normals)))
    page=Image.new('RGB',(1460,834),'#E1E9EF')
    draw=ImageDraw.Draw(page)
    font=lambda n:ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',n)
    draw.text((12,9),'雷暴 V43  艏部水下分段',font=font(26),fill='#253C4A')
    views=[('左舷水下线型',(-1,-.13,.10),[0,-2.45,58.5],[19.5,8.7]),
           ('右舷水下斜视',(1,-.56,.57),[0,-2.55,58.2],[17.4,8.2])]
    for row,(label,camera,center,span) in enumerate(views):
        for col,scene in enumerate(patches):
            x=10+col*725
            y=54+row*385
            draw.text((x+2,y),('V41 红标  ' if col==0 else 'V43 修整后  ')+label,font=font(18),fill='#253C4A')
            image=render(scene,camera,np.array(center),span,(716,355))
            page.paste(image,(x,y+25))
    page.save(IMAGE,optimize=True)
    write_json(D/'Preview.json',{'sha256':digest(MODEL),'image_sha256':digest(IMAGE),'image':IMAGE.name,
                                'normal_model':'native701 independent side normals'})
if __name__=='__main__':render_pair()
