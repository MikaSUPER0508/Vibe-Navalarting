from survey import *
from PIL import ImageFont

VIEWS=[
    ('star',(1,0,0),[0,15.35,12.8],125,(1450,1990)),
    ('port',(-1,0,0),[0,15.35,12.8],125,(1450,1990)),
    ('bow',(0,0,1),[0,15.35,13.2],160,(1160,2500)),
    ('aft',(0,0,-1),[0,15.35,13.2],160,(1160,2500)),
]
def world(p, name, center, scale, size):
    x,y=p
    axis,sign=(2,-1) if name=='star' else (2,1) if name=='port' else (0,1) if name=='bow' else (0,-1)
    r=np.zeros(3)
    r[axis]=center[axis]+sign*(x+.5-size[0]/2)/scale
    r[1]=center[1]-(y+.5-size[1]/2)/scale
    return r

def components(mask):
    points=set(zip(*np.where(mask)))
    while points:
        root=points.pop()
        queue=[root]
        for y,x in queue:
            for q in ((y+1,x),(y-1,x),(y,x+1),(y,x-1)):
                if q in points:
                    points.remove(q);queue.append(q)
        if len(queue)>=20:yield np.asarray(queue)[:,::-1]

def surface(cam, center, q, tri):
    n=np.cross(tri[1]-tri[0],tri[2]-tri[0])
    n/=np.linalg.norm(n)
    if n@cam<0:n=-n
    hit=q+np.asarray(((tri[0]-q)@n)/(cam@n))[...,None]*cam
    return n,hit

if __name__=='__main__':
    z,p=load()
    t,uv,part,mat=[p[k] for k in ('t','uv','part','mat')]
    use=(np.char.find(part,'midback_221_2')>=0)&clip(t,[-6,7,7.5],[6,24,19.25])
    for name,view,center,scale,size in VIEWS:
        out=HERE/f'feature_{name}.png'
        if not out.exists():
            src,buf=render_src(z,t[use],uv[use],mat[use],size,view,np.array(center),scale)
            mapped=np.where(buf>=0,np.flatnonzero(use)[buf.clip(0)],-1)
            np.save(HERE/f'feature_{name}_buf.npy',mapped)
            src.save(out)
        src=Image.open(out)
        mapped=np.load(HERE/f'feature_{name}_buf.npy')
        a=np.asarray(src)
        mask=(a.max(2)<51)&(mapped>=0)
        res=[]
        cam=np.array(view,float)
        for pixels in components(mask):
            mx,my=np.ptp(pixels,axis=0)+1
            if len(pixels)<27 or mx>110 or my>95 or min(mx,my)<4:continue
            xy=pixels.mean(0)
            source_ids=mapped[pixels[:,1],pixels[:,0]]
            idx=Counter(source_ids).most_common(1)[0][0]
            n,pos=surface(cam,center,world(xy,name,center,scale,size),t[idx])
            res.append((xy,pixels.min(0),pixels.max(0),len(pixels),[int(x) for x in np.unique(source_ids)],n,pos))
        d=ImageDraw.Draw(src)
        for i,(xy,lo,hi,pix,tris,n,pos) in enumerate(sorted(res,key=lambda x:(round(x[6][1]*2),x[0][0]),reverse=True),1):
            if not 7.6<pos[1]<23.15:continue
            print(name,i,f'{pix:4d}',lo.tolist(),hi.tolist(),pos.round(4).tolist(),n.round(4).tolist(),tris)
            d.rectangle((*lo,*hi),outline='#ffcc62',width=1)
            d.text((hi[0]+2,lo[1]-3),str(i),fill='#ffeea2',font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',17))
        src.save(HERE/f'marked_{name}.png')


