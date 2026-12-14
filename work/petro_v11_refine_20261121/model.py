from collections import defaultdict
import copy
import json
import math
import xml.etree.ElementTree as E
from survey import D, REF, OLD, canon, load, ng, vec, groups, sha
import numpy as np
from shapely import union_all, get_parts
from shapely.geometry import Polygon, Point, LineString, box

GRID = 1e-6
DECK_TAGS = json.loads((OLD/'build_manifest.json').read_text('utf8'))['tag_by_id']
ROOT, ORIGINAL = load(D/'input.na')
DEPOT = np.load(D/'local_native_preview_mesh.npz')


def armor_and_paint(source, target):
    for tag in ('color','armor'):
        orig = source.find(tag)
        if orig is not None:
            target.remove(target.find(tag))
            target.append(copy.deepcopy(orig))
    for k,v in source.attrib.items():
        if k not in ('id','instanceId'):
            target.set(k,v)
    return target


def actual_mesh(part):
    result = ng.mesh(part)
    if result is not None:
        return result
    name=part.get('id')
    if 'v'+name not in DEPOT:
        return None
    v=vec(part,'position')+(DEPOT['v'+name]*vec(part,'scale'))@ng.rotation(part.find('rotation')).T
    f=DEPOT['f'+name]
    if np.prod(vec(part,'scale'))<0:
        f=f[:,[0,2,1]]
    return v,f


def fmt(n):
    return ng.fmt(float(n),7)


def polygon_parts(g, min_area=1e-9):
    if g.is_empty:
        return []
    if g.geom_type=='Polygon':
        return [g] if g.area>=min_area else []
    return [p for q in get_parts(g) for p in polygon_parts(q,min_area)]


def with_closed_seams(g, tolerance=.00025):
    return g.buffer(tolerance,join_style=2).buffer(-tolerance,join_style=2)


def flat_top(part, y):
    v,f=ng.mesh(part)
    t=v[f]
    selected=t[(np.max(abs(t[:,:,1]-y),axis=1)<.00012)]
    polygons=[Polygon(tri[:,[0,2]]) for tri in selected]
    return union_all([p for p in polygons if p.area>1e-10],grid_size=GRID)


def footprint(part):
    v,f=ng.mesh(part)
    polygons=[Polygon(t[:,[0,2]]) for t in v[f]]
    return union_all([p for p in polygons if p.area>1e-10],grid_size=GRID)


def prism(ring, low, high, source):
    q=np.array(ring,dtype=float)
    bottom=np.column_stack([q[:,0],np.full(4,low),q[:,1]])
    top=np.column_stack([q[:,0],np.full(4,high),q[:,1]])
    return solid_between(bottom,top,source)


def solid_between(bottom,top,source):
    def ordered(a,b):
        return np.concatenate([a[[0,1,3,2]],b[[0,1,3,2]]])
    v=ordered(bottom,top)
    if ng.volume(v,ng.F)<0:
        v=ordered(bottom[::-1],top[::-1])
    return armor_and_paint(source,ng.make_vertex_hull(1,v,decimals=7))


def yz_circular(center, y0,y1,r_x,r_z,source):
    """A type 0 with vertical axis; width = X diameter, height = Z diameter."""
    p=ng.make_round_hull(1,[center[0],y0,center[1]],r_x,[center[0],y1,center[1]],r_x,decimals=7)
    p.find('data').set('height',fmt(2*r_z))
    return armor_and_paint(source,p)


def width_intervals(poly, z):
    line=LineString([(poly.bounds[0]-1,z),(poly.bounds[2]+1,z)])
    return [(p.bounds[0],p.bounds[2]) for p in get_parts(poly.intersection(line)) if p.geom_type=='LineString' and p.length>1e-8]


def chase_runs(poly, min_width=.004, min_z=.0004):
    """Cover the polygon with strips whose breakpoints all have one Z coordinate.

    Each surviving strip has four distinct corners. Vanishing-width tips are
    clipped by only the distance required to reach the minimum width.
    """
    all_cells=[]
    for island in polygon_parts(poly,.00015):
        edges=[]
        for loop in [island.exterior,*island.interiors]:
            v=np.round(np.array(loop.coords),6)
            for a,b in zip(v[:-1],v[1:]):
                if abs(a[1]-b[1])>1e-8:
                    edges.append((a,b))
        levels=sorted({float(p[1]) for edge in edges for p in edge})
        for za,zb in zip(levels,levels[1:]):
            length=zb-za
            if length<min_z:
                continue
            z=(za+zb)*.5
            crossing=[(a,b) for a,b in edges if min(a[1],b[1])<z<max(a[1],b[1])]
            coords=np.array([[a[0]+(b[0]-a[0])*(u-a[1])/(b[1]-a[1]) for u in (za,zb)] for a,b in crossing])
            if len(coords)==0:
                continue
            coords=coords[np.argsort(coords.mean(axis=1))]
            assert len(coords)%2==0, (za,zb)
            for left,right in zip(coords[::2],coords[1::2]):
                wa,wb=right-left
                if max(wa,wb)<min_width:
                    continue
                a=np.clip((min_width-wa)/(wb-wa),0,1) if wa<min_width else 0.
                b=np.clip((wa-min_width)/(wa-wb),0,1) if wb<min_width else 1.
                if (b-a)*length<min_z:
                    continue
                z0,z1=za+length*np.array([a,b])
                l0,l1=left[0]+(left[1]-left[0])*np.array([a,b])
                r0,r1=right[0]+(right[1]-right[0])*np.array([a,b])
                all_cells.append(np.array([[l0,z0],[r0,z0],[r1,z1],[l1,z1]]))
    # Coalesce panels only when both longitudinal edges continue the same line
    # and the two sections truly share the entire transverse edge.
    start_at=defaultdict(list)
    for i,q in enumerate(all_cells):
        start_at[tuple(np.round(q[:2,0].tolist()+[q[0,1]],6))].append(i)
    taken=set()
    result=[]
    for i,q in enumerate(all_cells):
        if i in taken:continue
        q=q.copy()
        while True:
            end=tuple(np.round(q[[3,2],0].tolist()+[q[2,1]],6))
            match=None
            for j in start_at.get(end,[]):
                if j in taken or j==i:continue
                n=all_cells[j]
                slope=(q[[3,2],0]-q[:2,0])/(q[2,1]-q[0,1])
                if np.max(abs(q[[3,2],0]+slope*(n[2,1]-n[0,1])-n[[3,2],0]))<.000015:
                    match=j
                    break
            if match is None:break
            q[2:]=all_cells[match][2:];taken.add(match)
        result.append(q)
    return result


class Edit:
    def __init__(self):
        self.root, self.by = load(D/'input.na')
        self.ship=self.root.find('ship')
        self.next_id=max(self.by)+1
        self.removed={}
        self.changed={}
        self.added={}
        self.original_groups=groups(self.root)
        self.group_add=defaultdict(list)

    def memberships(self,ids):
        return tuple(g.get('hotkey') for g,items in self.original_groups if any(i in items for i in ids))

    def append(self,part,reason,membership=()):
        i=self.next_id
        self.next_id+=1
        part.set('instanceId',str(i))
        self.ship.append(part);self.by[i]=part;self.added[i]=reason
        for k in membership:
            self.group_add[k].append(i)
        return i

    def remove(self,ids,reason):
        for i in ids:
            part=self.by[i]
            assert not {'customPartId','isCustomPart','mirroredPartId'} & part.attrib.keys(),(i,part.attrib)
            self.ship.remove(part)
            del self.by[i]
            self.removed[i]=reason

    def replace(self,i,part,reason):
        old=self.by[i]
        part.set('instanceId',str(i))
        pos=list(self.ship).index(old)
        self.ship.remove(old);self.ship.insert(pos,part)
        self.by[i]=part;self.changed[i]=reason

    def finish(self,path):
        for g,old in self.original_groups:
            members=[int(i) for i in g.get('ids').split(',') if i]
            new=[i for i in members if i not in self.removed]+self.group_add[g.get('hotkey')]
            if new!=members:
                g.set('ids',','.join(map(str,new)))
                if int(g.get('primary','0')) not in new:
                    g.set('primary',str(new[0] if new else 0))
        pg=self.ship.find('partGroups')
        self.ship.remove(pg);self.ship.append(pg)
        self.ship.set('alwaysgeneratenewthumbnail','True')
        E.indent(self.root,space='  ')
        E.ElementTree(self.root).write(path,encoding='utf-8',xml_declaration=True)
        return dict(removed=self.removed,changed=self.changed,added=self.added,
                    previous_count=len(ORIGINAL),updated_count=len(self.by),candidate_sha256=sha(path))
