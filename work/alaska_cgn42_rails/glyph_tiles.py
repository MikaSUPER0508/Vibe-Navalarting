from itertools import combinations

from revise import native, np
from rails import Polygon
from anchor_shape import ORDERS
from shapely import constrained_delaunay_triangles
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from scipy.optimize import linprog


EDGES = np.array([(0,1),(0,2),(1,3),(2,3),(4,5),(4,6),
                  (5,7),(6,7),(0,4),(1,5),(2,6),(3,7)])
CANONICAL_EDGES = {tuple(sorted(e)) for e in EDGES}
CUBE = np.array([p for p in ORDERS if all(tuple(sorted(e)) in CANONICAL_EDGES for e in p[EDGES])])


def polygons(g):
    if g.is_empty:
        return
    if g.geom_type=='Polygon':
        if g.area>1e-10:
            yield g
    elif hasattr(g,'geoms'):
        for p in g.geoms:
            yield from polygons(p)


def quad_areas(poly):
    if not poly.interiors and poly.equals(poly.convex_hull) and len(poly.exterior.coords)==5:
        yield np.array(orient(poly,sign=1).exterior.coords)[:-1]
        return
    small = [p for p in constrained_delaunay_triangles(poly).geoms if p.area>1e-9]
    pairs = []
    for i,j in combinations(range(len(small)),2):
        if not small[i].touches(small[j]):
            continue
        u = small[i].union(small[j])
        if u.geom_type=='Polygon' and len(u.exterior.coords)==5 and u.equals(u.convex_hull):
            pairs.append((u.area,i,j,u))
    remaining = set(range(len(small)))
    for _,i,j,p in sorted(pairs,key=lambda q:-q[0]):
        if i in remaining and j in remaining:
            remaining.difference_update((i,j))
            yield np.array(orient(p,sign=1).exterior.coords)[:-1]
    for i in sorted(remaining):
        v = np.array(orient(small[i],sign=1).exterior.coords)[:-1]
        edge = np.roll(v,-1,axis=0)-v
        a = np.argmax(np.linalg.norm(edge,axis=1))
        n = np.roll(v,-a,axis=0)
        yield np.array([n[0],(n[0]+n[1])*.5,n[1],n[2]])


def orient_701(v):
    # Every relabeling here preserves the hexahedron's edge topology.
    arr = v[CUBE]
    t = arr[:,native.F]
    n = np.cross(t[:,:,1]-t[:,:,0],t[:,:,2]-t[:,:,0])
    row = ((n[:,:2,2].min(1)>1e-10) & (np.linalg.norm(n,axis=2).min(1)>1e-10)
           &(arr[:,:4,2].mean(1)>arr[:,4:,2].mean(1)))
    for a in arr[row]:
        if native.volume(a,native.F)>1e-10:
            return a
    raise ValueError('Could not orient a painted glyph tile')


class Surface:
    """Continuous, shared planes spanning the exact original glyph silhouettes."""

    def __init__(self,outlines,xy,depth):
        glyph = unary_union([Polygon(q) for q in outlines])
        x,y,X,Y = glyph.bounds
        u = np.linspace(x-.002,X+.002,3)
        v = np.linspace(y-.002,Y+.002,4)
        self.nodes = np.asarray([(a,b) for b in v for a in u])
        self.faces = []
        for j in range(len(v)-1):
            for i in range(len(u)-1):
                a = j*len(u)+i
                self.faces.extend([(a,a+1,a+4),(a,a+4,a+3)])
        self.inv = [np.linalg.inv(np.c_[self.nodes[list(f)],np.ones(3)]) for f in self.faces]
        measured = []
        fits = []
        for f,inv in zip(self.faces,self.inv):
            projected = np.c_[xy,np.ones(len(xy))]@inv
            ok = (projected>=-1e-8).all(1)
            A = np.zeros((int(ok.sum()),len(self.nodes)))
            A[:,list(f)] = projected[ok]
            fits.append(A)
            measured.extend(depth[ok])
        A = np.vstack(fits)
        z = np.asarray(measured)
        span = (z.min()-.25,z.max()+.25)
        # Fitting both surfaces to all samples avoids gaps even at a hull seam.
        front = linprog(A.sum(0),A_ub=-A,b_ub=-z,bounds=[span]*A.shape[1],method='highs')
        back = linprog(-A.sum(0),A_ub=A,b_ub=z,bounds=[span]*A.shape[1],method='highs')
        assert front.success and back.success
        self.front,self.back = front.x,back.x

    def tiles(self,outline,location,frame,relief):
        glyph = unary_union([Polygon(q) for q in outline])
        for f,inv in zip(self.faces,self.inv):
            ij = list(f)
            region = glyph.intersection(Polygon(self.nodes[ij]))
            for poly in polygons(region):
                for xy in quad_areas(poly):
                    if Polygon(xy).area<2e-8:
                        continue
                    xy = xy[[0,1,3,2]]
                    bary = np.c_[xy,np.ones(len(xy))]@inv
                    caps = [np.c_[xy,bary@self.front[ij]+relief],
                            np.c_[xy,bary@self.back[ij]-.009]]
                    world = np.vstack(caps)@frame.T+location
                    yield orient_701(world),caps[0],caps[1]
