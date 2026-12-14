
from refit_v21 import *
from verify_v18 import intersection_mask
_,out,gg=R.read(OUT)
build=json.loads((D/'Build.json').read_text('utf8'))
nb={i:R.geom(p) for i,p in out.items()}
def shell(ps,gs,names):
    return np.concatenate([triangles_for(ps,gs[g]) for g in names])
def sectional(p,z,ys,sign):
    t=p[(p[:,:,2].min(1)<z+.001)&(p[:,:,2].max(1)>z-.001)]
    return exterior(np.c_[ys,np.full(len(ys),z)],t,sign)
def joint(t,z,yl,yh):
    ys=np.linspace(yl,yh,300)
    l,r=[sectional(t,z+e,ys,1) for e in (-1.e-5,1.e-5)]
    ok=np.isfinite(l)&np.isfinite(r)
    d=abs(l[ok]-r[ok])
    if not len(d): return (0,0,0)
    m=int(d.argmax())
    return (len(d),float(d[m]),float(ys[ok][m]))
def scene_check():
    names=('Stern Hull','Deck Edges')
    sb=shell(ps,gs,names);sa=shell(out,gg,names)
    print('aft joints')
    for z in (-52,-53.75,-55.5,-58.4985,-61.6,-64.7,-64.9995,-66.3525):
        print(z,joint(sb,z,.33,3.542),joint(sa,z,.33,3.542))
    yb=shell(ps,gs,('Hull Midbody','Bow Hull'));ya=shell(out,gg,('Hull Midbody','Bow Hull'))
    print('yellow joins')
    for z in (27,31,33,35,37,39,41,43,47,50.5,51.75,53,55.47):
        print(z,joint(yb,z,1.08,4.6),joint(ya,z,1.08,4.6))
    co,cross=scan(out,gg);print('overlap',dict(co),dict(cross))
    print('blue retained',[(i,i in out) for i in blue if i not in OLD_STERN])
    def rope():
        for label,e in ARMOR_DOC['ducts'].items():
            frame=A.H.make_frame(e['origin'],e['axis']);r=e['outer_radius']*.85*.9
            ab=np.linspace(-r,r,23);uv=np.array(np.meshgrid(ab,ab)).reshape(2,-1).T
            uv=uv[np.linalg.norm(uv,axis=1)<=r]
            ends=[A.H.local(np.array(c['surface_rim']),frame) for c in e['collars']]
            lo,hi=ends[0][:,2].min()-.025,ends[1][:,2].max()+.025
            for m, box, data, gr in [('old',ps,mesh,gs),('new',out,nb,gg)]:
                for i,p in box.items():
                    if i in gr['Bow Anchors'] or p.get('id') in ('1194','894'):continue
                    v,f=data[i];w=A.H.local(v,frame)
                    if np.any(w.max(0)<[-r,-r,lo]) or np.any(w.min(0)>[r,r,hi]):continue
                    hit=intersection_mask(uv,w[f],lo,hi)
                    if hit.any():
                        print('bore',label,m,i,int(hit.sum()))
    rope()
if __name__=='__main__':scene_check()

