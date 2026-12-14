import contextlib,io
with contextlib.redirect_stdout(io.StringIO()):
    from diagnose_v40 import *
np.set_printoptions(precision=4,suppress=True)
def zhits(x,y,z):
    pts=np.array([x,y])
    out=[]
    for j,t in G.items():
        if p[j].get('id') not in ('0','701') or j not in old:
            continue
        lo,hi=bb[j]
        if np.any(pts<lo[:2]) or np.any(pts>hi[:2]) or hi[2]<z-1.1 or lo[2]>z+1.1:
            continue
        for direction in (-1.,1.):
            q=t[:,:, [2,0,1]]
            if not np.any(np.abs(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])[:,0])>1e-11):
                continue
            value=B.exterior(pts[None,:],q,direction)[0]*direction
            if abs(z-value)<1.1 and np.isfinite(value):
                out.append((round(float(value),4),j))
    return sorted(set(out))
for h,x,z in [(8.79,.195,14.513),(9.57,.195,14.513),(10.15,.195,14.513),(11.08,.195,14.53),(13.22,.195,14.528),(15.24,.195,14.527),
              (6.55,.195,-18.917),(8.91,.195,-19.142),(11.32,.195,-19.37),(13.21,.195,-19.549),(14.79,.195,-19.699),
              (16.42,.196,-19.884),(17.70,.196,-19.884),(7.17,.195,-29.128),
              (11.46,1.717,15.214),(12.25,2.10,15.214)]:
    print(x,h,z,zhits(x,h,z))
for a in rec['aerials']['wire_runs']:
    hit=[]
    i=a['id']
    for loc in ('a','b'):
        end=np.asarray(a[loc]); near=[]
        for j,t in G.items():
            if j==i or p[j].get('id') not in ('701','0'):
                continue
            if np.any(end<bb[j][0]-.014) or np.any(end>bb[j][1]+.014):continue
            if np.any(np.linalg.norm(VB[j]-end,axis=1)<.03):
                near.append(j);continue
            co=intersections(G[i],G[j])
            if len(co) and np.any(np.linalg.norm(co-end,axis=1)<.06):
                near.append(j)
        hit.append(near)
    print(a['source'],a['id'],hit)
