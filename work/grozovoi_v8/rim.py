from refit import *

def distance(points,tris):
    if len(tris)==0:
        return np.full(len(points),np.inf)
    o=tris[:,0]
    x=tris[:,1]-o; y=tris[:,2]-o
    xx=(x*x).sum(1);yy=(y*y).sum(1);xy=(x*y).sum(1)
    den=xx*yy-xy*xy
    good=den>1e-17
    dirs=points[:,None]-o
    ax=np.einsum('qni,ni->qn',dirs,x);ay=np.einsum('qni,ni->qn',dirs,y)
    s=np.divide(ax*yy-ay*xy,den,out=np.zeros_like(ax),where=good)
    t=np.divide(ay*xx-ax*xy,den,out=np.zeros_like(ax),where=good)
    normal_dist=np.linalg.norm(dirs-s[:,:,None]*x-t[:,:,None]*y,axis=2)
    val=np.where(good&(s>=0)&(t>=0)&(s+t<=1),normal_dist,np.inf)
    for i,j in [(0,1),(1,2),(2,0)]:
        a=tris[:,i];e=tris[:,j]-a;d=points[:,None]-a
        ll=(e*e).sum(1)
        u=np.divide(np.einsum('qni,ni->qn',d,e),ll,out=np.zeros((len(points),len(tris))),where=ll>1e-15)
        val=np.minimum(val,np.linalg.norm(d-np.clip(u,0,1)[:,:,None]*e,axis=2))
    return val.min(1)

def rim_plates(ship):
    cuts={}
    for g in ('Bow Hull','Anchor Recesses'):
        for i in ship.groups[g]:
            part=ship.parts[i];v,_=actual(part)
            sign=np.sign(v[:,0].mean())
            if v[:,2].min()<58.18 or v[:,1].min()<5.14 or np.min(v[:,0]*sign)<.02:
                continue
            for bit in (1,2,4):
                li=np.array([j for j in range(8) if not j&bit])
                ri=li^bit
                d=(v[ri]-v[li]).mean(0)
                if np.linalg.norm((v[ri]-v[li])-d,axis=1).max()>.002 or abs(d[0])<.048 or abs(d[1])>.025 or np.linalg.norm(d)>.100:
                    continue
                if sign*d[0]<0:
                    li,ri=ri,li
                    d=-d
                per=(T[:,:,2].min(1)<v[:,2].max()+.2)&(T[:,:,2].max(1)>v[:,2].min()-.2)&(
                        T[:,:,1].max(1)>v[:,1].min()-.08)&(T[:,:,0].max(1)*sign>0 if sign>0 else T[:,:,0].min(1)*sign>0)
                d0=distance(v[li],T[per])
                d1=distance(v[ri],T[per])
                limit=.022 if i in (2978,2979) else .002
                if d0.max()>limit or d1.mean()<.032:
                    continue
                v[ri]=v[li]-[sign*abs(d[0]),0,0]
                cuts[i]=(v,g,d0.max(),d1.mean())
                break
    return cuts

if __name__=='__main__':
    s=Ship()
    for i,(v,g,a,b) in rim_plates(s).items():
        print(i,g,a,b,v.min(0).round(4),v.max(0).round(4))

