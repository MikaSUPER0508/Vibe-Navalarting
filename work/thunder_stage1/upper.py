import numpy as np
from meshops import normal,unit

def horizontal_section(t,y):
    pts=[]
    for a,b in ((0,1),(1,2),(2,0)):
        ok=(t[:,a,1]>y)!=(t[:,b,1]>y)
        p,q=t[ok,a],t[ok,b]
        alpha=(y-p[:,1])/(q[:,1]-p[:,1])
        pts.extend((p+(q-p)*alpha[:,None])[:,[0,2]])
    return np.asarray(pts)

def cross2(u,v):
    return u[0]*v[1]-u[1]*v[0]

def ring(pts,tol=.065,max_nodes=10):
    pts=np.unique(np.round(pts,5),axis=0)
    def half(src):
        r=[]
        for v in src:
            while len(r)>1 and cross2(r[-1]-r[-2],v-r[-1])<=1e-8:
                r.pop()
            r.append(v)
        return r[:-1]
    poly=np.asarray(half(pts)+half(pts[::-1]))
    if len(poly)<3: raise ValueError('Section has no viable outer boundary')

    while len(poly)>4:
        a,b=np.roll(poly,1,axis=0),np.roll(poly,-1,axis=0)
        u=b-a;v=poly-a
        err=abs(u[:,0]*v[:,1]-u[:,1]*v[:,0])/np.maximum(np.linalg.norm(u,axis=1),1e-12)
        for j in range(2):
            for idx in (np.argmin(poly[:,j]),np.argmax(poly[:,j])):
                err[idx]=np.inf
        k=int(np.argmin(err))
        if not np.isfinite(err[k]) or (len(poly)<=max_nodes and err[k]>tol):break
        poly=np.delete(poly,k,axis=0)
    return poly

def chord(poly,z):
    values=[]
    for a,b in zip(poly,np.roll(poly,-1,axis=0)):
        if min(a[1],b[1])-1e-8<=z<=max(a[1],b[1])+1e-8:
            if abs(a[1]-b[1])<1e-9:values.extend([a[0],b[0]])
            else:values.append(a[0]+(b[0]-a[0])*(z-a[1])/(b[1]-a[1]))
    if not values: raise ValueError((poly.tolist(),float(z)))
    lo,hi=min(values),max(values)
    if hi-lo<.008:
        lo-=.004;hi+=.004
    return lo,hi

def matched_stations(a,b):
    ends=[(p[:,1].min(),np.ptp(p[:,1])) for p in (a,b)]
    vals=np.sort(np.r_[np.clip((a[:,1]-ends[0][0])/ends[0][1],0,1),
                       np.clip((b[:,1]-ends[1][0])/ends[1][1],0,1)])
    vals=[float(x) for i,x in enumerate(vals) if i==0 or x-vals[i-1]>.005]
    if vals[-1]<.995:vals.append(1.)
    else:vals[-1]=1.
    return [[z0+s*dz for s in vals] for z0,dz in ends]

def solid(ship,low,high,base,top,group,key,wall,deck=None,backmap=None):
    def rows(poly,stations,fn):
        ans=[]
        for z in stations:
            l,r=chord(poly,z)
            yy=float(fn(z))
            world_z=z if backmap is None else backmap(yy,z)
            ans.append(np.array([[r,yy,world_z],[l,yy,world_z]]))
        return ans
    za,zb=matched_stations(low,high)
    lowrows=rows(low,za,base)
    hirows=rows(high,zb,top)
    def put(a,b,col):
        for i in range(len(a)-1):
            end0=np.concatenate([b[i],a[i]])
            end1=np.concatenate([b[i+1],a[i+1]])
            ship.wedge(end1,end0,group,key,col)
    if deck is None:
        put(lowrows,hirows,wall)
    else:
        joins=[]
        for a,b in zip(lowrows,hirows):
            ratio=min(.55, .07/max(b[0,1]-a[0,1],.071))
            joins.append(b+(a-b)*ratio)
        put(lowrows,joins,wall)
        put(joins,hirows,deck)

def block_layers(ship,t,levels,group,key,wall,deck):
    lo=t[:,:,1].min();hi=t[:,:,1].max()
    for y0,y1 in zip(levels,levels[1:]):
        yy0=np.clip(y0+.02,lo+.012,hi-.02)
        yy1=np.clip(y1-.02,lo+.02,hi-.012)
        a=ring(horizontal_section(t,yy0))
        b=ring(horizontal_section(t,yy1))
        solid(ship,a,b,lambda _:y0,lambda _:y1,group,key,wall,deck)

def funnel(ship,t,key,wall,collar):
    base=float(t[:,:,1].min())
    fore_to_aft_rake=.306
    t=t.copy()
    t[:,:,2]+=(t[:,:,1]-base)*fore_to_aft_rake
    outline=ring(horizontal_section(t,base+.32),tol=.032,max_nodes=12)
    center=(outline[:,1].min()+outline[:,1].max())/2
    def back(y,z):return z-(y-base)*fore_to_aft_rake
    # The source hood rises toward +Z in the unskewed funnel frame.
    slope=.385
    def rim(z):return 10.27+slope*(z-center)
    def lip(z):return rim(z)+.20
    def hood(z):return rim(z)+.54
    wide=(outline-np.array([0,center]))*np.array([1.13,1.035])+np.array([0,center])
    narrower=(outline-np.array([0,center]))*np.array([.89,.93])+np.array([0,center])
    group='前后烟囱'
    solid(ship,outline,outline,lambda _:base,rim,group,key,wall,backmap=back)
    solid(ship,outline,wide,rim,lip,group,key,collar,backmap=back)
    solid(ship,wide,narrower,lip,hood,group,key,collar,backmap=back)

def rod_from_source(ship,t,key,group,col):
    v=np.unique(t.reshape(-1,3),axis=0)
    center=v.mean(0)
    _,_,vt=np.linalg.svd(v-center,full_matrices=False)
    axis=vt[0]
    on_axis=(v-center)@axis
    radius=float(np.quantile(np.linalg.norm(v-center-on_axis[:,None]*axis,axis=1),.65))
    ship.round(center+axis*on_axis.min(),center+axis*on_axis.max(),radius,radius,group,key,col)




