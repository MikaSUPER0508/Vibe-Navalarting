from pathlib import Path
import sys
sys.path.insert(0,str(Path('OUTPUT/Grozovoi_V42').resolve()))
from build_v42 import *
from scipy.optimize import linprog
from itertools import product

g=read(BASE)[2]
ids={i for i,q in g.items() if q.find('color').get('hex')=='FF0000'}|NEIGHBORS
verts=np.concatenate([N.mesh(g[i])[0] for i in ids])
aft,mid=edge(verts,START),edge(verts,MID)
source=components()['bow0']
fixed=np.unique(np.concatenate([simplify(aft),simplify(mid),NOSE[:,0]]).round(5))

def trial(extras,af,fo,mode):
    levels=np.unique(np.r_[fixed,extras])
    n=len(levels)
    fore_y=np.where(levels>-1.7325,levels+(levels+1.7325)/1.7325*WATERLINE_ZERO,levels)
    a=np.c_[np.interp(levels,aft[:,0],aft[:,1]),levels,np.full(n,START)]
    b=np.c_[np.interp(levels,mid[:,0],mid[:,1]),levels,np.full(n,MID)]
    c=np.c_[np.interp(levels,NOSE[:,0],NOSE[:,1]),fore_y,np.interp(levels,NOSE[:,0],NOSE[:,2])]
    def x_at(u):return sample_x(source,u[:,1],u[:,2])
    def intermediate(u,v,f):
        row=u*(1-f)+v*f
        row[:,0]=x_at(row)+(1-f)*(u[:,0]-x_at(u))+f*(v[:,0]-x_at(v))
        return row
    v=np.vstack([a,intermediate(a,b,af),b,intermediate(b,c,fo),c])
    vars=np.r_[n:2*n,3*n:4*n]
    D1=np.array([[1,0,3],[3,0,2]])
    D2=np.array([[0,1,2],[2,1,3]])
    mats={}; targets={}
    for k,j in product(range(4), range(n-1)):
        q=np.array([(k+1)*n+j,(k+1)*n+j+1,k*n+j,k*n+j+1])
        xy=v[q,1:]
        steps=np.linspace(.02,.98,15)
        r,s=np.array(list(product(steps,steps))).T
        queries=(1-r[:,None])*(xy[2]+s[:,None]*(xy[3]-xy[2]))+r[:,None]*(xy[0]+s[:,None]*(xy[1]-xy[0]))
        val=x_at(np.c_[np.zeros(len(queries)),queries])
        for k2,f in enumerate([D1,D2]):
            rows=np.zeros((len(queries),len(v)))
            for t in f:
                d=xy[t]
                A=np.c_[d,np.ones(len(t))]
                weights=np.c_[queries,np.ones(len(queries))]@np.linalg.inv(A)
                take=(weights>=-1e-9).all(1)
                rows[np.ix_(take,q[t])]=weights[take]
            assert np.max(abs(rows.sum(1)-1))<1e-6
            mats[k,j,k2]=rows
            targets[k,j,k2]=val
    choose={}
    curr=v[:,0].copy()
    for iteration in range(3):
        for k,j in product(range(4), range(n-1)):
            metric=[]
            for k2 in (0,1):
                d=abs(mats[k,j,k2]@curr-targets[k,j,k2])
                metric.append(np.max(d)+np.mean(d)*.6)
            choose[k,j]=int(metric[1]<metric[0]) if mode else 0
        A=np.concatenate([mats[k,j,k2] for (k,j),k2 in choose.items()])
        truth=np.concatenate([targets[k,j,k2] for (k,j),k2 in choose.items()])
        error=truth-A@curr
        residual=truth-(A@v[:,0])
        V=A[:,vars]
        # Limit each interior ordinate adjustment to 20 mm. A uniform allowance
        # on the residual keeps a balance between boundary and interior accuracy.
        solution=linprog(np.r_[np.zeros(len(vars)),1.],A_ub=np.r_[np.c_[V,-np.ones(len(V))],np.c_[-V,-np.ones(len(V))]],
                         b_ub=np.r_[residual,-residual],bounds=[(-.02,.02)]*len(vars)+[(0,None)],method='highs')
        assert solution.success
        curr[vars]=v[vars,0]+solution.x[:-1]
    d=np.abs(A@curr-truth)
    return len(choose),np.quantile(d,[.5,.95,.99,1]).round(6).tolist(),sum(choose.values()),curr-v[:,0]

for extras in [(),(-.41,),(-.41,-3.7),(-.41,-3.7,-2.65)]:
 for ratios in ((.4,.44),(.53,.53),(.6,.42)):
  for mode in (0,1):
   n,stats,flips,shifts=trial(extras,*ratios,mode)
   print(n,extras,ratios,mode,stats,flips,round(float(abs(shifts).max()),4),flush=True)
