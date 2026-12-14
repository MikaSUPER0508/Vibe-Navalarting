from pathlib import Path
import sys
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V31'))
from build_v31 import R,S,N,V,A,ET,np,json
from build_v27 import input_tree, mesh_obj
from rails_v28 import exterior
import build_v1 as BV
PATH = Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Grozovoi_V31_Livery_Compact.na'
BASE=D/'input_live_V31_Livery_Compact.na'
_,part,groups=R.read(BASE)
geo=V.cat(part,[i for name in ('Deck','Upper Screens','Deck Edges') for i in groups[name] if part[i].get('id') in ('0','701')])
normal=lambda v: np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
def show_inventory():
    print('source weapons:')
    for name in input_tree.files:
        if not name.startswith(('rgm','rga','rgt')):
            continue
        mesh=mesh_obj(name)
        v=np.unique(mesh.reshape(-1,3).round(6),axis=0)
        lo,hi=v.min(0),v.max(0)
        normal_y=normal(mesh)[:,1]
        lowest=v[v[:,1]<lo[1]+.10]
        circles=[] 
        ys, cnt=np.unique(v[:,1].round(4),return_counts=True)
        for y in sorted(ys[np.argsort(cnt)[-4:]]):
            ring=v[np.abs(v[:,1]-y)<.0001]
            circles.append([y,len(ring),((ring.max(0)+ring.min(0))*.5)[[0,2]].round(4).tolist(),np.ptp(ring,axis=0)[[0,2]].round(4).tolist()])
        print(name,'aabb',lo.round(4).tolist(),hi.round(4).tolist(),'base',((lowest.min(0)+lowest.max(0))*.5).round(5).tolist(),'span',np.ptp(lowest,axis=0).round(4).tolist(),'rings',circles,flush=True)
    print('main mesh keys',Counter(''.join(x for x in k if not x.isdigit()) for k in BV.C))
    print('original relevant surfaces:')
    for name in BV.C:
        if not name.startswith(('mid','bow','stern')):
            continue
        v=BV.V[BV.C[name]]
        if len(v)<5 or v[:,:,1].max()<4.75: continue
        n=normal(v)
        unit=n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-10)
        sel=(unit[:,1]>.75)&(v[:,:,1].mean(1)>3.95)
        thin=n[sel,1].sum()*.5
        if thin<.38:continue
        sm=v[sel]
        q=sm.mean(1)
        look=geo[np.all(geo.max(1)>=sm.min((0,1))-.05,axis=1)&np.all(geo.min(1)<=sm.max((0,1))+.05,axis=1)]
        if len(look):
            # Compare both sides of the actual level to reject absent or displaced surfaces.
            dist=A.H.distance(q,look)
        else:
            dist=np.full(len(q),999.)
        area=n[sel,1]*.5
        far=dist>.14
        print(name,len(v),round(float(thin),2), 'missing',round(float(area[far].sum()),2),
              'overall',v.min((0,1)).round(3).tolist(),v.max((0,1)).round(3).tolist(),
              'up faces',sm.min((0,1)).round(3).tolist(),sm.max((0,1)).round(3).tolist(),
              'level distribution',[(float(t),round(float(area[np.around(q[:,1],1)==t].sum()),2))
                                    for t in sorted(set(np.around(q[:,1],1))) if area[np.around(q[:,1],1)==t].sum()>.3],flush=True)

if __name__=='__main__': show_inventory()

