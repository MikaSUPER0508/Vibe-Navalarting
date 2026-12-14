from collections import defaultdict
import numpy as np


def direction(n):
    return n/np.maximum(np.linalg.norm(n,axis=-1,keepdims=True),1.e-12)


def fair_stern(outer,mid,seat,axis,locations):
    n=len(outer)
    l=n//2
    fixed=np.array([0,l-1,l,n-1])
    twins=np.r_[np.arange(l-1,-1,-1),np.arange(n-1,l-1,-1)]
    free=[i for i in range(n) if i<twins[i] and i not in fixed]
    sfree=[i for i in range(n) if i<twins[i]]
    order=[]
    for j in range(n):
        k=(j+1)%n
        if j in (l-1,n-1):
            order.append([j,k,2*n+k,2*n+j])
        else:
            order.extend(([j,k,n+k,n+j],[n+j,n+k,2*n+k,2*n+j]))
    order=np.asarray(order)
    edges=defaultdict(list)
    for i,q in enumerate(order):
        for aa,bb in zip(q,np.roll(q,-1)):
            edges[tuple(sorted((aa,bb)))].append(i)
    pairs=np.array([v for v in edges.values() if len(v)==2])
    initial=np.r_[mid[free].ravel(),locations[sfree]]
    x=initial.copy()
    base_pos=seat-locations[:,None]*axis
    f=(mid[fixed,1]-outer[fixed,1])/(seat[fixed,1]-outer[fixed,1])
    reflection=np.array([-1.,1.,1.])
    lim=np.r_[np.tile([.095,.26,.16],len(free)),np.full(len(sfree),.043)]
    lower=initial-lim
    upper=initial+lim
    lower[-len(sfree):]=np.maximum(lower[-len(sfree):],-.105)
    upper[-len(sfree):]=np.minimum(upper[-len(sfree):],.105)

    def shape(v):
        m=np.copy(mid)
        partial=v[:3*len(free)].reshape(-1,3)
        m[free]=partial
        m[twins[free]]=partial*reflection
        h=np.zeros(n)
        h[sfree]=v[3*len(free):]
        h[twins[sfree]]=h[sfree]
        s=base_pos+h[:,None]*axis
        m[fixed]=outer[fixed]*(1.-f[:,None])+s[fixed]*f[:,None]
        return m,s

    def score(v):
        m,s=shape(v)
        q=np.r_[outer,m,s][order]
        # Weight the fold where two visible plates meet. The penalty on
        # the native diagonals keeps the individual 701 panels planar.
        base=direction(np.cross(q[:,2]-q[:,0],q[:,3]-q[:,1]))
        difference=np.linalg.norm(base[pairs[:,0]]-base[pairs[:,1]],axis=1)
        cross=direction(np.cross(np.roll(q,-1,axis=1)-q,np.roll(q,-2,axis=1)-q))
        twist=np.linalg.norm(cross-np.roll(cross,-2,axis=1),axis=2)
        return (np.mean(difference**2)+1.35*np.mean(twist**2)+
                2.5*np.mean(np.maximum(0.,difference-.19)**2)+
                2.1*np.mean(np.maximum(0.,twist-.14)**2)+
                .003*np.mean(((v-initial)/lim)**2))

    value=score(x)
    for step in (.052,.029,.016,.009,.004,.0018):
        for repeat in range(5):
            changed=False
            for k in range(len(x)):
                hold=x[k]
                candidate=hold
                for a in (-step,step):
                    x[k]=np.clip(hold+a,lower[k],upper[k])
                    objective=score(x)
                    if objective<value-1.e-9:
                        value=objective
                        candidate=x[k]
                x[k]=candidate
                changed|=candidate!=hold
            if not changed:
                break
    return shape(x)

