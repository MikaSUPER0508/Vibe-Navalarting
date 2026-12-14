from functools import lru_cache
import xml.etree.ElementTree as ET

import numpy as np

from core import HULL, SAIL, RadialBody, fmt, mesh


LEVELS = np.sort(np.r_[np.arange(-90,91,15), -82.5,-67.5,-52.5,-22.5,-7.5,
                      7.5,22.5,37.5,52.5,67.5,82.5])
SAIL_LEVELS = np.array([-90,-75,-50,-20,8,33,55,72,83,90])


def max_width(section, heights):
    a,b = section, np.roll(section,-1,axis=0)
    out = []
    for y in heights:
        active = (a[:,1]<y)!=(b[:,1]<y)
        av,bv = a[active],b[active]
        if len(av):
            x = av[:,0]+(y-av[:,1])*(bv[:,0]-av[:,0])/(bv[:,1]-av[:,1])
            out.append(max(.0002,np.abs(x).max()))
        else:
            out.append(.0002)
    return np.array(out)


def slab_rows(shape, levels, endpoints=None, compensate=False):
    if endpoints is not None:
        y,x = endpoints
        y_new = np.interp(levels,np.arange(-90,91,15),y)
        x_new = np.interp(levels,np.arange(-90,91,15),x)
        return np.c_[y_new,np.maximum(.0002,x_new)]
    ymin,ymax = shape[:,1].min(),shape[:,1].max()
    heights = (ymax+ymin)/2 + (ymax-ymin)/2*np.sin(np.radians(levels))
    heights = np.clip(heights,ymin+1e-7,ymax-1e-7)
    widths = max_width(shape[:,:2],heights)
    if compensate:
        ymid = (heights[1:]+heights[:-1])/2
        curvature = (max_width(shape[:,:2],ymid)-(widths[1:]+widths[:-1])/2)
        widths[1:-1] += np.clip(.24*(curvature[:-1]+curvature[1:]),-.018,.035)
    return np.c_[heights,widths]


def slab(ship, name, levels, zs, outline, color, ends):
    rows = [slab_rows(outline(float(z)),levels,ends.get(z),compensate=name=='Main hull') for z in zs]

    def edge(z, a, b):
        y0,w0 = a
        y1,w1 = b
        return [[-w0,y0,z],[w0,y0,z],[-w1,y1,z],[w1,y1,z]]

    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        for j in range(len(a)-1):
            ship.vertices(name,edge(zs[i+1],b[j],b[j+1]),edge(zs[i],a[j],a[j+1]),color)


def hull_ellipse(body,z):
    xy = body.raw(float(z))[0]
    y0,y1 = xy[:,1].min(),xy[:,1].max()
    return np.array([abs(xy[:,0]).max(),(y1-y0)/2,(y1+y0)/2])


def type0_body(ship,z0,z1,shape0,shape1,color):
    large_at_a = shape0[1]>=shape1[1]
    big,small = (shape0,shape1) if large_at_a else (shape1,shape0)
    angle = 0 if large_at_a else 180
    dr = small[2]-big[2]
    height = 2*big[1]
    iid = ship.stock('Round hull',0,[0,big[2],(z0+z1)/2],[0,angle,0],[1,1,1],color)
    part = ship.ship.findall('part')[-1]
    attrs = {'length':z1-z0,'height':height,'frontWidth':2*small[0],'backWidth':2*big[0],
             'frontSpread':0.,'backSpread':0.,'upCurve':1.,'downCurve':1.,
             'heightScale':small[1]/big[1],'heightOffset':dr/height}
    part.insert(0,ET.Element('data',**{k:fmt(v) for k,v in attrs.items()}))
    return iid,part


def ring_end(part,z):
    v,_ = mesh(part)
    pts = v[np.isclose(v[:,2],z,atol=5e-6,rtol=0)]
    key = np.round(pts[:,1],7)
    y=np.unique(key)
    assert len(y)==13,(z,y)
    return y,np.array([abs(pts[key==h,0]).max() for h in y])


def construct(ship,src):
    shell = src.components('Hull')[0]
    plugs = [src.whole(n) for n in src.objects if n.startswith(('Fwd_Door_','Tube_'))]
    body = RadialBody(np.r_[shell,*plugs],72,'hull')
    a,b,c,d=-66.7,72.1,82.12,84.78
    tail = [body.lo+.0006,-77.,-73.45,-70.,a]
    bow_neck = [b,74.55,76.12,77.72,79.13,80.4,81.35,c]
    tip = [d,84.895,84.98,85.05,85.09,85.117,85.13,85.135,body.hi-.0004]

    @lru_cache(None)
    def ellipse(z):
        p = hull_ellipse(body,z)
        p[:2] *= 1.00428
        if z == b:
            _, next_radius, next_center = hull_ellipse(body,bow_neck[1])
            top = next_center+1.00428*next_radius+.0001
            bottom = p[2]-p[1]
            p[1:] = (top-bottom)/2,(top+bottom)/2
        return p

    ends = {}
    round_ids = []
    for zs in (tail,bow_neck,tip):
        pieces = [type0_body(ship,lo,hi,ellipse(lo),ellipse(hi),HULL)
                  for lo,hi in zip(zs,zs[1:])]
        for edge,(_,part) in [(zs[0],pieces[0]),(zs[-1],pieces[-1])]:
            ends[edge]=ring_end(part,edge)
        round_ids.extend(i for i,_ in pieces)

    def source_ring(z):
        poly,_ = body.ring(z)
        poly = poly.copy()
        if -12.8 < z < 16.1:
            depth = .038*min(1.,(z+12.8)/.8,(16.1-z)/.8)
            poly[:,1] -= depth*np.clip((poly[:,1]-6.4)/1.4,0,1)
        return poly

    central,_ = body.select(a,b,[-63.7,-62,-59.3,-56.1,-52,-41,-33,-21,-13,-11.9,15.2,
                                16.4,28,44,57.8,63.8,66.2,67.9,71.65],
                             29,.070,.23,.32)
    recesses,_ = body.select(c,d,[82.5,82.85,83.28,83.7,84.12,84.48],
                              9,.080,.09,.14)
    slab(ship,'Main hull',LEVELS,central,source_ring,HULL,ends)
    slab(ship,'Main hull',LEVELS,recesses,source_ring,HULL,ends)

    sail = RadialBody(src.components('Sail_Surfaced')[0],40,'sail')
    zs,_ = sail.select(sail.lo+.014,sail.hi-.004,
          [24.08,24.19,24.36,25.6,27.2,39.2,43.5,44.70,44.92,45.12,45.28,45.48],
          20,.09,.10,.071)
    slab(ship,'Sail',SAIL_LEVELS,zs,lambda z: sail.ring(z)[0],SAIL,{})
    return {'center':central.tolist(),'bow_recesses':recesses.tolist(),
            'round': [tail,bow_neck,tip], 'sail':zs.tolist(), 'round_ids':round_ids}
