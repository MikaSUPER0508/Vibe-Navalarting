import numpy as np

from core import cross


def overlap(poly,triangle):
    """Clip one projected triangle against the other."""
    orientation=np.sign(cross(triangle[1]-triangle[0],triangle[2]-triangle[0]))
    for a,b in zip(triangle,np.roll(triangle,-1,axis=0)):
        if not len(poly):
            break
        nxt=[]
        q=poly[-1]
        old=orientation*cross(b-a,q-a)
        for p in poly:
            value=orientation*cross(b-a,p-a)
            if (old>=-1e-10)!=(value>=-1e-10):
                nxt.append(q+(p-q)*(old/(old-value)))
            if value>=-1e-10:
                nxt.append(p)
            q,old=p,value
        poly=np.asarray(nxt)
    return poly


def barycentric(points, tri):
    base=tri[0]
    first,second=tri[1:]-base
    q=points-base
    denom=cross(first,second)
    u=cross(q,second)/denom
    v=cross(first,q)/denom
    return np.c_[1-u-v,u,v]


class ProjectedSurface:
    def __init__(self,hull, axis, sign=1):
        self.axis,self.sign=axis,sign
        self.plane=[i for i in range(3) if i!=axis]
        n=np.cross(hull[:,1]-hull[:,0],hull[:,2]-hull[:,0])
        self.tris=hull[(n[:,axis]*sign)>1e-11]
        self.xz=self.tris[:,:,self.plane]
        area=np.abs(cross(self.xz[:,1]-self.xz[:,0],self.xz[:,2]-self.xz[:,0]))
        self.tris=self.tris[area>1e-10]
        self.xz=self.xz[area>1e-10]
        self.lo=self.xz.min(1)
        self.hi=self.xz.max(1)
        self.edges=self.xz[:,1:]-self.xz[:,:1]
        self.denom=cross(self.edges[:,0],self.edges[:,1])

    def height(self,xz):
        p=np.asarray(xz)
        use=np.flatnonzero((self.lo<=p+2e-6).all(1)&(self.hi>=p-2e-6).all(1))
        q=p-self.xz[use,0]
        aa=cross(q,self.edges[use,1])/self.denom[use]
        bb=cross(self.edges[use,0],q)/self.denom[use]
        w=np.c_[1-aa-bb,aa,bb]
        good=(w>=-2e-5).all(1)
        if not good.any():
            raise ValueError(f'No hull at projected point {p} along axis {self.axis}')
        return float((self.sign*(w[good]*self.tris[use[good],:,self.axis]).sum(1)).max())

    def samples(self, face):
        xz=face[:,self.plane]
        sel=(self.hi>=xz.min(0)-1e-7).all(1)&(self.lo<=xz.max(0)+1e-7).all(1)
        all_points=[xz, xz.mean(0,keepdims=True)]
        for i in np.flatnonzero(sel):
            pts=overlap(xz,self.xz[i])
            if len(pts):
                all_points.append(pts)
        xy=np.unique(np.concatenate(all_points).round(9),axis=0)
        return barycentric(xy,xz),np.asarray([self.height(p) for p in xy])


class DeckSurface(ProjectedSurface):
    def __init__(self,hull):
        super().__init__(hull[(hull[:,:,1].max(1)>6.8)&(hull[:,:,2].min(1)<9.1)&
                              (hull[:,:,2].max(1)>8.1)],1)


def extrusion(block):
    for axis in (1,0,2):
        plane=[i for i in range(3) if i!=axis]
        p=block[:,plane]
        dist=np.linalg.norm(p[:,None]-p[None,:],axis=2)
        paired=(dist<.00002)&(abs(block[:,None,axis]-block[None,:,axis])>.001)
        if not np.all(paired.sum(1)==1):
            continue
        sign=np.sign(block[:,axis].mean()) if axis==0 else 1
        inside=(block[:,axis]-block[paired.argmax(1),axis])*sign<0
        return axis,sign,inside
    return None
