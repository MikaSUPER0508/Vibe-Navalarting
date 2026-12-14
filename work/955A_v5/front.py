import numpy as np

from core import RadialBody, SAIL, section
from details import Surface
from hybrid import max_width
from sail_curve import freeform_part


def sail(ship,src,hull):
    outer=src.components('Sail_Submerged')[0]
    body=RadialBody(outer,72,'sail')
    deck=Surface(hull)
    rings=[]
    values=np.array([0,.032,.064,.100,.155,.244,.40,.59,.76,.885,.959,1.])
    for z in [23.993,24.009,24.045,24.11,24.24,24.47,24.83,25.38,26.05,27.25,
              30.4,34.3,38.1,41.45,42.65,43.50]:
        poly=body.ring(z)[0]
        high=poly[:,1].max()
        low=min(high-.075,deck.outward(z,0)-.25)
        y=low+values*(high-low)
        w=max_width(poly[:,:2],np.minimum(y,high-1e-7))
        w[-1]=.001
        rings.append(ring(w,y,np.full_like(y,z)))

    # At the fore end, follow each horizontal waterplane into its own
    # terminal point. This keeps the near-vertical nose and the foot fairing
    # from collapsing together when the roof height changes abruptly.
    for fraction in [.208,.416,.602,.765,.878,.948,.982,.997,.99985]:
        zv,wv=[],[]
        for i,level in enumerate(y):
            query=min(level,y[-1]-.0007)
            boundary=section(outer,1,query,[2,0])
            nose=boundary[...,0].max()
            if i==0:
                nose=min(nose,45.88)
            if i==len(y)-1:
                nose=max(nose,43.95)
            at=43.5+(nose-43.5)*fraction
            a,b=boundary[:,0],boundary[:,1]
            use=(a[:,0]<at)!=(b[:,0]<at)
            a,b=a[use],b[use]
            width=(abs(a[:,1]+(at-a[:,0])/(b[:,0]-a[:,0])*(b[:,1]-a[:,1])).max()
                   if len(a) else .001)
            zv.append(at)
            wv.append(.001 if i==len(y)-1 else max(.0006,width))
        rings.append(ring(np.array(wv),y,np.array(zv)))
    return freeform_part(ship,rings,'Sail',SAIL)


def ring(width,y,z):
    right=np.c_[width,y,z][::-1]
    left=right[::-1].copy()
    left[:,0]*=-1
    return np.r_[right,left]
