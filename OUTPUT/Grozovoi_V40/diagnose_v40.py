from build_v40 import *
from check_v39 import intersections
from scipy.spatial import ConvexHull

rec=json.loads((D/'Build.json').read_text('utf8'))
_,orig,old=read(BASE)
_,ship,p=read(MODEL)
stock=meshes()
G={}
VB={}
for i,a in p.items():
    pos=B.xyz(a,'position')
    if pos[1]<2 or pos[2]<-47 or pos[2]>36:
        continue
    if a.get('id') not in stock and a.get('id') not in ('701','0'):
        continue
    v,f=B.world_mesh(a,stock)
    G[i]=v[f]
    VB[i]=v
bb={i:(t.min((0,1)),t.max((0,1))) for i,t in G.items()}
print('forwards wrong')
for i,a in p.items():
    if a.get('id')=='701':
        v,f=N.mesh(a)
        n=np.cross(v[f[:2,1]]-v[f[:2,0]],v[f[:2,2]]-v[f[:2,0]])
        if v[:4,2].mean()<=v[4:,2].mean() or n[:,2].sum()<=0:
            print(i,v[:4,2].mean()-v[4:,2].mean(),n[:,2].sum())
for h in rec['deck_openings']:
    x0,z0,x1,z1=h['xz_bounds']
    y0,y1=h['y_min'],h['y_max']
    aps=rectangle(x0+.002,z0+.002,x1-.002,z1-.002)
    blocks=[]
    for i,t in G.items():
        lo,hi=bb[i]
        if lo[0]>=x1 or hi[0]<=x0 or lo[2]>=z1 or hi[2]<=z0 or lo[1]>=y1 or hi[1]<=y0:
            continue
        if p[i].get('id') not in ('701','0'):
            continue
        q=t[(t[:,:,1].min(1)<y1-.001)&(t[:,:,1].max(1)>y0+.001)]
        if not len(q):continue
        poly=union_all([a for f in q if (a:=Polygon(f[:,[0,2]])).area>1e-10])
        ar=poly.intersection(aps).area
        if ar>1e-7:
            blocks.append((i,round(ar,4),lo.round(3),hi.round(3)))
    print('hole',h['source'],len(h['ids']),blocks)
watch={x['id'] for x in rec['ladder_segments']}
for route in rec['ladder_segments']:
    i=route['id']; a=p[i];v=VB[i]
    body=[]
    rail=[]
    for j,tt in G.items():
        if j==i or j in watch:
            continue
        lo,hi=bb[j]
        if not np.all((lo<=bb[i][1])&(hi>=bb[i][0])):
            continue
        xs=intersections(G[i],tt)
        if not len(xs):
            continue
        ll=((xs-B.xyz(a,'position'))@N.rotation(a.find('rotation')))/B.xyz(a,'scale')
        zz=.183 if route['code']!=28 else .064
        sel=(ll[:,2]>zz) & (xs[:,1]>route['a'][1]+.045) & (xs[:,1]<route['b'][1]+.016)
        if np.any(sel):
            body.append((j,p[j].get('id'),len(xs[sel]),xs[sel].min(0).round(3).tolist(),xs[sel].max(0).round(3).tolist()))
        else:
            rail.append((j,p[j].get('id'),len(xs)))
    print('route',i,route['source'],'TREADS',body,'MOUNTS',rail)
print('antenna seat inner edges')
for w in rec['aerials']['whips']:
    ids=w['ids']; hits=[]
    for i in ids[:2]:
        hit=[]
        for j,tt in G.items():
            if j not in old or p[j].get('id') not in ('0','701'):
                continue
            if not np.all((bb[j][0]<=bb[i][1])&(bb[j][1]>=bb[i][0])):
                continue
            xs=intersections(G[i],tt)
            if len(xs):
                hit.append((j,len(xs)))
        hits.append(hit)
    print(w['source'],w['base'],hits)
