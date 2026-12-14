
from refit_v22 import *
from verify_v19 import mesh as cat,local_distance
from verify_v18 import duct_checks,shell_meshes,intersection_mask
from validate_v8 import exterior
from deck_overlap import scan
from keel_v22 import ZA,ZB,YTOP
from decks_v22 import AFT_MAP
_,nw,ng=R.read(OUT)
v1={i:R.geom(p) for i,p in nw.items()}
job=json.loads((D/'Build.json').read_text('utf8'))

def surfaces(parts,groups,names):
    return np.concatenate([cat(parts,groups[name]) for name in names])
def steps(t,z,ys,sign,space='side'):
    a=[]
    for dz in (-.000008,.000008):
        a.append(exterior(np.c_[ys,np.full(len(ys),z+dz)],t,sign))
    both=np.isfinite(a[0])&np.isfinite(a[1])
    e=abs(a[0][both]-a[1][both])
    return (int(both.sum()),float(e.max()),float(ys[both][e.argmax()]),int((np.isfinite(a[0])^np.isfinite(a[1])).sum()))

def inspect():
    co,cross=scan(nw,ng)
    print('overlaps',dict(co),dict(cross))
    print('small keel',[(i,round(N.volume(*v1[i]),4)) for i in job['keel']['new'] if N.volume(*v1[i])<.02])
    before=surfaces(ps,gs,('Stern Hull',))
    after=surfaces(nw,ng,('Stern Hull',))
    for z in (ZA,-63.8985,-62.5,-60.7125,-58.4985,-55.5,ZB):
        y=np.linspace(-3.25,.12499,521)
        print('keel Z',z,steps(before,z,y,1),steps(after,z,y,1),steps(after,z,y,-1))
    z=np.linspace(ZA+.00003,ZB-.00003,1601)
    top=after[(after[:,:,2].max(1)>=ZA)&(after[:,:,2].min(1)<=ZB)&
              (after[:,:,1].max(1)>=YTOP-.0001)&(after[:,:,1].min(1)<=YTOP+.0001)]
    for sign in (1,-1):
        a=exterior(np.c_[np.full(len(z),YTOP-1e-5),z],top,sign)
        c=exterior(np.c_[np.full(len(z),YTOP+1e-5),z],top,sign)
        e=abs(a-c)
        print('waterline',sign,int(np.isfinite(e).sum()),np.nanmax(e),z[np.nanargmax(e)])
    print('bad ABCD',[(i,N.volume(v,f)) for i,(v,f) in v1.items() if nw[i].get('id')=='701' and
       (B.normal(v[N.F[:2]]).sum(0)[2]<=0 or v[:4,2].mean()<=v[4:,2].mean() or N.volume(v,f)<=1e-9)])
    deck=surfaces(nw,ng,('Deck','Deck Edges'))[:,:,[1,0,2]]
    orig=surfaces(ps,gs,('Deck','Deck Edges'))[:,:,[1,0,2]]
    for r0 in job['bow_deck']['frames'][0:-1]:
        z,x=r0['z'],r0['outer']
        for label,t in [('base',orig),('new',deck)]:
            print('deck',label,z,steps(t,z,np.linspace(-x+.0002,x-.0002,301),1))
    for label,d in L.ARMOR_DOC['ducts'].items():
        g=ng['Bow Anchors'];e=d
        frame=A.H.make_frame(e['origin'],e['axis']);r=e['outer_radius']*.85*.9
        ab=np.linspace(-r,r,23);uv=np.array(np.meshgrid(ab,ab)).reshape(2,-1).T
        uv=uv[np.linalg.norm(uv,axis=1)<=r]
        ends=[A.H.local(np.array(c['surface_rim']),frame) for c in e['collars']]
        lo,hi=ends[0][:,2].min()-.025,ends[1][:,2].max()+.025
        for tag,dd,mp in [('input',ps,mesh),('output',nw,v1)]:
            for i,p in dd.items():
                if i in g or p.get('id') in ('1194','894'):continue
                v,f=mp[i];w=A.H.local(v,frame)
                if np.any(w.max(0)<[-r,-r,lo]) or np.any(w.min(0)>[r,r,hi]):continue
                hit=intersection_mask(uv,w[f],lo,hi)
                if hit.any():print('bore',tag,label,i,int(hit.sum()))
if __name__=='__main__':inspect()

