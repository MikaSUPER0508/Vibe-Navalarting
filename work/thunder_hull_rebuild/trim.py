from survey import T,V,C,cut,D
from meshops import normal,unit,compact,edge_faces,pair_faces
from build import label_hull
import numpy as np
from collections import Counter
from shapely.geometry import Polygon

AFT=-30.0
FORE=58.2
TOP=2.8
KEEL=-4.38

def clip(poly,axis,s,positive):
    if not len(poly):return poly
    out=[]
    for a,b in zip(np.roll(poly,1,axis=0),poly):
        da=(a[axis]-s)*(1 if positive else -1)
        db=(b[axis]-s)*(1 if positive else -1)
        if (da>=0)!=(db>=0):
            p=a+(b-a)*(da/(da-db))
            p[axis]=s
            out.append(p)
        if db>=0:out.append(b)
    return np.asarray(out)

def residual_faces(t):
    out=[]; origins=[]
    for i,tri in enumerate(t):
        aft=clip(tri,2,AFT,False)
        fore=clip(tri,2,FORE,True)
        middle=clip(clip(clip(tri,2,AFT,True),2,FORE,False),1,TOP,True)
        for piece in (aft,fore,middle):
            for j in range(1,len(piece)-1):
                out.append(piece[[0,j,j+1]])
                origins.append(i)
    return np.array(out),np.array(origins)

def unique_rows(p):
    return np.unique(np.round(p,8),axis=0)

def top_knots():
    seg,_=cut(T,TOP,1)
    q=seg[(seg[:,:,0].mean(1)>0)&(seg[:,:,2].max(1)>AFT)&(seg[:,:,2].min(1)<FORE)]
    vals=np.unique(np.r_[AFT,FORE,np.clip(q[:,:,2].ravel(),AFT,FORE)].round(8))
    return q,vals

if __name__=='__main__':
    t,i=residual_faces(T)
    v,f,_=compact(t.reshape(-1,3),np.arange(t.size//3).reshape(-1,3))
    lab=label_hull(v,f)
    print('raw',len(T),'residual',len(f),'array',Counter(lab),'pairs',len(pair_faces(v,f,lab)))
    print('edge ownership',Counter(map(len,edge_faces(f).values())))
    p=[v[list(k)] for k,x in edge_faces(f).items() if len(x)==1]
    print('boundary',len(p),'long',sum(np.linalg.norm(q[0]-q[1])>.1 for q in p))
    seg,z=top_knots();print('knots',len(z),z)
    for q in [AFT,FORE]:
        s,_=cut(T,q)
        print('section',q, np.unique(np.round(s.reshape(-1,3)[:,1],5)))

