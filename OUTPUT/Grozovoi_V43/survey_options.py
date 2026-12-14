from pathlib import Path
import sys
sys.path.insert(0,str(Path('OUTPUT/Grozovoi_V42').resolve()))
import build_v42 as model
from build_v42 import *
from itertools import combinations

_,_,p=read(model.BASE)
marks={i for i,q in p.items() if q.find('color').get('hex')=='FF0000'}
volumes=[N.mesh(p[i]) for i in marks|NEIGHBORS]
old=np.concatenate([v[f] for v,f in volumes])
vertices=np.concatenate([v for v,f in volumes])
aft,mid=edge(vertices,START),edge(vertices,MID)
obj=components()['bow0']
fixed=np.unique(np.concatenate([simplify(aft),simplify(mid),NOSE[:,0]]).round(5))
print('fixed levels',fixed)
y=np.linspace(-4.373,-.018,106)
zy=np.interp(y,NOSE[:,0],NOSE[:,2])
grid=np.concatenate([np.c_[y,START+(zy-START)*t] for t in np.linspace(.015,.985,101)])
reference=sample_x(obj,grid[:,0],grid[:,1])
old_x=sample_x(old,grid[:,0],grid[:,1])
_,_,v42=read(model.MODEL)
report=json.loads((model.D/'Verification.json').read_text())
t42=np.concatenate([v[f] for i in report['rebuilt_ids'] for v,f in [N.mesh(v42[i])]])
print('V41/V42 errors',*[np.quantile(abs(sample_x(t,grid[:,0],grid[:,1])-reference),[.5,.95,.99,1]).round(5).tolist() for t in (old,t42)])

def make(levels,first,second):
    y2=np.where(levels>-1.7325,levels+(levels+1.7325)/1.7325*WATERLINE_ZERO,levels)
    a=np.c_[np.interp(levels,aft[:,0],aft[:,1]),levels,np.full(len(levels),START)]
    b=np.c_[np.interp(levels,mid[:,0],mid[:,1]),levels,np.full(len(levels),MID)]
    c=np.c_[np.interp(levels,NOSE[:,0],NOSE[:,1]),y2,np.interp(levels,NOSE[:,0],NOSE[:,2])]
    def loc(row):
        return sample_x(obj,row[:,1],row[:,2])
    sections=[a]
    for u,v,ts in ((a,b,first),(b,c,second)):
        for t in (*ts,1.):
            row=u*(1-t)+v*t
            if t<1.:
                row[:,0]=loc(row)+(1-t)*(u[:,0]-loc(u))+t*(v[:,0]-loc(v))
            sections.append(row)
    tris=[]
    field=[]
    for a,b in zip(sections,sections[1:]):
        for j in range(len(levels)-1):
            face=np.r_[b[j:j+2],a[j:j+2]]
            tris.extend(face[[[1,0,3],[3,0,2]]])
            field.extend((face[[[0,1,2],[2,1,3]]],))
    return np.asarray(tris)

simple_collections=[(),(-.41,),(-.41,-3.30),(-.41,-2.67557),(-.41,-2.67557,-3.30),(-.41,-3.30,-2.65),(-.41,-3.70,-2.65)]
options=[]
for extra in simple_collections:
    rows=np.unique(np.r_[fixed,extra])
    for af,fo in [((),(.43,)),((.35,),()),((.42,),(.45,)),((.53,),(.53,)),((.60,),(.40,)),((.28,),(.67,)),((.30,),(.50,)),((.67,),(.52,))]:
        t=make(rows,af,fo)
        n=(len(rows)-1)*(2+len(af)+len(fo))
        x=sample_x(t,grid[:,0],grid[:,1])
        errors=np.quantile(abs(x-reference),[.5,.95,.99,1])
        options.append((float(errors[1]+errors[3]*.3),n,extra,af,fo,errors.round(6).tolist(),float(abs(x-old_x).max())))
for nmax in (48,56,64):
    print(nmax,*sorted(x for x in options if x[1]<=nmax)[:5],sep='\n')
