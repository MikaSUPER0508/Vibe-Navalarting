from collections import defaultdict
import sys

from model import D, UPPER, native, np, points, unit, world
from sculpt import Decks

sys.path.insert(0,str(D.parent/'gw96_v7_deck_stack'/'deps'))

from shapely.geometry import LineString, MultiPoint, Polygon
from shapely.ops import unary_union


# Heights are controls for selecting actual deck faces from the named save.
PLATFORMS=(
    ('Hangar roof and forward walkways',15.8332,[1470,1471,1472,1481,630,672,693,2308,2310]),
    ('Hangar aft lookout roof',18.1727,[1761,1762,1763]),
    ('Boat-deck shoulder platforms',18.1865,[1482,1497,1498,1499,1501,1502,1503]),
    ('Radar deck and stair landings',20.9595,[1483,1484,1485,1486,2265,2281,2295]),
    ('Bridge wings',22.1018,[1496,1500]),
    ('Wheelhouse roof and landings',23.6844,[1493,1494,1495,2261,2277,2285,2290]),
    ('Mast lower catwalk',23.5468,[2393]),
    ('Mast intermediate catwalk',25.8932,[2402]),
    ('Mast aft grating',28.143,[2200]),
    ('Mast forward grating and landing',30.545,[2192,2387]),
    ('Mast signal platform',34.0885,[1543,1544,1545]),
    ('Mast top working platform',36.834,[1546,1547,1548,150]),
)
UP=np.array([0.,1.,0.]);INSET=.095
STRAIGHT=set(range(800,816))|set(range(1285,1293))
ACCESS={318,1245,796,798,858,859}


def flat_surfaces(b,keys):
    polygons=[];triangles=[]
    for i in keys:
        if i not in b.mesh:
            continue
        t=b.mesh[i];code=int(b.old[i].get('id'));high=float(t[...,1].max())
        top=t[np.abs(t[...,1]-high).max(1)<.006]
        if 345<=code<=354:
            # Fit the supporting rim of a stock grating, including its holes.
            poly=MultiPoint(t[...,[0,2]].reshape(-1,2)).convex_hull
            if poly.geom_type!='Polygon': continue
            xy=np.asarray(poly.exterior.coords)[:-1];pp=np.insert(xy,1,high,axis=1)
            top=np.array([pp[[0,j,j+1]] for j in range(1,len(pp)-1)])
        for tri in top:
            q=Polygon(np.round(tri[:,[0,2]],5))
            if q.area>1e-5:
                polygons.append(q);triangles.append(tri)
    floor=unary_union(polygons).buffer(.0003,join_style='mitre').buffer(-.0003,join_style='mitre')
    return floor,Decks(triangles)


def stock_edges(b):
    result=[]
    for i,t in b.mesh.items():
        p=b.old[i];code=int(p.get('id'))
        if code in STRAIGHT:
            lo,hi=b.lo[code],b.hi[code]
            r=world(p,[[0.,lo[1],lo[2]],[0.,lo[1],hi[2]]]);y=float(r[:,1].mean())
            result.append((i,y,LineString(r[:,[0,2]])))
        elif 816<=code<=823:
            shell=MultiPoint(t[...,[0,2]].reshape(-1,2)).convex_hull
            if shell.geom_type=='Polygon':result.append((i,float(t[...,1].min()),shell.exterior))
    return result


def blockers(b,layer,keys,path):
    covered=[];threshold=layer+.39
    for i,t in b.mesh.items():
        code=int(b.old[i].get('id'))
        if i in keys or (code not in (0,5,701) and code not in ACCESS): continue
        t0=t.reshape(-1,3);lo,hi=t0.min(0),t0.max(0)
        if code in ACCESS:
            # The opening is at the upper end of the flight or ladder.
            if abs(hi[1]-layer)>.31: continue
            q=t0[t0[:,1]>hi[1]-.58]
            if len(q)<3: continue
            footprint=MultiPoint(q[:,[0,2]]).convex_hull.buffer(.115)
        else:
            if not (lo[1]-.001<threshold<hi[1]) or hi[1]-lo[1]<.26: continue
            a=t.reshape(-1,3);e=np.roll(t,-1,axis=1).reshape(-1,3);d=e-a
            mask=((a[:,1]<=threshold)&(e[:,1]>=threshold)|(e[:,1]<=threshold)&(a[:,1]>=threshold))&(abs(d[:,1])>1e-8)
            p=a[mask]+((threshold-a[mask,1])/d[mask,1])[:,None]*d[mask]
            if len(p)<3: continue
            polygon=MultiPoint(p[:,[0,2]]).convex_hull
            if polygon.area<.16 and max(hi[0]-lo[0],hi[2]-lo[2])<.41:continue
            footprint=polygon.buffer(.043,join_style='mitre')
        if footprint.intersects(path):covered.append(footprint)
    return unary_union(covered)


def linear(q):
    if q.geom_type in ('LineString','LinearRing'):
        yield from (q,) if not q.is_empty else ()
    elif hasattr(q,'geoms'):
        for part in q.geoms:
            yield from linear(part)


def make_rail(b,a,c,layer):
    delta=c-a;length=float(np.linalg.norm(delta));z=delta/length
    x=unit(np.cross(UP,z));frame=np.column_stack((x,np.cross(z,x),z))
    code=min((808,809,810,811,812,813,814,815),key=lambda k:abs(length-(b.hi[k][2]-b.lo[k][2]-.05)))
    sp=b.hi[code]-b.lo[code];size=[.96,.90/sp[1],length/(sp[2]-.05)]
    return b.stock_part(code,'Continuous upper platform railing',(a+c)*.5,size,frame,color='7B8585',
                        group=UPPER,source=['actual saved platform',layer])


def railings(b):
    old=stock_edges(b)
    for label,y,ids in PLATFORMS:
        floor,field=flat_surfaces(b,ids)
        if floor.is_empty: raise ValueError(f'No saved floor for {label}')
        inner=floor.buffer(-INSET,join_style='mitre')
        polygons=[inner] if inner.geom_type=='Polygon' else list(inner.geoms)
        contours=unary_union([g.exterior for g in polygons if g.area>.16]).simplify(.018)
        skip=blockers(b,y,ids,contours)
        accessible=contours.difference(skip)
        existing=[line.buffer(.18,cap_style='flat') for i,h,line in old if abs(h+.022-y)<.145 and line.distance(accessible)<.20]
        already=unary_union(existing)
        open_path=accessible.difference(already)
        created=[]
        for line in linear(open_path):
            if line.length<.22:continue
            xy=np.asarray(line.coords)
            for start,end in zip(xy,xy[1:]):
                length=float(np.linalg.norm(end-start))
                if length<.20:continue
                for q0,q1 in zip(*[np.linspace(start,end,max(2,int(np.ceil(length/4.3))+1))[j:] for j in (0,1)]):
                    lo,hi=[float(field.y(*q)) for q in (q0,q1)]
                    if not np.isfinite([lo,hi]).all() or abs(lo-hi)>.085:continue
                    a,c=[np.insert(q,1,h-.018) for q,h in ((q0,lo),(q1,hi))]
                    i=make_rail(b,a,c,label);created.append(i)
                    b.details['railings'].append(dict(id=i,layer=label,decks=ids,ends=[a.tolist(),c.tolist()]))
        b.details['platforms'].append(dict(label=label,datum_y_m=y,deck_ids=ids,added=created,
                accessible_m=float(accessible.length),missing_before_m=float(open_path.length)))
        print(label,len(created),'new rails',round(accessible.length,1),round(open_path.length,1))
