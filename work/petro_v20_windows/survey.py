from textures import *
from preview import font

CAMS = [
    ('side', (1,0,0), [0,15.3,12.07], 109, (1550,1700)),
    ('port', (-1,0,0), [0,15.3,12.07], 109, (1550,1700)),
    ('front', (0,0,1), [0,15.3,15], 160, (1250,1930)),
    ('aft', (0,0,-1), [0,15.3,12], 160, (1250,1930)),
]
LO,HI=[-7,7,4], [7,24,22]

def native_mesh(base=BASE):
    _,_,by,_=read_parts(base)
    tt=[]; cc=[]; ids=[]
    for i,p in by.items():
        if p.get('id') not in ('701','0'):continue
        v,f=ng.mesh(p)
        if not clip(v[None,:,:],LO,HI)[0]:continue
        col=p.find('color').get('hex')
        rgb=[int(col[j:j+2],16) for j in (0,2,4)]
        tt.extend(v[f]); cc.extend([rgb]*len(f));ids.extend([i]*len(f))
    return np.asarray(tt), np.asarray(cc), np.asarray(ids)

def draw_grid(pic,center,scale,view):
    d=ImageDraw.Draw(pic)
    w,h=pic.size
    dim = 2 if view[0] else 0
    s = -view[0] if dim==2 else view[2]
    for s0 in np.arange(-25,26,.5):
        x=int(w/2+(s0-center[dim])*scale*s)
        if 0<x<w:
            d.line((x,0,x,13),fill='white',width=1)
            if int(s0)==s0:d.text((x+2,0),str(int(s0)),fill='white')
    for s0 in np.arange(0,27,.5):
        y=int(h/2-(s0-center[1])*scale)
        if 0<y<h:
            d.line((0,y,13,y),fill='white',width=1)
            if int(s0)==s0:d.text((0,y-10),str(int(s0)),fill='white')
    return pic

if __name__=='__main__':
    z,p=load()
    t,uv,part,mat=[p[k] for k in ('t','uv','part','mat')]
    print('alternate groups',Counter(part).most_common(70))
    for m,e in material(z).items():
        if (part[mat==m].size and any('deckhouse' in x for x in e.get('map_Kd',[]))):
            print(m,Counter(part[mat==m]).most_common(5))
    tna,cn,igna=native_mesh()
    use=clip(t,LO,HI)
    for name,view,center,scale,size in CAMS:
        c=np.array(center)
        src,buf=render_src(z,t[use],uv[use],mat[use],size,view,c,scale)
        # Preserve triangle indices under the raster for reverse-mapping of feature pixels.
        mapped=np.where(buf>=0,np.flatnonzero(use)[buf.clip(0)],-1)
        np.save(HERE/f'src_{name}_buf.npy',mapped)
        src.save(HERE/f'src_{name}.png')
        draw_grid(src,c,scale,view).save(HERE/f'src_grid_{name}.png')
        nn,ids=render(tna,cn,igna,size,view,c,scale)
        np.save(HERE/f'native_{name}_buf.npy',ids)
        draw_grid(nn,c,scale,view).save(HERE/f'native_{name}.png')

