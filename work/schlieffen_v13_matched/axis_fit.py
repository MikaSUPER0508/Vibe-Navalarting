import numpy as np
from itertools import product
from base import *
from edit import unit

def fit(path):
    j=json.loads((HERE/"build.json").read_bytes())
    _,p,g,m=read_full(path)
    op=j["openings"][0]
    a,b=np.array(op["axis"])
    span=np.linalg.norm(b-a)
    lo,hi=np.minimum(a,b)-1.3,np.maximum(a,b)+1.3
    t=np.concatenate([v[f] for v,f in m.values() if np.all(v.max(0)>=lo) and np.all(v.min(0)<=hi)])
    lo,hi=np.minimum(a,b)-.45,np.maximum(a,b)+.45
    t=t[((t.max(1)>=lo)&(t.min(1)<=hi)).all(1)]
    n0=ng.rotation(p[op["exterior"]].find("rotation"))[:,[0,2]]
    n1=ng.rotation(p[op["deck_end"]].find("rotation"))[:,[0,2]]
    best=None
    for da,db,ea,eb in sorted(product((0.,.07,-.07,.14,-.14), (0.,.07,-.07,.14,-.14),
                                     (0.,.10,-.10,.20,-.20), (0.,.12,-.12,.24,-.24)),
                              key=lambda v:sum(x*x for x in v)):
        A=a+n0@np.array([da,db])
        B=b+n1@np.array([ea,eb])
        u=unit(B-A)
        x=unit(np.array([1.,0.,0.])-u*u[0])
        y=np.cross(u,x)
        nHit=0
        for angle in np.linspace(0,2.*np.pi,16,endpoint=False):
            origin=A-u*.35+.099*(x*np.cos(angle)+y*np.sin(angle))
            hits=ng.ray_hits(origin,u,t)
            if (hits<span+.55).any():
                nHit+=1
        if best is None or nHit<best[0]:
            best=(nHit,[da,db,ea,eb],A,B)
            print("best",best,flush=True)
        if nHit==0:
            break
    return best

if __name__=="__main__":
    fit(CANDIDATE)

