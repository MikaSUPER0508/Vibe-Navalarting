import survey_v40 as S
from build_v39 import N, height, mount_ladder, normal
from scipy.spatial import ConvexHull
import numpy as np
from shapely.geometry import Polygon,box,Point
from shapely.ops import unary_union
B,c,o,m,p,rep=S.B,S.c,S.o,S.m,S.p,S.rep
np.set_printoptions(precision=3,suppress=True)
src=[('midfront458','midfront459'),('midfront263','midfront264'),('midfront265','midfront266'),('midfront252','midfront253'),
     ('midfront444','midfront445'),('midfront446','midfront447'),('midback290','midback291'),('midback288','midback289'),('midback312','midback313')]
geo={}
for i in set(S.g['Upper Screens']+S.g['Deck']):
    if p[i].get('id')=='701' or p[i].get('id')=='0':
        v,f=N.mesh(p[i]); geo[i]=(v,f)
for ids in src:
    t=np.concatenate([c[k] for k in ids]);v=np.unique(t.reshape(-1,3),axis=0)
    print('RUN',ids)
    for y in np.unique(v[:,1]).round(6):
        q=v[abs(v[:,1]-y)<.00001]
        print(y,np.r_[q.min(0)[[0,2]],q.max(0)[[0,2]]],end=' | ')
    print()
    x0,y0,z0=v.min(0);x1,y1,z1=v.max(0)
    for i,(u,f) in geo.items():
        lo=u.min(0);hi=u.max(0)
        if np.any(hi<[x0-.12,y0-.04,z0-.35]) or np.any(lo>[x1+.12,y1+.38,z1+.35]):
            continue
        print(i,p[i].get('id'),p[i].find('color').get('hex'),lo,hi)
print('native mesh dimension')
for k in ('28','791','792','793','794','795','796','797','856','857','858','859','860'):
    v,f=m[k]
    print(k,len(v),v.min(0),v.max(0),np.quantile(v[:,2],[0,.25,.50,.75,.9,1]),np.unique(v[:,1].round(2))[:15])
print('mast broader')
for i,a in p.items():
    pos=B.xyz(a,'position')
    if pos[1]>17 and (9<pos[2]<16 or -24<pos[2]<-18):
        if a.get('id') in ('0','701'):
            v,f=N.mesh(a);lo,hi=v.min(0),v.max(0)
            if (hi-lo)[1]<.4 and a.get('id')=='701':
                continue
            print(i,a.get('id'),a.find('color').get('hex'),lo,hi,rep['added'].get(str(i),''))
        elif a.get('id') not in tuple(str(s) for s in range(800,816)):
            print(i,a.get('id'),pos,B.xyz(a,'rotation'))
print('wire observations')
for k,t in c.items():
    if not (k.startswith(('midfront','midback','bow','stern')) and 2<=len(t)<=16):
        continue
    v=np.unique(t.reshape(-1,3),axis=0); vm=v.mean(0)
    _,_,vtyp=np.linalg.svd(v-vm,full_matrices=False)
    d=(v-vm)@vtyp.T
    span=np.ptp(d,axis=0)
    if span[0]>1.1 and max(span[1:])<.072 and v[:,1].max()>8.5:
        a,b=v[np.argmin(d[:,0])],v[np.argmax(d[:,0])]
        print(k,len(t),a,b,span)
for k,t in o.items():
    if k.startswith('rm163'):
        v=np.unique(t.reshape(-1,3).round(6),axis=0)
        yh=np.unique(v[:,1])
        print(k,list((float(y),v[abs(v[:,1]-y)<.00001].mean(0).tolist()) for y in yh))
