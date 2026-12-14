from pathlib import Path
import sys,math,collections
import xml.etree.ElementTree as E
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'petro_funnels_20261116/_deps'))
sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import numpy as np
from shapely.geometry import Polygon
from shapely import get_parts,constrained_delaunay_triangles,union_all
import native_geometry as ng
PARTS=[];TAGS=[];BLOCKERS=[];FOOTPRINT_CHECKS=[]
BODY='81919A';DECK='687C88';WALL='81919A'
def add(p,tag):
    p.set('instanceId',str(len(PARTS)+1));PARTS.append(p);TAGS.append(tag);return p
def hexa(b,t,tag,color=BODY):
    b=np.array(b,float);t=np.array(t,float)
    if len(b)==3:b=np.array([b[0],b[1],b[2],b[2]]);t=np.array([t[0],t[1],t[2],t[2]])
    v=np.array([b[0],b[1],b[3],b[2],t[0],t[1],t[3],t[2]])
    if ng.volume(v,ng.F)<0:
        b=b[::-1];t=t[::-1];v=np.array([b[0],b[1],b[3],b[2],t[0],t[1],t[3],t[2]])
    return add(ng.make_vertex_hull(1,v,color=color,gloss=0,armor=8,physics=False,decimals=7),tag)
def prism(q,y0,y1,tag,color=BODY):
    q=np.array(q,float);return hexa(np.c_[q[:,0],np.full(len(q),y0),q[:,1]],np.c_[q[:,0],np.full(len(q),y1),q[:,1]],tag,color)
def quads(poly,tol=.03):
    p=poly.simplify(tol,preserve_topology=True)
    if p.is_empty or p.area<1e-7:return []
    active={i:q for i,q in enumerate(get_parts(constrained_delaunay_triangles(p)))}
    # Rebuild edge adjacency after each sweep, merging only real shared edges.
    while True:
        at=collections.defaultdict(set)
        for i,q in active.items():
            co=list(q.exterior.coords)[:-1]
            for a,b in zip(co,co[1:]+co[:1]):at[tuple(sorted((tuple(a),tuple(b))))].add(i)
        changed=False
        for ix in at.values():
            if len(ix)!=2:continue
            i,j=sorted(ix)
            if i not in active or j not in active:continue
            u=active[i].union(active[j]).simplify(1e-7)
            if u.geom_type=='Polygon' and not u.interiors and len(u.exterior.coords)<=5 and abs(u.convex_hull.area-u.area)<1e-7:
                active[i]=u;del active[j];changed=True
        if not changed:break
    merged=union_all(list(active.values()))
    assert merged.symmetric_difference(p).area<1e-5,'Footprint lost area'
    FOOTPRINT_CHECKS.append(dict(source_area=poly.area,simplified_area=p.area,hausdorff=poly.boundary.hausdorff_distance(p.boundary),cells=len(active)))
    # Near-collinear 50-micron cut vertices can reverse a negligible 701 triangle
    # after XML pivot rounding. Remove that vertex rather than retain an unstable
    # four-corner face; a triangular prism keeps the same visible wall edge.
    return [np.array(q.simplify(.0002,preserve_topology=True).exterior.coords)[:-1] for q in active.values() if q.area>1e-7]
def footprint(poly,y0,y1,tag,color=BODY,tol=.03,block=False):
    count=len(PARTS)
    for p in get_parts(poly):
        if p.geom_type!='Polygon' or p.area<1e-6:continue
        for q in quads(p,tol):prism(q,y0,y1,tag,color)
    if block:BLOCKERS.append((y0,y1,poly))
    return len(PARTS)-count
def rod(a,b,r,tag,color=BODY):
    return add(ng.make_round_hull(1,a,r,b,r,color=color,gloss=0,armor=8,physics=False,decimals=7),tag)
