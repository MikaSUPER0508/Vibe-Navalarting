from collections import Counter
from itertools import chain

from preview import np
from shapely import Polygon, STRtree, constrained_delaunay_triangles, set_precision
from shapely.ops import unary_union

GRID_STEP = 1e-9
LIMITS = (-1.44, -1.25, 1.44, .25)
WINDOW = np.array([[LIMITS[0],LIMITS[1]],[LIMITS[2],LIMITS[1]],
                   [LIMITS[2],LIMITS[3]],[LIMITS[0],LIMITS[3]]])


def clip(points, h):
    """Keep convex polygon in h(point) >= 0."""
    result = []
    a = points[-1]
    f = h(a)
    for b in points:
        g = h(b)
        if (f<0)!=(g<0):
            result.append(a+(b-a)*f/(f-g))
        if g>=0:
            result.append(b)
        a,f = b,g
    return np.array(result)


def polygons(geom):
    if geom.geom_type=='Polygon':
        if geom.area>1e-14:
            yield geom
    elif hasattr(geom,'geoms'):
        for g in geom.geoms:
            yield from polygons(g)


def ray_space(triangle, center):
    d = triangle-center
    if np.max(d[:,1])<=0:
        return None
    n = np.cross(d[1]-d[0],d[2]-d[0])
    depth = n@d[0]
    coeff = n[[0,2,1]]/depth
    if min(d[:,1])>1e-8:
        q = d[:,[0,2]]/d[:,1,None]
    else:
        bounded = d
        for axis, limit, sign in ((0,LIMITS[0],1),(0,LIMITS[2],-1),
                                   (2,LIMITS[1],1),(2,LIMITS[3],-1)):
            bounded=clip(bounded,lambda p:sign*(p[axis]-p[1]*limit))
            if len(bounded)<3:
                return None
        q = bounded[:,[0,2]]/bounded[:,1,None]
    p = set_precision(Polygon(q),GRID_STEP)
    if p.is_empty:
        return None
    return p,coeff, min(d[:,1])>1e-8


def farther_halfplane(diff):
    # Larger signed inverse distance means the candidate a is closer to the core.
    vals = WINDOW@diff[:2]+diff[2]
    if (vals<=-2e-10).all():
        return None
    if (vals>=-2e-10).all():
        return Polygon(WINDOW)
    p = clip(WINDOW,lambda q:q@diff[:2]+diff[2])
    return Polygon(p) if len(p)>=3 else None


def unproject(q, coeff, center):
    v=np.c_[q[:,0],np.ones(len(q)),q[:,1]]
    return v / (q@coeff[:2]+coeff[2])[:,None] + center


def trim_internal(triangles, center):
    indexed = [(i,item) for i,t in enumerate(triangles) if (item:=ray_space(t,center)) is not None]
    items = [v for i,v in indexed]
    local = [t[0] for t in items]
    tree = STRtree(local)
    changed = {}
    counts = Counter()
    window = Polygon(WINDOW)
    for k,(i,(s,coeff,whole)) in enumerate(indexed):
        if not s.intersects(window):
            continue
        inside = s.intersection(window)
        hidden = []
        for j in tree.query(inside,predicate='intersects'):
            if j==k:
                continue
            t,n,_ = items[j]
            if np.max(abs(coeff-n))<5e-9:
                if j<k:
                    p=inside.intersection(t)
                    if p.area>1e-12:
                        hidden.append(p)
                continue
            half = farther_halfplane(coeff-n)
            if half is None:
                continue
            o = inside.intersection(t).intersection(half)
            if o.area>1e-12:
                hidden.append(o)
        if not hidden:
            continue
        occluded = unary_union(hidden)
        if occluded.area<1e-10:
            continue
        assert whole, ('overlap reaches below y of core',i)
        remainder = s.difference(occluded).simplify(2e-7,preserve_topology=True)
        if remainder.area < max(1e-11, s.area*1e-7):
            changed[i]=[]
            counts['hidden_triangles']+=1
            continue
        replacements=[]
        for p in polygons(remainder):
            if p.area<max(1e-11,s.area*1e-7):
                continue
            for tri in constrained_delaunay_triangles(p).geoms:
                if tri.area<1e-11:
                    continue
                world=unproject(np.array(tri.exterior.coords)[:-1],coeff,center)
                if np.cross(world[1]-world[0],world[2]-world[0])@(world[0]-center)<0:
                    world=world[[0,2,1]]
                replacements.append(world)
        changed[i]=replacements
        counts['trimmed_triangles']+=1
        counts['replacement_triangles']+=len(replacements)
    return changed,dict(counts)
