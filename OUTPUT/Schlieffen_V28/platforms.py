"""Rebuild separate bridge galleries and the two funnel walkways from the OBJ."""
from collections import defaultdict

import numpy as np
from shapely import constrained_delaunay_triangles, get_parts, set_precision
from shapely.geometry import LineString, box
from shapely.ops import polygonize, unary_union

from builder import tier_corners
from geometry import color, deck_polygons, ng, profile, vector
from native_core import Material, hull0
from study import AFT, AFT_WOOD, FORWARD, FORWARD_ALLOY, FORWARD_WOOD


GALLERIES = (
    dict(obj_height=10.3785, bottom=10.240, substrate=10.378, top=10.406,
         stairs=(62076,62084), opening=(30.441,31.6785),
         steel=(9734,9735,9736,9739,9742,9743,9744,9747,31101,31103,
                62251,62252,62255,62257,62258,62274,62275,62278,62279,62280),
         oak=(62094,62095,62096,62097,62098,62110,62112,62118),
         rails=(30054,30055)),
    dict(obj_height=12.7785, bottom=12.620, substrate=12.778, top=12.806,
         stairs=(62077,62085), opening=(27.441,28.6785),
         steel=(12525,12527,12529,12530,12531,12532,12534,12536,12538,12539,
                12540,12541,62260,62261,62262,62265,62282,62283,62284,62287,
                130003,130005),
         oak=(62134,62135,62136,62137,62138,62139,62141,62145,62146,62147,
              62148,62149,62150,62152,130002,130004,130006),
         rails=(11844,11845,11846,11847)),
)

FUNNELS = (
    dict(part=270070, obj=(FORWARD,FORWARD_WOOD), z=(4.35,19.20),
         old=tuple(range(270096,270102)), tubs=(64000,64005,64020,64021),
         ladders=(62079,62087), rails=()),
    dict(part=270071, obj=(AFT,AFT_WOOD), z=(-21.46,-3.40),
         old=tuple(range(270102,270113)), tubs=(64010,64015,64041,64042),
         ladders=(), rails=(*range(9997,10005),*range(10032,10040))),
)


def clean(shape, minimum_area=.003):
    parts = get_parts(set_precision(shape, .00001))
    return unary_union([p for p in parts if p.geom_type == 'Polygon' and p.area >= minimum_area])


def planar_edges(shape):
    return [dict(exterior=np.asarray(p.exterior.coords).round(5).tolist(),
                 holes=[np.asarray(r.coords).round(5).tolist() for r in p.interiors])
            for p in get_parts(shape) if p.geom_type == 'Polygon']


def gallery(b, spec):
    source = deck_polygons(b.src[FORWARD,FORWARD_ALLOY],spec['obj_height'],.001)
    b.remove((*spec['steel'],*spec['oak']))
    result = []
    for side, xlim in (('port',(-6.10,-4.48)),('starboard',(4.48,6.10))):
        footprint = clean(source.intersection(box(xlim[0],23.60,xlim[1],35.0)))
        # The wood follows each separate plate with a slim exposed steel edge.
        # A mitre keeps the ladder notch square rather than rounding out the jambs.
        veneer = clean(footprint.buffer(-.050,join_style='mitre'))
        steel = b.slab(footprint,spec['bottom'],spec['substrate'],
                       role='gallery_steel',template=spec['steel'][0])
        oak = b.slab(veneer,spec['substrate'],spec['top'],
                     role='gallery_wood',template=spec['oak'][0],physics=False)
        x0,x1 = sorted((-5.34,-4.4985) if side=='port' else (4.4985,5.34))
        z0,z1 = spec['opening']
        result.append(dict(side=side,source_level=spec['obj_height'],bottom=spec['bottom'],
                           substrate=spec['substrate'],top=spec['top'],steel=steel,wood=oak,
                           plan=planar_edges(footprint),wood_plan=planar_edges(veneer),
                           opening=[x0,z0,x1,z1],
                           stair=spec['stairs'][0 if side=='port' else 1],
                           existing_rails=list(spec['rails']),source_area=footprint.area))
    return result


def tube_section(t, y):
    segments = [LineString(seg[:,[0,2]]) for seg in profile(t,1,y)]
    lines = unary_union([set_precision(line,.00001) for line in segments])
    return max(polygonize(lines),key=lambda p:p.area)


def stock_tub_joint(b, ident, deck):
    mesh = b.geo[ident]
    lo,hi = mesh.min((0,1)),mesh.max((0,1))
    center = vector(b.parts[ident],'position')
    chord = float(center[0])
    outside = (chord,8.9) if chord>0 else (-8.9,chord)
    inside = (chord-.13,chord) if chord>0 else (chord,chord+.13)
    z0,z1 = lo[2].round(5),hi[2].round(5)
    trim = box(outside[0],z0-.090,outside[1],z1+.090)
    joint = box(inside[0],z0,inside[1],z1)
    return deck.difference(trim).union(joint)


def planar_panels(shape):
    """Join neighboring triangles into convex four-corner panels where possible."""
    triangles = get_parts(constrained_delaunay_triangles(shape))
    edges = defaultdict(list)
    for i, tri in enumerate(triangles):
        pts = list(tri.exterior.coords)
        for a,d in zip(pts,pts[1:]):
            edges[tuple(sorted((a,d)))].append(i)
    candidates = sorted(((-LineString(edge).length,ids) for edge,ids in edges.items() if len(ids)==2),
                        key=lambda item:item[0])
    paired = set()
    for _,(i,j) in candidates:
        if i in paired or j in paired:
            continue
        combined = triangles[i].union(triangles[j]).simplify(.0000001)
        if combined.geom_type != 'Polygon' or len(combined.exterior.coords)!=5:
            continue
        if combined.convex_hull.area-combined.area > .00000001:
            continue
        yield np.asarray(combined.exterior.coords)[:-1]
        paired.update((i,j))
    for i, tri in enumerate(triangles):
        if i not in paired:
            yield np.asarray(tri.exterior.coords)[:-1]


def triangle_deck(points,bottom,top,material):
    """Exact stock 0 prism with its fore height clipped at the triangle apex."""
    longest = int(np.argmax(np.linalg.norm(points-np.roll(points,-1,axis=0),axis=1)))
    a,b,c = np.roll(points,-longest,axis=0)
    base = b-a
    breadth = np.linalg.norm(base)
    base /= breadth
    midpoint = (a+b)/2
    toward = c-midpoint
    normal = toward-base*(toward@base)
    depth = np.linalg.norm(normal)
    normal /= depth
    yaw = np.degrees(np.arctan2(normal[0],normal[1]))
    offset = float(toward@np.array([-normal[1],normal[0]]))/breadth
    center = midpoint+normal*depth/2
    data = dict(length=depth,height=breadth,frontWidth=top-bottom,backWidth=top-bottom,
                heightScale=0,heightOffset=offset)
    return hull0(data,(center[0],(bottom+top)/2,center[1]),(0,yaw,90),material)


def funnel_panels(b,shape,bottom,top,template):
    source = b.original[template]
    material = Material(color(source),float(source.find('armor').get('value',0)),
                        source.get('ignorePhysics')!='true',float(source.find('color').get('gloss',0)))
    ids = []
    for corners in planar_panels(shape):
        if len(corners)==4:
            a,d,e,f = corners
            bars = tier_corners(a,d,f,e,bottom,top)
            ids.append(b.hex(bars,template=template,role='funnel_walkway'))
        else:
            piece = triangle_deck(corners,bottom,top,material)
            ids.append(b.add(piece,role='funnel_walkway'))
    return ids


def funnel_walkway(b, spec):
    source_height = 18.3345
    bottom,top = 18.149,18.334
    za,zb = spec['z']
    original = deck_polygons(b.src[spec['obj']],source_height,.001).intersection(box(-8.0,za,8.0,zb))
    original = clean(original)
    deck = original
    for ident in spec['tubs']:
        deck = stock_tub_joint(b,ident,deck)

    # A few millimetres of seating inside the funnel skin keep the plate joined
    # along the curved mesh without a solid span through the stack interior.
    shell = tube_section(b.geo[spec['part']],(bottom+top)/2)
    cutout = shell.simplify(.010).buffer(-.011,join_style='mitre')
    deck = deck.difference(cutout)
    clear = []
    for ident in spec['ladders']:
        sec = np.concatenate([profile(b.geo[ident],1,y) for y in (18.150,18.2415,18.333)])
        low,high = sec.min((0,1)),sec.max((0,1))
        gap = box(low[0]-.04,low[2]-.02,high[0]+.04,high[2]+.03)
        deck = deck.difference(gap)
        clear.append(dict(stair=ident,opening=list(gap.bounds)))

    footprint = clean(deck.simplify(.003),.006)
    b.remove(spec['old'])
    steel = funnel_panels(b,footprint,bottom,top,spec['old'][0])
    return dict(funnel=spec['part'],source_level=source_height,bottom=bottom,top=top,
                steel=steel,source_area=original.area,plan=planar_edges(footprint),
                preserved_tubs=list(spec['tubs']),existing_rails=list(spec['rails']),
                openings=clear,core=planar_edges(cutout),
                removed_central_area=original.intersection(cutout).area)


def repair_mid_deck(b):
    """Close the marked forward deck between its adjacent seated profiles."""
    current = 30019
    aft = ng.mesh(b.parts[30018])[0][:4]
    fore = ng.mesh(b.parts[30020])[0][4:]
    b.hex(np.vstack((fore,aft)),iid=current,role='mid_deck_butt',color='6B777B')
    return dict(part=current,neighbors=[30018,30020],
                aft_vertices=aft.tolist(),fore_vertices=fore.tolist())


def apply(b):
    galleries = [result for spec in GALLERIES for result in gallery(b,spec)]
    funnels = [funnel_walkway(b,spec) for spec in FUNNELS]
    b.record['platforms'] = dict(galleries=galleries,funnels=funnels,
                                 mid_deck=repair_mid_deck(b))
