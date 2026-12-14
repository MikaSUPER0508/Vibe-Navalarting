from verify_hull import *
from loft import profile,limits,deck_raw
from itertools import product
from scipy.spatial import cKDTree

import numpy as np

def segment_distance(q,segments):
    a=segments[:,0];ab=segments[:,1]-a
    l=np.einsum('ij,ij->i',ab,ab)
    qq=q[:,None,:]-a
    t=np.einsum('pqj,qj->pq',qq,ab)/np.maximum(l,1e-24)
    d=np.linalg.norm(qq-np.clip(t,0,1)[:,:,None]*ab,axis=2)
    return d.min(1)
def sample(seg):
    return np.concatenate([a+(b-a)*np.linspace(0,1,max(2,int(np.linalg.norm(b-a)/.013)))[:,None] for a,b in seg])
def boundary(t,z,period):
    seg,_=cut(t,z+period)
    r=seg[:,:,:2]
    r=r[np.linalg.norm(r[:,1]-r[:,0],axis=1)>1e-6]
    return r
ht,hc,hg,hv,ids,hi=basic(OUT/NAME)
for z,sgn in [(AFT,-1),(FORE,1)]:
    source=boundary(T,z,sgn*1e-5)
    oldend=np.isin(hg,['甲板','反曲艉底与艉封口','艏柱与锚窝','舷侧锚窝'])
    central=np.isin(hg,['甲板','船壳放样'])
    end=boundary(ht[oldend],z,sgn*1e-5)
    center=boundary(ht[central],z,-sgn*1e-5)
    q=sample(source)
    e_end=segment_distance(q,end);e_center=segment_distance(q,center)
    for name,e in [('end',e_end),('center',e_center)]:
        print(z,name,np.percentile(e,[50,95,99,100]),'n>1mm',sum(e>.001))
        b=np.argsort(e)[-15:][::-1]
        print(np.c_[q[b],e[b]].round(6))

