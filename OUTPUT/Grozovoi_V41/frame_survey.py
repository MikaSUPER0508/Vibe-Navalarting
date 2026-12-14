from survey_v41 import *
from build_v37 import top_faces
from shapely import Polygon, LineString, get_coordinates

_,ship,p=read(BASE); g=group_ids(ship)
G={i:N.mesh(a) for i,a in p.items() if a.get('id') in ('0','701')}
full=[]
for i in g['Deck']+g['Deck Edges']:
    if i not in G:continue
    v,f=G[i]
    if v[:,2].max()>23.0 and v[:,1].max()<6.14 and v[:,1].min()>3.25 and (p[i].find('color').get('hex')=='503435' or i in g['Deck'] and v[:,2].min()>68.19):
        full.append(i)
print('Deck series',[(i,np.round(G[i][0][:,2].min(),6),np.round(G[i][0][:,2].max(),6)) for i in full if i<400 or i>13050])
t=np.concatenate([top_faces(G[i][0][G[i][1]]) for i in full])
P=B.outline(t)
np.set_printoptions(precision=5,suppress=True)
shell=[]
for g0 in ('Bow Hull','Hull Midbody','Anchor Recesses'):
    for i in g[g0]:
        if i not in G:continue
        v,f=G[i]
        n=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
        if v[:,2].max()<22 or v[:,1].max()<3.25:continue
        shell.append((i,v[f],n))
for z in (24.95,25.057,27.0,27.1,31.,31.1,35.,35.1,39.,39.1,43.,43.1,47.,47.1,50.5,53.,53.1,55.47,57.,58.4985,59.,60.,60.9525,63.18,65.001,66.2205,67.215,67.743,68.,68.12,68.162,68.2,68.2585,68.3025,68.3535,68.38,68.391,68.4):
    xz=get_coordinates(P.intersection(LineString([(-12,z),(12,z)])))
    side=1
    q=np.array([z,z+.00009,z-.00009])
    xx=round(float(xz[:,0].max()),5) if len(xz) else 0
    deck=[]
    y0=-1
    for m in [xx-.00004,0]:
        h=B.exterior(np.c_[[m]*3,q],t[:,:,[1,0,2]],1)
        val=np.max(h)
        if np.isfinite(val):
            deck.append(float(val))
            if y0<0:y0=val
    pts=[]
    for i,tri,n in shell:
        if z<tri[:,:,2].min() or z>tri[:,:,2].max():continue
        tt=tri
        b=tt.reshape(-1,3); a=np.roll(tt,-1,axis=1).reshape(-1,3)
        mask=(a[:,2]-z)*(b[:,2]-z)<0
        a,b=a[mask],b[mask]
        k=a+(b-a)*((z-a[:,2])/(b[:,2]-a[:,2]))[:,None]
        if z in tt[:,:,2]:
            k=np.r_[k,tt.reshape(-1,3)[tt.reshape(-1,3)[:,2]==z]]
        pts.extend((i,*(r[:2])) for r in k if r[0]>=-.001 and r[1]>=y0-.45 and r[0]>=max(-.001,xx-.055))
    if pts:
        pts=np.unique(np.round(np.array(pts),5),axis=0)
        # Print width envelope, top on that envelope and exact vertices from near the upper side.
        co=max(pts[:,1]);wide=pts[pts[:,1]>=co-.04]
        wide=sorted(wide,key=lambda r:r[2])[-6:]
    else:
        wide=[]
    print(z,'X/W',xx,np.round(deck,5),'hull',wide)
print('TIP')
for i,(v,f) in G.items():
    if v[:,2].max()>=68.235 and v[:,1].max()>5.68 and np.any(np.isin(i,g['Deck']+g['Bow Hull']+g['Deck Edges'])):
        print(i,v.round(6).tolist())
