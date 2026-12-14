from components import *
import hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'petro_v20_windows'))
from textures import load, render_src
from preview import render,font
from PIL import Image,ImageDraw
from probe import sha256

def bank(which=1):
    side=M*[which,1,1]
    crop=candid(side,[3.942,12.920,8.9],[4.245,14.324,15.325])
    comps=connected(crop)
    regular=[g for g in comps if len(g)==12 and g[:,:,1].min()<13.7]
    end=candid(side,[2.98,12.92,14.93],[4.29,14.325,15.32])
    turn=[g for g in connected(end) if len(g)==16]
    regular.extend(g for g in connected(end) if len(g)==12 and 3.50<g[:,:,0].min()<3.51)
    aft=candid(side,[2.98,12.92,9.52],[4.29,14.325,9.7])
    ends=[g for g in connected(aft) if len(g)>20]
    assert len(regular)==9 and len(turn)==len(ends)==1
    boundary=np.asarray([13.983,14.0835,14.1825,14.283])
    folds=comps[0][np.all(np.min(abs(comps[0][:,:,1,None]-boundary),axis=2)<1e-6,axis=1)]
    return folds,turn[0],regular,ends[0]

def view_source(marked):
    obj=load()
    z,p=obj
    T,UV,part,mat=[p[k] for k in ('t','uv','part','mat')]
    use=clip(T,[-5.8,11.2,8.1],[5.8,16.7,16.7])
    orient=(-.76,.56,.64)
    center=np.array([-3.6,13.95,12.24])
    if not marked:
        return render_src(z,T[use],UV[use],mat[use],(1340,530),orient,center,157)[0]
    fold,turn,ribs,ends=bank()
    pts=[fold,turn,*ribs,ends]
    keyed=lambda a:{tuple(sorted(tuple(x.round(6)) for x in t)) for t in a}
    orange=keyed(np.concatenate([fold,turn]))
    blue=keyed(np.concatenate(ribs))
    ends=keyed(ends)
    mask=clip(M,[-5.7,11.9,8.2],[-1.5,16.8,16.5])
    t=M[mask]
    colors=[];ids=[]
    for a in t:
        k=next(iter(keyed([-a*np.array([1,-1,-1])])) )
        col,i=((240,152,72),2) if k in orange else ((108,200,228),3) if k in blue else ((159,178,190),4) if k in ends else ((131,150,164),1)
        colors.append(col);ids.append(i)
    return render(t,np.asarray(colors),np.asarray(ids),(1340,530),orient,center,157)[0]

def measure():
    for sign in (1,-1):
        fold,turn,ribs,ends=bank(sign)
        print(sign,len(fold),len(turn),len(ribs),len(ends))
        print('rib stations',sorted((np.min(r[:,:,2]),np.max(r[:,:,2])) for r in ribs))
    _,_,by,gs=read_parts(V21)
    ids=[15579,15594,63,15593,16796,16797]
    for i in ids:
        p=by[i]
        v,f=ng.mesh(p)
        print(i,np.round(v,6).tolist())
    print('hash',sha256(V21.read_bytes()).hexdigest())

if __name__=='__main__':
    measure()
    for marked in (False,True):
        view_source(marked).save(D/f'localized_{marked}.png')

