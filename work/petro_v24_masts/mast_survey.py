from inspect_v24 import *
from study import connected,section
from preview import render
from PIL import Image,ImageDraw
r=np.load(D/'mast_source.npz')
T,G=r['xyz'],r['groups']
BOXES=[
 ('fore',[-6.0,24.25,-.15],[6,40.7,12.28],(1,.035,.03),[0,32.4,6.15],49),
 ('aft_upper',[-4.6,22.8,-24.6],[4.6,32.25,-17.84],(1,.035,.03),[0,27.45,-21.1],66),
 ('aft_truss',[-4,8,-19.17],[4,24.6,-11.29],(1,.035,.03),[0,16.35,-15.2],48),
 ('aft_small',[-4,11.40,-29.85],[4,18.17,-26.58],(1,.05,.03),[0,14.8,-28.33],100),
]

def render_comps(t,owners,view,c,sc,name):
    palette=np.cos(np.arange(1,len(owners)+1)[:,None]*np.array([.791,1.49,2.61]))*37+np.array([169,175,187])
    im,idx=render(t,palette,np.asarray(owners), (850,850),view,np.asarray(c),sc)
    d=ImageDraw.Draw(im)
    for j in np.unique(idx):
        if j<1:continue
        pts=np.argwhere(idx==j)
        if len(pts)<45:continue
        y,x=np.mean(pts,axis=0)
        d.text((x+1,y),str(j),fill='#FFCD55',stroke_width=1,stroke_fill='#162733')
    im.save(D/f'{name}.png')

def main():
    _,_,old,_=read_parts(SNAP)
    for name,lo,hi,view,c,sc in BOXES:
        print('\nBOX',name)
        m=clip(T,lo,hi)
        cand=T[m];group=G[m];comp=[]
        for x in np.unique(group):
            selected=cand[group==x]
            for g in connected(selected):
                v=g.reshape(-1,3)
                l,u=v.min(0),v.max(0)
                if max(u-l)<.095:continue
                comp.append((g,x,l,u))
        comp.sort(key=lambda a:len(a[0]),reverse=True)
        for j,(g,x,l,u) in enumerate(comp,1):
            if j<=95:
                print(j,x,len(g),l.round(4).tolist(),u.round(4).tolist())
        render_comps(np.concatenate([e[0] for e in comp]),np.concatenate([np.full(len(e[0]),j) for j,e in enumerate(comp,1)]),view,c,sc,f'obj_{name}')
        geom=[];ids=[]
        print('EXISTING',name)
        for i,p in old.items():
            center=vec(p)
            if p.get('id') in ('0','701'):
                u,f=ng.mesh(p)
                if not clip(u[None,:,:],lo,hi)[0]:continue
                a,b=u.min(0),u.max(0)
                if max(b-a)>18 or (b[1]<lo[1]+.02 and center[1]<lo[1]-.12):continue
                geom.append(u[f]);ids.append(np.full(len(f),i))
                if center[1]>lo[1]-.25 and center[1]<hi[1]+.5:print(i,p.get('id'),col(p),a.round(4).tolist(),b.round(4).tolist())
            elif np.all(center>=lo) and np.all(center<=hi):
                print(i,p.get('id'),col(p),'position',center.round(4).tolist(),'scale',vec(p,'scale').round(4).tolist())
        if geom:render_comps(np.concatenate(geom),np.concatenate(ids),view,c,sc,f'na_{name}')

if __name__=='__main__':main()

