from pathlib import Path
from functools import lru_cache
import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely import constrained_delaunay_triangles
from survey import T,cut
from meshops import unit,normal

AFT=-33.1
FORE=58.25
DECK_MID=3.7335
NORMAL=unit(normal(T))
T_CENTER=T.mean(1)
Y_LEVELS=np.array([-4.38,-4.18,-3.90,-3.51,-3.01,-2.36,-1.51,-.41,1.05,2.29])
STATIONS=np.array([AFT,-31.55,-28,-23.5,-18,-11,-4,0,13,18,23,27,31,35,39,43,47,50.5,53,55,56.7,57.3,FORE])
DECK_FRACTIONS=np.array([0,.40,1.])

@lru_cache(None)
def profile(z):
    seg,ix=cut(T,float(z))
    up=(NORMAL[ix,1]>.72)&(seg[:,:,1].mean(1)>2.7)
    p=seg[up].reshape(-1,3)
    near_center=p[abs(p[:,0])<.08]
    if z>39 and len(near_center):
        center_y=max(near_center[:,1])
        p=p[p[:,1]>center_y-.155]
    rim=p[np.argmax(p[:,0])]
    ys=rim[1]
    hull=seg[(seg[:,:,0].max(1)>=1e-6)&(seg[:,:,1].min(1)<=ys+1e-8)]
    deck=seg[(NORMAL[ix,1]>.65)&(seg[:,:,1].min(1)>ys-.135)]
    return hull,deck,rim

def line_values(seg,axis,pos,val):
    u=seg[:,:,axis];v=seg[:,:,val]
    ok=(u.min(1)-1e-7<=pos)&(u.max(1)+1e-7>=pos)
    u=u[ok];v=v[ok]
    non=abs(u[:,1]-u[:,0])>1e-8
    t=np.divide(pos-u[:,0],u[:,1]-u[:,0],out=np.zeros(len(u)),where=non)
    return np.r_[v[non,0]+t[non]*(v[non,1]-v[non,0]),v[~non].ravel()]

def x_raw(z,y):
    h,_,rim=profile(z)
    if y>=rim[1]-.0000001: return float(rim[0])
    q=line_values(h,1,y,0)
    if not len(q):
        raise ValueError(('No hull at section',z,y))
    return max(q)

def deck_raw(z,x):
    _,deck,rim=profile(z)
    q=line_values(deck,0,min(x,rim[0]),1)
    return max(q) if len(q) else float(rim[1])

def smoothstep(x):
    x=np.clip(x,0.,1.)
    return x*x*(3-2*x)

def limits(z):
    _,_,rim=profile(z)
    return float(rim[0]),float(rim[1])

def outer_section(z,ys,raw=False):
    rim_x,rim_y=limits(z)
    y=np.minimum(ys,rim_y)
    raw_width=np.array([x_raw(z,float(q)) for q in y])
    if not raw:
        shift=min(1.35,(z-AFT)/3,(FORE-z)/3)
        blended=.27*smoothstep(min(z-AFT,FORE-z)/4)
        other=np.array([(x_raw(z-shift,float(q))+x_raw(z+shift,float(q)))/2 for q in y])
        fade=np.clip((rim_y-y)/.75,0,1)
        raw_width+=blended*fade*(other-raw_width)
        # Keep the keel flat and blend the two lower bilge steps into one curve.
        for i,t in enumerate(y[1:-1],1):
            slope=(t-y[i-1])/(y[i+1]-y[i-1])
            target=(1-slope)*raw_width[i-1]+slope*raw_width[i+1]
            raw_width[i]+=.10*smoothstep(min(z-AFT,FORE-z)/4)*np.clip(target-raw_width[i],-.24,.24)
    return np.c_[raw_width,y,np.full(len(y),z)]

def loft_core(v,lo,hi):
    # Opposite X points are generated from the same sectional data.
    return np.array([v[hi],v[hi]*[-1,1,1],v[lo],v[lo]*[-1,1,1]])

def raw_nodes(z,kind):
    h,deck,rim=profile(z)
    if kind=='side':
        data=h.reshape(-1,3)
        return np.unique(np.r_[Y_LEVELS[0],rim[1],data[(data[:,0]>.001)&(data[:,1]<rim[1]-.00001),1]].round(8))
    data=deck.reshape(-1,3)
    return np.unique(np.r_[0.,rim[0],data[(data[:,0]>.001)&(data[:,0]<rim[0]-.00001),0]].round(8))

def intervals(a,b,tolerance=1e-6):
    # Parallel rows with a higher number of nodes only at the edge matching
    # the retained source end section. Interior bands stay long and regular.
    i=j=0;end=[]
    aa=(a-a[0])/(a[-1]-a[0]);bb=(b-b[0])/(b[-1]-b[0])
    while i<len(a)-1 or j<len(b)-1:
        an=aa[i+1] if i<len(a)-1 else np.inf
        bn=bb[j+1] if j<len(b)-1 else np.inf
        if abs(an-bn)<.045:
            end.append([(0,i),(1,j),(1,j+1),(0,i+1)])
            i+=1;j+=1
        elif an<bn:
            end.append([(0,i),(1,j),(0,i+1)])
            i+=1
        else:
            end.append([(0,i),(1,j),(1,j+1)])
            j+=1
    return end







