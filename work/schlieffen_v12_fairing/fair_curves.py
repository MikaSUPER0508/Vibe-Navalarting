import numpy as np


def slopes(z, x):
    """Monotone Hermite slopes for sampled breadth and sheer."""
    lengths=np.diff(z)
    se=np.diff(x,axis=0)/lengths.reshape((-1,)+(1,)*(x.ndim-1))
    d=np.empty_like(x)
    d[0]=se[0]
    d[-1]=se[-1]
    for i in range(1,len(z)-1):
        a,b=se[i-1],se[i]
        h0,h1=lengths[i-1],lengths[i]
        d[i]=np.where(a*b>0.,(3.*(h0+h1))*a*b/np.where(
            a*b>0.,(2.*h1+h0)*b+(h1+2.*h0)*a,1.),0.)
    return d


def hermite(x0, x1, d0, d1, s, length):
    q=s*s
    c=q*s
    return (2.*c-3.*q+1.)*x0+(c-2.*q+s)*d0*length+(-2.*c+3.*q)*x1+(c-q)*d1*length


def pchip(z,x,ts):
    z,x=np.asarray(z),np.asarray(x)
    ds=slopes(z,x)
    result=[]
    for t in np.asarray(ts):
        i=int(np.clip(np.searchsorted(z,t)-1,0,len(z)-2))
        length=z[i+1]-z[i]
        result.append(hermite(x[i],x[i+1],ds[i],ds[i+1],(t-z[i])/length,length))
    return np.asarray(result)


def rounded_rows(root, incoming, x_end, z_end, n, side):
    """A cubic stem/afterbody arc with a tangent at the junction and centerline."""
    span=root[0]-x_end
    distance=abs(z_end-root[2])
    derivative=abs(root[2]-incoming[2])/max(.02,incoming[0]-root[0])
    m=np.clip(derivative*span/distance,.65,2.55)
    q=np.linspace(1.,0.,n+1)
    f=(3.-m)*q*q+(m-2.)*q*q*q
    return np.c_[x_end+span*q,np.full(len(q),root[1]),z_end-side*distance*f]