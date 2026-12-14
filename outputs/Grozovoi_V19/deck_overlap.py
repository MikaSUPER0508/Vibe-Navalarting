import numpy as np
from collections import defaultdict
from refit_v19 import A, area, intersect, panel_height

def deck_exposed(source,groups):
    cand=[]
    for n in ('Deck','Deck Edges','Stern Hull','Bow Hull','Hull Midbody'):
      for i in groups[n]:
        p=source[i]
        if p.get('id')!='701':continue
        v,f=A.geom(p)
        if v[:,1].max()<3.19:continue
        t=v[f];normal=A.B.unit(A.B.normal(t));use=(normal[:,1]>.60)&(t[:,:,1].mean(1)>3.2)
        cand.extend((i,n,p.find('color').get('hex'),q) for q in t[use])
    return cand
def scan(source,groups):
    cand=deck_exposed(source,groups);n=len(cand)
    tris=np.asarray([k[3] for k in cand])
    xy=tris[:,:,[0,2]];lo=xy.min(1);hi=xy.max(1)
    nx=A.B.unit(A.B.normal(tris))
    y=tris[:,:,1]
    found=defaultdict(float)
    crosses=defaultdict(float)
    for i in range(n):
        a,ga,co,p=cand[i]
        if ga not in ('Deck','Deck Edges'):continue
        hit=np.flatnonzero(np.all((lo<hi[i]-1e-6)&(hi>lo[i]+1e-6),axis=1)&
                           (y.min(1)<y[i].max()+.005)&(y.max(1)>y[i].min()-.005)&
                           (nx@nx[i]>.86)&(np.arange(n)>i))
        for j in hit:
            b,gb,cb,q=cand[j]
            if b==a or (ga!='Deck' and gb!='Deck'):continue
            poly=intersect(xy[i],xy[j]);ar=area(poly)
            if ar<2e-5:continue
            ss=panel_height(p,poly)-panel_height(q,poly)
            key=(min(a,b),max(a,b))
            if max(abs(ss))<=.001:found[key]+=ar
            if min(ss)<-.0008 and max(ss)>.0008:crosses[key]+=ar
    return found,crosses
