from survey_v41 import *
from build_v37 import top_faces
from shapely.geometry import LineString
from shapely import get_coordinates

def view():
    _,ship,p=read(BASE);g=group_ids(ship)
    G={i:N.mesh(a) for i,a in p.items() if a.get('id') in ('0','701')}
    def col(i):return p[i].find('color').get('hex')
    def hull_filter(i):
        v=G[i][0]; return v[:,1].max()>2.75
    shell=np.concatenate([G[i][0][G[i][1]] for k in ('Hull Midbody','Bow Hull','Stern Hull','Anchor Recesses') for i in g[k] if i in G and hull_filter(i)])
    wood=np.concatenate([top_faces(G[i][0][G[i][1]]) for i in g['Deck'] if i in G and col(i)=='503435'])
    # Each strip uses a transverse pair of top corners and a lower seat.
    def distances(pts,tri):
        lo,hi=pts.min(0),pts.max(0)
        t=tri[np.all((tri.min(1)<=hi+.24)&(tri.max(1)>=lo-.24),axis=1)]
        if not len(t):return np.array([np.inf]*len(pts))
        origin=t[:,0]
        d=np.roll(t,-1,axis=1)-t
        n=np.cross(d[:,0],d[:,1])
        ns=np.linalg.norm(n,axis=1)
        good=ns>1.e-10; t,d,n,ns=t[good],d[good],n[good],ns[good]
        if not len(t):return np.array([np.inf]*len(pts))
        n=n/ns[:,None]
        q=pts[:,None,:]-t[:,0]
        r=np.einsum('pti,ti->pt',q,n)
        inside=(np.einsum('ptei,ti->pte',np.cross(d,(pts[:,None,None,:]-t[None])),n)>-1.e-10).all(2)
        u=pts[:,None,None,:]-t
        denom=np.einsum('tei,tei->te',d,d)
        aa=np.einsum('ptei,tei->pte',u,d)/np.maximum(denom,1e-14)
        nearest=np.linalg.norm(u-np.clip(aa,0,1)[...,None]*d,axis=-1).min(2)
        return np.where(inside,np.abs(r),nearest).min(1)
    global dist
    dist=distances
    for sign in (-1,1):
        print('SIDE',sign)
        ids=[]
        for i in dict.fromkeys([*g['Deck Edges'],8,31]):
            if i not in G or col(i) not in ('FF0000','17202B','596C80','788994'):continue
            v,f=G[i]
            if v[:,0].mean()*sign<=0 or np.ptp(v[:,2])<.15 or v[:,1].min()<2.8 or v[:,1].max()>6.2 or min(abs(v[:,0]))<.018:
                continue
            ids.append(i)
        for i in sorted(ids,key=lambda i:G[i][0][:,2].min()):
            v,f=G[i]
            zlo,zhi=v[:,2].min(),v[:,2].max()
            lo=np.flatnonzero(abs(v[:,2]-zlo)<.00002)
            hi=np.flatnonzero(abs(v[:,2]-zhi)<.00002)
            if len(lo)!=4 or len(hi)!=4:continue
            outer=[]
            inner=[]
            for inds in (lo,hi):
                s=inds[np.argsort(v[inds,0]*sign)]
                outer.append(v[s[-2:]][np.argmin(v[s[-2:],1])])
                inner.append(v[s[:2]][np.argmax(v[s[:2],1])])
            print('%6d [%8.4f,%8.4f] '%(i,zlo,zhi), 'O',np.array(outer).round(5).tolist(), 'I',np.array(inner).round(5).tolist(),
                  [np.round(np.r_[distances(np.linspace(*outer,13)+[0,0,d],shell).max(),
                                       distances(np.linspace(*inner,13)+[0,0,d],wood).max()],4).tolist()
                   for d in (0,-.1,.1)], 'flags',p[i].get('ignorePhysics'))
if __name__=='__main__':view()
