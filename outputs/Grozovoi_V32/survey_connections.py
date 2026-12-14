from check_v32 import *
from build_v31 import rod_ends
for entry in data['platforms']:
    if entry['source'] not in ('midfront2','midfront4','midfront31','midfront29','midback8','midback4','midfront159'):
        continue
    t=triangles(entry['ids'])
    y=entry['y']
    mast=13611 if entry['source'].startswith('midfront') else 13612
    m=rod_ends(parts[mast])
    start=m[0]+(y-m[0,1])/(m[1,1]-m[0,1])*(m[1]-m[0])
    rad=.17 if mast==13611 else .144
    xz=start[[0,2]]+np.r_[[[0,0]],rad*np.c_[np.cos(np.arange(12)*np.pi/6),np.sin(np.arange(12)*np.pi/6)]]
    ceiling=exterior(xz,t[:,:,[1,0,2]],1.)
    print(entry['role'],y,'mast',start.round(4),'top',ceiling.round(4))
    if entry['source']=='midfront159':
        p=np.array([[0,8.80,10.65],[.8,8.80,10.65],[.8,8.80,10.8],
                    [-.8,8.80,10.65],[0,8.80,11.35]])
        for face in p:
            print(face,'vertical',N.ray_hits(face,[0,-1,0],geo)[:10],'lateral',N.ray_hits(face,[0,0,-1.0],geo)[:10])
for key in ('midfront25','midfront28','midfront9','midfront30','midfront17','midback22'):
    t=V.source(key)
    xz=np.unique(t[:,:,[0,2]].reshape(-1,2).round(5),axis=0)
    ds=np.linalg.norm(xz[:,None]-xz[None],axis=2)
    ds[ds==0]=np.inf
    nearest=ds.min(1)
    print('rail',key,len(xz),np.percentile(nearest,[0,25,50,75,100]),
          'head',xz[:12].tolist())

