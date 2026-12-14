from localize import *
from PIL import Image,ImageDraw,ImageFont
guns=[31,56,69,57,70,71]
source=np.load(B/'petro_funnels_20261116/source.npz')
T=source['v'][source['f']]
C=np.load(B/'petro_funnels_20261116/components.npz')
t=T[C['indices'][C['labels']==C['order'][0]]]
material=source['materials']
print('source',T.shape,T.min((0,1)),T.max((0,1)),t.shape,t.min((0,1)),t.max((0,1)))
def corners(v):
    return np.unique(np.round(v[v[:,1] > v[:,1].min()+.5][:,[0,2]],5),axis=0)
def ceiling(i):
    e=by[i];v,f=ng.mesh(e)
    return v,f,corners(v)
im=Image.new('RGB',(1550,1050),'#161b23');d=ImageDraw.Draw(im)
font=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',13)
for n,g in enumerate(guns):
    ctr=vec(by[g])[[0,2]]
    xx,yy=(n%3)*510+255,(n//3)*520+250
    def p(a):return tuple([xx,yy]+(a-ctr)*[54,-54])
    d.text((xx-220,yy-225),f'Gun {g} @ {ctr}',font=font,fill='white')
    d.ellipse((xx-4,yy-4,xx+4,yy+4),fill='white')
    tb=T[(np.ptp(T[:,:,1],axis=1)<.00001)&(T[:,:,1].mean(1)>7.4)&(T[:,:,1].mean(1)<7.8)]
    tb=tb[np.linalg.norm(tb.mean(1)[:,[0,2]]-ctr,axis=1)<3.9]
    for tri in tb:
        d.polygon([p(q) for q in tri[:,[0,2]]],outline='#355a4b')
    keep=[]
    for i,e in by.items():
        if e.get('id')!='701' or np.linalg.norm(vec(e)[[0,2]]-ctr)>4.4 or not (6.5<vec(e)[1]<7.4):continue
        v,f,q=ceiling(i)
        if len(q)<3 or v[:,1].max()<7.46 or v[:,1].max()>7.65 or not (6.12<v[:,1].min()<6.36):continue
        keep.append(i)
        for a in f:
            if v[a,1].min()<v[:,1].max()-.001:continue
            d.polygon([p(q) for q in v[a][:,[0,2]]],outline='#eaab68' if i<850 else '#8fc2ff')
        d.text(p(v[:,[0,2]].mean(0)),str(i),font=font,fill='#fae2c5' if i<850 else '#c8ddff',anchor='mm')
    print('GUN',g,'ids',keep)
    for i in keep:
        v,f,q=ceiling(i)
        print(i,np.unique(v[:,1]).round(5).tolist(),q.tolist())
im.save(D/'rings.png')
def section(tris, y):
    seg=[]
    for a,b,c in tris[(tris[:,:,1].min(1)<y)&(tris[:,:,1].max(1)>y)]:
        points=[u+((y-u[1])/(v[1]-u[1]))*(v-u) for u,v in ((a,b),(b,c),(c,a)) if (u[1]-y)*(v[1]-y)<0]
        if len(points)==2:seg.append(np.array(points)[:,[0,2]])
    return np.array(seg)
print('BRIDGE')
for y in [10.83,11.1,12,13.02,13.35,14.12,14.32,14.34,14.7,15.12,15.225,15.28,15.32,15.34,15.38,15.5,15.7,16,16.3,16.9,17.29,17.58,18,19,19.8,21.9,22]:
    seg=section(t,y)
    q=seg[(seg[:,:,1].min(1)>14.9)&(abs(seg[:,:,0]).max(1)<4.5)]
    if len(q):
        print(y, np.round([q.reshape(-1,2).min(0),q.reshape(-1,2).max(0)],4).tolist(),q.reshape(-1,2)[np.argmax(q[:,:,1])].round(4).tolist(),len(q))
