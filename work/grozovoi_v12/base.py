from pathlib import Path
import sys,copy,json
import numpy as np
D=Path(__file__).resolve().parent
P=D.parents[1]
sys.path.insert(0,str(D.parent/'grozovoi_v10'))
import build_v10 as V10
from build_v10 import R,B,N,T,ET,read
from validate_v8 import exterior
from rim import distance
INPUT=D/'input'/'Grozovoi_V11.na'
OUT=P/'outputs'/'Grozovoi_V12'
MODEL=OUT/'Grozovoi_V12.na'

def geom(p):
    return R.actual(p)

def plate_faces(p):
    v,f=geom(p)
    # The original shell prisms have one thin direction. Identify the exterior
    # quad by evaluating both faces against the original source surface.
    if p.get('id')!='701':return None
    widths=[]
    for k in (1,2,4):
        ids=np.array([i for i in range(8) if not i&k])
        d=v[ids^k]-v[ids];m=d.mean(0)
        widths.append((float(np.linalg.norm(m)+np.linalg.norm(d-m,axis=1).mean()),k))
    _,axis=min(widths)
    faces=[pair for pair in f.reshape(6,2,3) if np.all((pair&axis)==(pair[0,0]&axis))]
    if len(faces)!=2:return None
    filt=np.all((T.max(1)>=v.min(0)-.14)&(T.min(1)<=v.max(0)+.14),axis=1)
    src=T[filt]
    if not len(src):return None
    def error(pair):return distance(np.r_[v[pair].reshape(-1,3),v[pair].mean(1)],src).mean()
    return min(faces,key=error)

def load_surfaces():
    _,p,g=read(INPUT)
    jobs={}
    # Match the two foredeck chain openings, two outer hawse pockets and the
    # counter stern aperture in their own side projections.
    groups={i:k for k,ids in g.items() for i in ids}
    for i,part in p.items():
        if i<5000 or part.get('id')!='701':continue
        v,f=geom(part);a,b=v.min(0),v.max(0)
        if b[2]>54.9 or (a[2]<-64.3 and abs(v[:,0]).min()<1.5):
            ff=plate_faces(part)
            if ff is not None:jobs[i]=(groups[i],v,ff)
    return p,g,jobs

if __name__=='__main__':
    p,g,jobs=load_surfaces()
    for title,lower,upper in [('deck',[.55,4.8,58.70],[2.75,5.88,60.85]),('side',[.52,3.2,60.15],[2.9,5.28,62.85]),('stern',[-.61,1.02,-66.15],[.61,2.50,-65.30])]:
        lo,hi=np.array(lower),np.array(upper)
        print(title)
        for i,(group,v,ff) in jobs.items():
            q=v[ff];a=q.min((0,1));b=q.max((0,1));c=q.mean((0,1))
            if np.all((a<hi)&(b>lo)):
                # diagnostics for small, nearby feature panels
                if (np.all((c>lo)&(c<hi)) or np.linalg.norm(b-a)<1.25):
                    print(i,group,a.round(3),b.round(3),B.unit(B.normal(q)).mean(0).round(2))

