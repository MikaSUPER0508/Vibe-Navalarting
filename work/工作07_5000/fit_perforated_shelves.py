"""Build a continuous pierced vent shelf between the native lower and upper funnel walls."""
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
from shapely import constrained_delaunay_triangles
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import unary_union

here = Path(__file__).resolve().parent
project = here.parents[1]
sys.path.insert(0, str(here))
from supervisor_check import parts, tr, polys
from orientation import orient
from native_geometry import F, mesh, volume, make_vertex_hull, rotation

base = project / 'outputs/Schlieffen_V23_4410.na'
stage = here / 'shelf_fit'
stage.mkdir(exist_ok=True)
report = json.loads((here/'funnels/geometry_final.json').read_text(encoding='utf-8'))
support_ids = {int(k):v for k,v in report['support_ids'].items()}
roles = {int(k):v for k,v in report['types'].items()}
original = parts(base)
tree = ET.parse(base)
ship = tree.find('ship')
groups = ship.find('partGroups')
upper = groups.find("group[@name='上层建筑']")
modified = {int(p.get('instanceId')):p for p in ship.findall('part')}
inserted, removed = [], []
ids_by_stack = {}
plate_bottom, plate_top = 22.974, 23.006


def cap_mesh(part,y):
    t = tr(part)
    return polys(t[np.max(abs(t[:,:,1]-y), axis=1)<1e-5])


def planar_ring(ids,y):
    faces = unary_union([cap_mesh(original[i],y) for i in ids])
    joined = faces.buffer(.00001,join_style=2).buffer(-.00001,join_style=2).simplify(.000012)
    assert joined.geom_type=='Polygon' and len(joined.interiors)==1
    return joined


def write_solid(part, corners):
    vertices = np.asarray(corners)
    ordered = vertices[orient(vertices)]
    native = make_vertex_hull(int(part.get('instanceId')), ordered, decimals=8)
    for key in ('position','scale','rotation','vertexData'):
        part.find(key).attrib = native.find(key).attrib.copy()


def add_shape(template, corners):
    part = copy.deepcopy(template)
    part.set('instanceId',str(50001+len(inserted)))
    part.attrib.pop('ignorePhysics',None)
    write_solid(part,corners)
    ship.insert(list(ship).index(groups),part)
    instance = int(part.get('instanceId'))
    inserted.append(instance)
    return instance


def extrude(ring,low,high):
    q = np.asarray(ring)[[0,1,3,2]]
    def level(y):
        return np.column_stack([q[:,0],np.full(4,y),q[:,1]])
    return np.r_[level(low),level(high)]


def orientable_quad(q):
    # Either face of each opposing pair can be exposed toward the bow.
    area=Polygon(q).exterior.is_ccw
    for k in range(4):
        a,b=q[k],q[(k+1)%4]
        c,d=q[(k+2)%4],q[(k+3)%4]
        nz=(a[0]-b[0])*(1 if area else -1)
        if nz>1e-8 and a[1]+b[1]>c[1]+d[1]+1e-8:
            return True
    return False


def oriented_sections(q):
    if orientable_quad(q):
        return [q]
    for k in (0,1):
        a,b,c,d=np.roll(q,k,axis=0)
        for s in (.5,.25,.75,.1,.9):
            for t in (.5,.25,.75,.1,.9):
                p=a+(b-a)*s
                r=d+(c-d)*t
                halves=[np.array([a,p,r,d]),np.array([p,b,c,r])]
                if all(orientable_quad(v) for v in halves):
                    return halves
    raise ValueError(('shelf quadrant cannot face forward',q))


def cut_prisms(footprint):
    triangles = list(constrained_delaunay_triangles(footprint).geoms)
    index = {}
    for k,t in enumerate(triangles):
        pts = list(t.exterior.coords)
        for a,b in zip(pts,pts[1:]):
            index.setdefault(tuple(sorted([a,b])),[]).append(k)
    candidates = {}
    adj = {i:set() for i in range(len(triangles))}
    for ids in index.values():
        if len(ids)!=2:
            continue
        i,j = ids
        merged = triangles[i].union(triangles[j])
        if merged.geom_type!='Polygon' or len(merged.exterior.coords)!=5:
            continue
        q = np.array(merged.exterior.coords)[:-1]
        edges = np.roll(q,-1,axis=0)-q
        areas = edges[:,0]*np.roll(edges[:,1],-1)-edges[:,1]*np.roll(edges[:,0],-1)
        if not (areas.min()>1e-11 or areas.max()<-1e-11):
            continue
        quality = merged.area/merged.minimum_rotated_rectangle.area
        candidates[i,j] = q, quality
        adj[i].add(j)
        adj[j].add(i)
    live = set(adj)
    result=[]
    while live:
        i = min(live,key=lambda k:(len(adj[k]&live),k))
        neighbors=adj[i]&live
        live.remove(i)
        if neighbors:
            key=lambda j: (min(i,j),max(i,j))
            j=max(neighbors,key=lambda j:(-len(adj[j]&live),candidates[key(j)][1],-j))
            live.remove(j)
            result.append(candidates[key(j)][0])
        else:
            q=np.array(triangles[i].exterior.coords)[:-1]
            m=(q+np.roll(q,-1,axis=0))/2
            for k in range(3):
                result.append(np.array([q[k],m[k],q.mean(axis=0),m[k-1]]))
    return result


def hole(vent,n):
    scale=vent.find('scale')
    phi=np.arange(n)*2*np.pi/n+np.pi/n
    radial=(.45+1.5e-6)/math.cos(np.pi/n)
    xyz=np.column_stack([np.cos(phi)*radial*float(scale.get('x')),np.zeros(n),np.sin(phi)*radial*float(scale.get('z'))])
    pos=np.array([float(vent.find('position').get(a)) for a in 'xyz'])
    return Polygon(((xyz @ rotation(vent.find('rotation')).T)+pos)[:,[0,2]])


def fit(name,start,n):
    shoulders=range(start+9,start+27)
    lower=planar_ring(shoulders,22.625)
    upper_ring=planar_ring(shoulders,23.205)
    full=Polygon(lower.exterior, [upper_ring.interiors[0]])
    vents=[i for i,role in roles.items() if role==name+' hollow vent']
    holes=[hole(original[i],n) for i in vents]
    assert all(full.covers(h) for h in holes)
    surface=full.difference(unary_union(holes))
    quads=cut_prisms(surface)
    shelves=[i for i,role in roles.items() if role==name+' vent shelf' and i not in support_ids.values()]
    for i in shelves:
        ship.remove(modified[i])
    removed.extend(shelves)
    plate_ids=[add_shape(original[shelves[0]],extrude(r,plate_bottom,plate_top)) for q in quads for r in oriented_sections(q)]
    upper_ids=[]
    for i in shoulders:
        v=mesh(original[i])[0]
        low=v[v[:,1]<23]
        high=v[v[:,1]>23]
        # Preserve the actual four-sided end interfaces. Thin only the hidden inner
        # lip of the lower wall so the underside of the pipe mouth opens into the trunk.
        def ordered(level):
            poly=MultiPoint(level[:,[0,2]]).convex_hull
            q=np.array(poly.exterior.coords)[:-1]
            assert q.shape==(4,2)
            return q
        bottom=ordered(low)
        top=bottom.copy()
        center=np.array(lower.centroid.coords[0])
        radii=np.linalg.norm(bottom-center,axis=1)
        for a in range(4):
            b=(a+1)%4
            if np.linalg.norm(bottom[a]-bottom[b])<.16:
                outer,inner=(a,b) if radii[a]>radii[b] else (b,a)
                top[inner]=bottom[outer]+.18*(bottom[inner]-bottom[outer])
        v_bottom=extrude(bottom,22.625,plate_bottom)
        v_bottom[4:,[0,2]]=top[[0,1,3,2]]
        write_solid(modified[i],v_bottom)
        upper_ids.append(add_shape(original[i],extrude(ordered(high),plate_top,23.205)))
    ids_by_stack[name]=dict(plate=plate_ids,relocated_shoulders=list(shoulders),upper_transition=upper_ids,vents=vents)
    print(name,len(quads),len(upper_ids),len(shelves),flush=True)


n=int(sys.argv[1]) if len(sys.argv)>1 else 12
for label,start in [('fore',9474),('aft',9520)]:
    fit(label,start,n)
for group in groups:
    members=[int(i) for i in group.get('ids').split(',') if i]
    sequence=[i for i in members if i not in removed]
    if group is upper:
        sequence.extend(inserted)
    group.set('ids',','.join(map(str,sequence)))
ET.indent(tree,space='  ')
out=stage/'branch.na'
out.write_bytes(ET.tostring(tree.getroot(),encoding='utf-8').replace(b'\n',b'\r\n')+b'\r\n')
meta=dict(stacks=ids_by_stack,sha256=hashlib.sha256(out.read_bytes()).hexdigest(),count=len(ship.findall('part')),plate_bottom=plate_bottom,plate_top=plate_top,polygon_sides=n,original_sha256=hashlib.sha256(base.read_bytes()).hexdigest())
(stage/'construction.json').write_text(json.dumps(meta,indent=2),'utf-8')
print(meta['count'], 'net',len(inserted)-len(removed),flush=True)
