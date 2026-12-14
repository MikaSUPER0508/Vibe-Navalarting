from pathlib import Path
import sys, json, hashlib, xml.etree.ElementTree as E
import numpy as np
from shapely.geometry import Polygon, box, Point
from shapely.ops import unary_union
from shapely import set_precision

D = Path(__file__).parent
sys.path.insert(0, str(D.parent / 'shaft_20261114'))
import native_geometry as G

class Skin(list):
    def __init__(self, visible, raw):
        super().__init__(visible)
        self.raw=raw

def shifted_skin(skin,z):
    def shift(t):
        return dict(t,abc=t['abc']-np.array([0,0,z]))
    return Skin([shift(t) for t in skin],[shift(t) for t in skin.raw])

def xyz(e):
    return np.array([float(e.get(k)) for k in 'xyz'])

def local_vertices(e):
    d = e.find('vertexData')
    return np.array([[float(d.get(p+k)) for k in 'xyz'] for p in G.PRE])

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def parts(path):
    root = E.parse(path).getroot()
    return root, {int(e.get('instanceId')): e for e in root.findall('./ship/part')}

def plane(t):
    return np.linalg.solve(np.c_[t[:,:2], np.ones(3)], t[:,2])

def poly_items(p):
    if p.is_empty:
        return []
    if p.geom_type == 'Polygon':
        return [p] if p.area > 1e-14 else []
    return [q for c in p.geoms for q in poly_items(c)] if hasattr(p, 'geoms') else []

def clip_linear(bounds, abc):
    # Polygon of a*x+b*y+c >= 0 inside a bounding rectangle.
    x0,y0,x1,y1 = bounds
    inp = np.array([[x0,y0],[x1,y0],[x1,y1],[x0,y1]], float)
    output = []
    for a,b in zip(inp, np.roll(inp,-1,axis=0)):
        fa,fb = np.dot(abc[:2],a)+abc[2], np.dot(abc[:2],b)+abc[2]
        if fa >= 0:
            output.append(a)
        if (fa>=0) != (fb>=0):
            output.append(a+(b-a)*fa/(fa-fb))
    return set_precision(Polygon(output),1e-9) if len(output)>=3 else Polygon()

def clip_convex(p,abc):
    inp=np.asarray(p.exterior.coords)[:-1];output=[]
    for a,b in zip(inp,np.roll(inp,-1,axis=0)):
        fa,fb=np.dot(abc[:2],a)+abc[2],np.dot(abc[:2],b)+abc[2]
        if fa>=0:output.append(a)
        if (fa>=0)!=(fb>=0):output.append(a+(b-a)*fa/(fa-fb))
    return set_precision(Polygon(output),1e-9) if len(output)>=3 else Polygon()

def hull_skin(root, byid, origin, rotation, footprint):
    ids = set()
    for g in root.findall('./ship/partGroups/group'):
        if g.get('name') in ['Hull above waterline','Waterline 5 layers','Hull below waterline','Single main deck','Deck perimeter']:
            ids.update(int(i) for i in g.get('ids').split(','))
    tiles = []
    for i in sorted(ids):
        e = byid[i]
        if e.get('id') != '701':
            continue
        v,f = G.mesh(e)
        v = (v-origin) @ rotation
        if np.any(v[:,:2].max(0) < np.array(footprint.bounds[:2])) or np.any(v[:,:2].min(0) > np.array(footprint.bounds[2:])):
            continue
        for j,t in enumerate(v[f]):
            if abs(np.cross(t[1]-t[0],t[2]-t[0])[2]) < 1e-12:
                continue
            triangle=set_precision(Polygon(t[:,:2]),1e-9)
            p = triangle.intersection(footprint)
            if p.area > 1e-13:
                tiles.append(dict(id=i,face=j,p=p,abc=plane(t),triangle=triangle))
    # Visible upper envelope, without replacing the native shell by a convex hull.
    visible=[]
    for a in tiles:
        p = a['p']
        for b in tiles:
            if a is b or not p.intersects(b['p']):
                continue
            diff=b['abc']-a['abc']
            if np.max(abs(diff)) < 1e-9:
                continue
            higher=clip_linear(footprint.bounds,diff)
            if not higher.is_empty:
                p=p.difference(b['p'].intersection(higher))
            if p.is_empty:
                break
        for q in poly_items(p):
            visible.append(dict(id=a['id'],face=a['face'],p=q,abc=a['abc']))
    covered=unary_union([v['p'] for v in visible])
    assert footprint.difference(covered).area < 1e-9, ('skin uncovered',footprint.difference(covered).area)
    return Skin(visible,tiles)

def skin_height(skin,xy):
    pt=Point(xy)
    zs=[np.dot(t['abc'],[*xy,1]) for t in skin.raw if t['p'].buffer(1e-9).covers(pt)]
    assert zs, ('no skin height',xy)
    return max(zs)

def gap_proof(vertices,skin):
    # Back faces are actual native F triangles with normals toward local -Z.
    low,high=float('inf'),-float('inf'); area=0.; n=0
    for v in vertices:
        for t in v[G.F]:
            if np.cross(t[1]-t[0],t[2]-t[0])[2] >= -1e-12:
                continue
            abc=plane(t);p=set_precision(Polygon(t[:,:2]),1e-9);covered=[]
            for q in skin:
                for ov in poly_items(p.intersection(q['p'])):
                    xy=np.asarray(ov.exterior.coords)[:,:2]
                    # Overlay clipping can leave zero-width spikes on a cell edge.
                    # Evaluate the original native upper envelope, including all
                    # coincident surfaces, instead of extrapolating a buried face.
                    gaps=np.c_[xy,np.ones(len(xy))]@abc-np.array([skin_height(skin,x) for x in xy])
                    low=min(low,float(gaps.min()));high=max(high,float(gaps.max()));n+=len(xy)
                    covered.append(ov)
            assert p.difference(unary_union(covered)).area < 1e-9
            area+=p.area
    return dict(minimum_back_minus_hull_m=low,maximum_back_minus_hull_m=high,
                checked_intersection_vertices=n,back_projected_area_m2=area)

def coverage_proof(vertices,skin,clearance=.0001):
    # Independent full-footprint proof: at every back-face XY there must be an
    # actual native hull triangle at least 'clearance' farther outward.
    uncovered_area=0.;worst_line=0.
    for v in vertices:
        for t in v[G.F]:
            if np.cross(t[1]-t[0],t[2]-t[0])[2]>=-1e-12:
                continue
            p=set_precision(Polygon(t[:,:2]),1e-9);abc=plane(t);supported=[]
            for q in skin.raw:
                for ov in poly_items(p.intersection(q['triangle'])):
                    supported.append(clip_convex(ov,q['abc']-abc-np.array([0,0,clearance])))
            missing=p.difference(unary_union(supported))
            uncovered_area+=missing.area
            # Numerical boundary remnants can be line segments with zero area.
            # Inspect every point on all real polygon boundaries as well.
            for q in poly_items(missing):
                for xy in q.exterior.coords:
                    worst_line=max(worst_line,float(np.dot(abc,[*xy,1])-skin_height(skin,xy)))
    return dict(required_hidden_contact_m=clearance,uncovered_projected_area_m2=uncovered_area,
                worst_uncovered_boundary_gap_m=worst_line)

def footprint_of(vertices):
    return unary_union([set_precision(Polygon(t[:,:2]),1e-9) for v in vertices for t in v[G.F]
                        if np.cross(t[1]-t[0],t[2]-t[0])[2] < -1e-12])

if __name__=='__main__':
    root,byid=parts(D/'input.na');children=[byid[i] for i in range(26,31)]
    origin=xyz(children[0].find('position'));rotation=G.rotation(children[0].find('rotation'))
    vertices=[local_vertices(e) for e in children]
    fp=footprint_of(vertices);skin=hull_skin(root,byid,origin,rotation,fp)
    node_xy=np.unique(np.concatenate(vertices)[np.concatenate(vertices)[:,2]<.01,:2],axis=0)
    heights=np.array([skin_height(skin,q) for q in node_xy]);center=skin_height(skin,[0,0])
    fitted=[]
    for old in vertices:
        v=old.copy()
        for j,q in enumerate(v):
            if q[2]<.01:
                v[j,2]=skin_height(skin,q[:2])-center
        fitted.append(v)
    news=shifted_skin(skin,center)
    report=dict(input_sha256=digest(D/'input.na'), origin=origin.tolist(),normal=rotation[:,2].tolist(),
        projected_skin_triangles=len(skin), skin_part_ids=sorted(set(t['id'] for t in skin)),
        original_gap=gap_proof(vertices,skin),center_skin_z=center,
        height_range=heights.tolist(),fitted_gap=gap_proof(fitted,news))
    (D/'contact_study.json').write_text(json.dumps(report,indent=2),'utf8');print(json.dumps(report,indent=2))
