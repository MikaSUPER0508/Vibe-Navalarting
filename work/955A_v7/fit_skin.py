from collections import defaultdict
from itertools import product

import numpy as np

from check_v2 import F
from contact import ProjectedSurface, extrusion


MINIMUM=.003
TOP_LIMIT=.046
BASE=-.016


def samples(v,skin,inside):
    sets=[]
    for mask in (~inside,inside):
        faces=F[np.all(mask[F],axis=1)]
        assert len(faces)==2
        sets.append([(f,*skin.samples(v[f])) for f in faces])
    return sets


def bounds(v,skin,measure):
    depths=skin.sign*v[:,skin.axis]
    return [np.concatenate([w@depths[f]-h for f,w,h in level]) for level in measure]


def violation(v,skin,inside):
    hi,lo=bounds(v,skin,samples(v,skin,inside))
    return max(MINIMUM-hi.min(),hi.max()-TOP_LIMIT,lo.max()+MINIMUM)


def split(v,skin,inside,depth=0):
    measure=samples(v,skin,inside)
    hi,lo=bounds(v,skin,measure)
    if hi.min()>=MINIMUM and hi.max()<=TOP_LIMIT and lo.max()<=-MINIMUM:
        return [v]
    assert depth<4,(v.mean(0),hi.min(),hi.max(),lo.max())
    plane=skin.plane
    bits=(1,2,4)
    direction=max(bits,key=lambda b:np.linalg.norm((v[np.arange(8)^b]-v)[:,plane],axis=1).mean())
    left=np.asarray([i for i in range(8) if i&direction==0])
    right=left|direction
    origin=v[left][:,plane].mean(0)
    way=v[right][:,plane].mean(0)-origin
    d=float(np.linalg.norm(way))
    points=np.concatenate([w@v[f][:,plane] for level in measure for f,w,h in level])
    params=np.unique(np.r_[.23,.38,.5,.62,.77,((points-origin)@way/(d*d)).round(4)])
    edge=min(.37,max(.10,.028/d))
    params=params[(params>=edge)&(params<=1-edge)]
    tests=[]
    for t in params:
        middle=v[left]*(1-t)+v[right]*t
        middle[:,skin.axis]=[skin.sign*(skin.height(p)+(.018 if not inner else -.022))
                            for p,inner in zip(middle[:,plane],inside[left])]
        a,b=v.copy(),v.copy()
        a[right]=b[left]=middle
        va,vb=[violation(c,skin,inside) for c in (a,b)]
        tests.append((max(va,vb),min(va,vb),abs(t-.5),a,b))
    _,_,_,a,b=min(tests,key=lambda row:row[:3])
    return split(a,skin,inside,depth+1)+split(b,skin,inside,depth+1)


def adjust(patches,skin,measurements):
    """Share support vertices before pushing cover and foot to the shell."""
    cells=defaultdict(list)
    nodes=[]
    tolerance=.000025
    adjacent=list(product((-1,0,1),repeat=3))
    refs={}
    sets=[]
    for i,(v,_,_,inside) in patches.items():
        indices=[]
        for j,p in enumerate(v):
            key=np.floor(p/tolerance).astype(int)
            near=[k for delta in adjacent for k in cells[tuple(key+delta)]
                  if np.linalg.norm(p-nodes[k])<tolerance]
            if near:
                k=near[0]
            else:
                k=len(nodes)
                nodes.append(p)
                cells[tuple(key)].append(k)
                sets.append(bool(inside[j]))
            indices.append(k)
        refs[i]=np.asarray(indices)
    pp=np.array(nodes)
    inside=np.asarray(sets)
    heights=np.array([skin.height(v[skin.plane]) for v in pp])
    target=heights+np.where(inside,BASE,.009)
    dense=[([], [], []),([], [], [])]
    for i,ix in refs.items():
        for level,rules in enumerate(measurements[i]):
            ids,weights,heights_at=dense[level]
            for f,w,h in rules:
                ids.extend([ix[f]]*len(w))
                weights.extend(np.maximum(w,0))
                heights_at.extend(h)
    for level,(ids,weights,heights_at) in enumerate(dense):
        ix,w,ref=map(np.asarray,(ids,weights,heights_at))
        norm=(w*w).sum(1)
        direction=-1 if level else 1
        limit=.035 if level==0 else .095
        for _ in range(5):
            gaps=.0045-direction*((target[ix]*w).sum(1)-ref)
            for j in np.argsort(gaps)[::-1]:
                if gaps[j]<=0:
                    break
                diff=.0045-direction*(target[ix[j]]@w[j]-ref[j])
                if diff>0:
                    k=ix[j]
                    fit=target[k]+direction*diff*w[j]/norm[j]
                    target[k]=np.clip(fit,heights[k]-(limit if level else 0),
                                      heights[k]+(0 if level else limit))
    pp[:,skin.axis]=skin.sign*target
    return {i:pp[which] for i,which in refs.items()}
