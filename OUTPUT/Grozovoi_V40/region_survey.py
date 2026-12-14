import contextlib,io
with contextlib.redirect_stdout(io.StringIO()):
    import survey_v40 as S
from build_v39 import N, height, limit_y
from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union
B,c,o,m,p,rep=S.B,S.c,S.o,S.m,S.p,S.rep
np=S.np
np.set_printoptions(precision=4,suppress=True)
def label(i):
    a=p[i];return i,a.get('id'),a.find('color').attrib,[k for k,v in S.g.items() if i in v]
def bb(t):return [x.round(3).tolist() for x in S.bounds(t)]
geom={}
for i,a in p.items():
    xyz=B.xyz(a,'position')
    if xyz[1]>2.5 and xyz[2]>-40 and xyz[2]<35 and (a.get('id') in ('0','701') or a.get('id') in m):
        v,f=B.world_mesh(a,m)
        geom[i]=v[f]
for y,x,z in [(8.3355,0,14.4),(10.5455,0,14.4),(15.792,0,14.42),(22.0185,0,13.065),(24.134,0,12.83),
              (12.725,-1.911,15.34),(12.725,1.911,15.34),(15.2865,0,-19.667),(18.515,0,-19.738),(8.285,0,-29.23)]:
    layers={};others=[]
    for i,t in geom.items():
        lo,hi=S.bounds(t)
        if hi[0]<x-.34 or lo[0]>x+.34 or hi[2]<z-.29 or lo[2]>z+.29 or hi[1]<y-.23 or lo[1]>y+.06:continue
        if hi[1]-lo[1]<.22:
            layers.setdefault(tuple(np.r_[lo[1],hi[1]].round(5)),[]).append(i)
        elif p[i].get('id') not in ('856','857','858','859','860','792','793','795','796'):
            others.append((i,p[i].get('id'),bb(t)))
    print('DECK',y,x,z,[(k,sorted(v)) for k,v in layers.items()],'OTHERS',others)
for x,y,z in [(2.586,8.80,5.4735),(2.586,8.81,-26.41),(.5,15.15,-19.41),(.47,21.91,12.813),(-.372,21.94,12.82),
              (0,6.78,-4.7),(0,15.648,12.732),(.95,13.113,-20.286),(0,18.4,-21.502)]:
    q=np.array([x,y,z]); d=.65
    hits=[]
    print('TARGET',q,'SAVED')
    for i,t in geom.items():
        lo,hi=S.bounds(t)
        if np.any(lo>q+d) or np.any(hi<q-[d,4.5,d]):continue
        ys=height(t,[[x,z]])[0]
        if np.isfinite(ys) and ys<y+.65:
            hits.append((round(float(ys),4),i,p[i].get('id')))
    print(sorted(hits,reverse=True)[:12])
    print('OBJ nearby')
    for k,t in c.items():
        if not k.startswith(('midfront','midback')):
            continue
        lo,hi=S.bounds(t)
        if np.any(lo>q+d) or np.any(hi<q-[d,.7,d]):continue
        f=t[(t[:,:,1].min(1)<y+d)&(t[:,:,1].max(1)>y-.7)&(t[:,:,2].min(1)<z+d)&(t[:,:,2].max(1)>z-d)&
            (t[:,:,0].min(1)<x+d)&(t[:,:,0].max(1)>x-d)]
        if len(f):
            try: ys=height(f,[[x,z]])[0]
            except ValueError: ys=-np.inf
            k0,k1=S.bounds(f)
            print(k,len(f),bb(f),round(float(ys),3))
print('fore yard section')
for k in ['midfront47','midfront218','midfront134','midfront436','midback278','midfront167','midfront168','midback127','midback128']:
    v=np.unique(c[k].reshape(-1,3),axis=0)
    print(k,len(v),v if len(v)<23 else v[::3])

