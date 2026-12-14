"""Source-derived raised cowl shelves and open cages for Schlieffen V24."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import json
import math
import sys
from xml.etree import ElementTree as ET

import numpy as np
from shapely import constrained_delaunay_triangles, union_all
from shapely.geometry import MultiPoint, Point, Polygon
from shapely.geometry.polygon import orient as orient_polygon

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[2]/"work"
sys.path[:0] = [str(HERE.parent), str(Path.home()/".codex/skills/navalart-native-shipwright/scripts"),
                str(WORK/"schlieffen_v4"), str(next(WORK.glob("*07_5000/orientation.py")).parent)]
from source import load_source
from sections import components
from native_geometry import fmt, F, make_round_hull, make_vertex_hull, mesh, ray_hits, rotation, volume
from orientation import orient, forward_score

BASE = HERE.parent/"input.na"
OBJ = HERE.parent/"reference.obj"
OUT = HERE/"branch.na"
SOURCE = {
    "fore": ("gsb038_schlieffen_1944_midfront_254", 12.30375, "4d4c5355", "87ffd7b6",
             range(9483,9501), range(9501,9519), range(43062,43082), range(43091,43154)),
    "aft": ("gsb038_schlieffen_1944_midback_59", -9.747, "5a5d0b6a", "04edc764",
            range(9529,9547), range(9547,9565), range(43234,43248), range(43255,43318)),
}
RING_START, RING_END = 64075, 64131
SHELF_BOTTOM, SHELF_RIM, SHELF_INNER = 22.629, 23.0385, 23.4165
STACK_TOP = 25.5795
THICKNESS = .034
stock = dict(np.load(WORK/"schlieffen_v24/funnels/stock.npz"))
tree = ET.parse(BASE)
ship = tree.find("ship")
parts = {int(p.get("instanceId")):p for p in ship.findall("part")}
pivot = {i:np.array([float(p.find("position").get(k)) for k in "xyz"]) for i,p in parts.items()}
source = load_source(OBJ, {s[0] for s in SOURCE.values()})
created, removed, altered, records = {}, set(), set(), {}
roles, seams, collars, probes = defaultdict(list), [], [], {}
next_id = 150001


def add(part, label, role):
    global next_id
    part.set("instanceId", str(next_id))
    created[next_id] = part
    roles[label,role].append(next_id)
    next_id += 1
    return next_id-1


def block(vertices, label, role, color, physics=True):
    vertices = np.asarray(vertices)
    try:
        idx = orient(vertices)
    except ValueError:
        above=vertices.copy()
        above[:4,2]-=.00002
        try:
            idx=orient(above)
            vertices=above
        except ValueError:
            below=vertices.copy()
            below[:4,2]+=.00002
            idx=orient(below)
            vertices=below
    part = make_vertex_hull(next_id, vertices[idx], color=color, armor=0,
                            physics=physics, decimals=7)
    return add(part, label, role)


def tube_world(part):
    coord = lambda tag: np.array([float(part.find(tag).get(k)) for k in "xyz"])
    return (stock[part.get("id")]*coord("scale")) @ rotation(part.find("rotation")).T + coord("position")


def stock_part(kind, pos, scale, yaw, label, role, color):
    p = ET.Element("part", id=str(kind), ignorePhysics="true")
    for tag, values in (("position",pos), ("rotation",(0,yaw,0)), ("scale",scale)):
        ET.SubElement(p, tag, **{k:fmt(v,7) for k,v in zip("xyz", values)})
    ET.SubElement(p,"color",hex=color,gloss="0")
    ET.SubElement(p,"armor",value="0")
    return add(p,label,role)


def cloud(t):
    return np.unique(np.round(t.reshape(-1,3),7),axis=0)


def ring(p, y, cz, expect=26):
    q = p[np.isclose(p[:,1], y)][:,[0,2]]
    q = q[np.argsort(np.arctan2(q[:,1]-cz,q[:,0]))]
    assert len(q)==expect,(y,len(q))
    return q


def ring_sectors(outer,inner):
    for i in range(len(outer)):
        j = (i+1)%len(outer)
        yield (outer[i],outer[j],inner[j],inner[i])


def ordered_verts(points, low, high):
    """Outside perimeter, counterclockwise viewed on the XZ plane."""
    q = np.asarray(points)[[0,1,3,2]]
    return np.vstack((np.c_[q[:,0],low(q),q[:,1]],np.c_[q[:,0],high(q),q[:,1]]))


def levels(y):
    return lambda coords: np.full(len(coords),y)


def faceted_height(cowl, points):
    # On shared source edges both adjacent facet evaluations agree.
    t = cowl[:,:,[0,2]]
    base = t[:,0]
    e0,e1 = t[:,1]-base,t[:,2]-base
    det=e0[:,0]*e1[:,1]-e0[:,1]*e1[:,0]
    nonsingular = abs(det)>1e-10
    delta = points[:,None,:]-base
    d0=(delta[:,:,0]*e1[:,1]-delta[:,:,1]*e1[:,0])/np.where(nonsingular,det,1)
    d1=(e0[:,0]*delta[:,:,1]-e0[:,1]*delta[:,:,0])/np.where(nonsingular,det,1)
    score = np.minimum(np.minimum(d0,d1),1-d0-d1)
    score[:,~nonsingular] = -np.inf
    j = score.argmax(axis=1)
    rows = np.arange(len(j))
    assert min(score[rows,j]) > -.005, (points[score[rows,j]<=-.005],score[rows,j])
    yt = cowl[j,:,1]
    return yt[:,0]+d0[rows,j]*(yt[:,1]-yt[:,0])+d1[rows,j]*(yt[:,2]-yt[:,0])


def vent_hole(part):
    tr = tube_world(part)
    p = pivot[int(part.get("instanceId"))][[0,2]]
    coord=lambda tag: np.array([float(part.find(tag).get(k)) for k in "xyz"])
    structure = stock["1148"].reshape(-1,3)
    radius = np.linalg.norm(structure[:,[0,2]],axis=1)
    plane = structure[np.isclose(radius,.45),:][:,[0,2]]
    ang = (np.arange(8)+.5)*math.tau/8
    co=math.cos(math.pi/8)
    # The inscribed polygon is circumscribed around the actual tube bore, below the .5 outer radius.
    unit = np.c_[np.cos(ang),np.sin(ang)]*(.4502/co)
    points = (np.c_[unit[:,0],np.zeros(8),unit[:,1]]*coord("scale"))@rotation(part.find("rotation")).T
    hole = Polygon(points[:,[0,2]]+p)
    inner = MultiPoint((np.c_[plane[:,0],np.zeros(len(plane)),plane[:,1]]*coord("scale")
                           @ rotation(part.find("rotation")).T)[:,[0,2]]+p).convex_hull
    assert hole.buffer(1.e-7).covers(inner)
    return hole,inner,tr


def convex_cells(shape):
    # Constrained triangulation respects the true annulus edges and bores.
    # Join triangle pairs and collinear continuations into native quads.
    pieces = [p for p in constrained_delaunay_triangles(shape).geoms if p.area>1e-10]
    while True:
        edges={}
        for i,p in enumerate(pieces):
            cs=list(p.exterior.coords)
            for a,b in zip(cs,cs[1:]):
                edges.setdefault(tuple(sorted((a,b))),[]).append(i)
        best=None
        for edge,pair in edges.items():
            if len(pair)!=2:
                continue
            i,j=pair
            p=pieces[i].union(pieces[j]).simplify(1.e-9)
            if p.geom_type!="Polygon" or len(p.exterior.coords)>5 or p.interiors:
                continue
            if p.convex_hull.area-p.area>1e-10:
                continue
            weight=math.dist(*edge)
            if best is None or weight>best[0]:
                best=weight,i,j,p
        if best is None:
            break
        _,i,j,p=best
        pieces[i]=p
        pieces.pop(j)
    for p in pieces:
        pts=list(orient_polygon(p,1).exterior.coords)[:-1]
        if len(pts)==3:
            j=max(range(3),key=lambda i: math.dist(pts[i],pts[(i+1)%3]))
            end=np.asarray(pts[(j+1)%3])
            a=np.asarray(pts[j])
            inward=(np.asarray(pts[(j+2)%3])-(a+end)*.5)*-1.e-7
            pts.insert(j+1,tuple((a+end)*.5+inward))
        if len(pts)!=4:
            raise ValueError(pts)
        yield np.asarray(pts)


def nearest_lines(v, line):
    a,b=line[:-1],line[1:]
    e=b-a
    f=np.clip(np.sum((v[:,None]-a)*e,axis=2)/np.sum(e*e,axis=1),0,1)
    return np.linalg.norm(v[:,None]-(a+f[:,:,None]*e),axis=-1).min(axis=1)


def rod(a,b,label,role, radius=.0175):
    a,b = np.array(a),np.array(b)
    add(make_round_hull(next_id,a,radius,b,radius,color="343A3C",
                        armor=0,physics=False,decimals=7),label,role)


def cage(meshes,label):
    tip_heights=[25.629,26.0295,26.0715,26.349,26.496,26.538,26.0835]
    cross_sections = []
    errors = []
    for t in meshes:
        v=cloud(t)
        if not (np.isclose(v[:,1].max(),26.538) and len(t) in (210,120,90)):
            continue
        apex = tuple(v[np.isclose(v[:,1],26.538)][0])
        contact = v[np.isclose(v[:,1],25.578)]
        graph = defaultdict(set)
        for tri in np.round(t,7):
            mask=np.isin(tri[:,1],tip_heights)
            for i,j in ((0,1),(1,2),(2,0)):
                if mask[i] and mask[j] and np.linalg.norm(tri[i]-tri[j])>.15:
                    a,b=tuple(tri[i]),tuple(tri[j])
                    graph[a].add(b)
                    graph[b].add(a)
        section=[]
        for child in sorted(graph[apex]):
            trail=[apex,child]
            while len(graph[trail[-1]])>1:
                nxt=graph[trail[-1]]-{trail[-2]}
                assert len(nxt)==1
                trail.append(next(iter(nxt)))
            tip=np.asarray(trail)
            nearest=np.argsort(np.linalg.norm(contact[:,[0,2]]-tip[-1,[0,2]],axis=1))[:3]
            center=tip.copy()
            center[:,1]-=.018
            end=contact[nearest].mean(0)
            center[-1,[0,2]]=end[[0,2]]
            center[-1,1]=STACK_TOP-.006
            # Two-span rise gets three rods when a third is needed at the eave.
            keep=[0,2,3,4]
            line=center[keep]
            errors.extend(nearest_lines(center,line))
            for a,b in zip(line,line[1:]):
                rod(a,b,label,"cage")
            if np.ptp(tip[:,2])<1e-7:
                section.append(line)
        if len(section)==2:
            cross_sections.extend(section)
    zlevels=sorted(set(round(line[0,2],4) for line in cross_sections))
    assert len(zlevels)==2,zlevels
    for x in [-1.92,-1.28,-.64,0.,.64,1.28,1.92]:
        endpoint=[]
        for z in zlevels:
            line=next(line for line in cross_sections if abs(line[0,2]-z)<1.e-4 and line[-1,0]*x>=0)
            order=np.argsort(line[:,0])
            y=np.interp(x,line[order,0],line[order,1])
            endpoint.append([x,y,z])
        rod(*endpoint,label,"cage ties",.014)
    return float(max(errors))


def add_rail(meshes,label,cz):
    t = np.concatenate([a for a in meshes if a[:,:,1].min()>23.22 and
                        a[:,:,1].max()<23.27 and np.ptp(a[:,:,2])>2])
    q=cloud(t)
    radius=float(q[:,0].max())
    outer_zlo,outer_zhi=q[:,2].min(),q[:,2].max()
    # Stock 1530 is one native semicircular flat rail, 1515 one straight.
    half=stock["1530"]
    straight=stock["1515"]
    rx=radius/float(half[:,:,0].max())
    rz0=float(half[:,:,2].max())
    ya=float(q[:,1].min())
    yb=float(q[:,1].max())
    cap_zs=[outer_zlo+radius,outer_zhi-radius]
    for yaw,zc in [(180,cap_zs[0]),(0,cap_zs[1])]:
        stock_part(1530,(0,(ya+yb)/2,zc),(rx,(yb-ya)/.04,radius/rz0),
                   yaw,label,"rail semicircle","34383B")
    for side in (-1,1):



        if label=="fore":
            gaps=[(11.892,12.492)]
        elif side==1:
            gaps=[(-10.134,-9.534)]
        else:
            gaps=[(-10.134,-9.534)]
        bounds=[cap_zs[0],*sum(([a,b] for a,b in gaps),[]),cap_zs[1]]
        radial_width=.033
        for lo,hi in zip(bounds[::2],bounds[1::2]):
            stock_part(1515,(side*(radius-radial_width),(ya+yb)/2,(lo+hi)/2),
                       ((hi-lo)/np.ptp(straight[:,:,0]),(yb-ya)/.04,radial_width/.17),
                       90*side,label,"rail straight","34383B")
    return float(radius)


for label,(obj,cz,bodymat,railmat,oldrim,oldshell,vents,oldcage) in SOURCE.items():
    tmat={mat.split("-")[0]:f for (name,mat),f in source.items() if name==obj}
    def region(t):
        return t[(t[:,:,1].max(1)>22)&(t[:,:,1].min(1)<29)&
                 (np.abs(t[:,:,2]-cz).max(1)<6)&(np.abs(t[:,:,0]).max(1)<5)]
    body=components(region(tmat[bodymat]))
    detail=components(region(tmat[railmat]))
    cowl=next(t for t in body if len(t)==76 and np.isclose(t[:,:,1].max(),SHELF_INNER))
    shell=next(t for t in body if len(t)==180 and np.isclose(t[:,:,1].max(),STACK_TOP))
    pts=cloud(cowl)
    outer=ring(pts,SHELF_RIM,cz)
    inner=ring(pts,SHELF_INNER,cz)
    stack=cloud(shell)
    innertop=stack[np.isclose(stack[:,1],STACK_TOP)][:,[0,2]]
    wdist=np.linalg.norm(innertop[None,:,:]-inner[:,None,:],axis=-1)
    outtop=innertop[np.argmin(wdist,axis=1)]
    wallin=innertop[np.argsort(wdist,axis=1)[:,1]]
    assert np.max(np.linalg.norm(outtop-inner,axis=1))<.002
    inner_in = inner + (wallin-outtop)
    stack_stations=[]
    stack_edges=[]
    for q in ring_sectors(inner,inner_in):
        v=ordered_verts(q,levels(SHELF_BOTTOM),levels(STACK_TOP))
        idx=block(v,label,"shell","303437")
        stack_stations.append(idx)
        stack_edges.append(v[[0,2,4,6]])
    for j,i in enumerate(stack_stations):
        seams.append((stack_stations[j-1],i,stack_edges[j]))
    holes=[]
    for i in vents:
        p=parts[i]
        p.find("position").set("y",fmt((22.6065+23.682)/2,7))
        p.find("scale").set("y",fmt(23.682-22.6065,7))
        altered.add(i)
        hole,bore,_=vent_hole(p)
        holes.append(hole)
        probes[i]=(label,bore)
    holes=union_all(holes)
    removed.update(oldrim)
    removed.update(oldshell)
    removed.update(oldcage)
    old_related=[i for i,p in parts.items() if (pivot[i][2]>0)==(label=="fore") and
                 (50001<=i<=50455 or 43336<=i<=43369 or RING_START<=i<RING_END)]
    removed.update(old_related)
    hfun=lambda coords: faceted_height(cowl,coords)
    for sector in ring_sectors(outer,inner):
        zone=Polygon(sector).difference(holes)
        for piece in convex_cells(zone):
            v=ordered_verts(piece,lambda q:hfun(q)-THICKNESS,hfun)
            idx=block(v,label,"shelf","68747A")
            collars.append((label,idx,piece,hfun(piece)))
    crown_error=cage(detail,label)
    radius=add_rail(detail,label,cz)
    records[label]={"removed":len(oldrim)+len(oldshell)+len(oldcage)+len(old_related),
                    "reused_tubes":len(vents),"cage_max_centerline_approx_m":crown_error,
                    "rail_radius_m":radius,"source_collar_y_m":[SHELF_RIM,SHELF_INNER],
                    "shelf_perimeter_m":Polygon(outer).length,
                    "smoke_aperture_area_m2":Polygon(inner_in).area,
                    "outboard_shelf_clearance_m":SHELF_RIM-THICKNESS-SHELF_BOTTOM,
                    "cage_peak_y_m":26.5375}
    print(label, Counter({role:len(ids) for (name,role),ids in roles.items() if name==label}), records[label])

for i in sorted(removed):
    ship.remove(parts[i])
at=next(n for n,p in enumerate(ship) if p.tag!="part")
for p in created.values():
    ship.insert(at,p)
    at+=1
for g in ship.findall("partGroups/group"):
    ids=[int(i) for i in g.get("ids").split(",") if i]
    assert int(g.get("primary")) not in removed
    ids=[i for i in ids if i not in removed]
    if g.get("hotkey")=="0":
        ids+=list(created)
    g.set("ids",",".join(map(str,ids)))
ET.indent(tree,space="  ")
tree.write(OUT, encoding="utf-8", xml_declaration=True)

saved={int(p.get("instanceId")):p for p in ET.parse(OUT).findall("ship/part")}
geometry={i:mesh(saved[i]) for i in created if saved[i].get("id") in ("0","701")}
forward=[forward_score(geometry[i][0]) for i in geometry if saved[i].get("id")=="701"]
assert min(min(q) for q in forward)>0
volumes=[volume(v,f) for v,f in geometry.values()]
assert min(volumes)>1.e-10
gap=0
for a,b,points in seams:
    av=geometry[a][0]
    bv=geometry[b][0]
    for p in points:
        ai=np.argmin(np.linalg.norm(av-p,axis=1))
        bi=np.argmin(np.linalg.norm(bv-p,axis=1))
        gap=max(gap,float(np.linalg.norm(av[ai]-bv[bi])))
assert gap<.001
top_triangles=defaultdict(list)
for label,i,_,_ in collars:
    v,f = geometry[i]
    top_triangles[label].append(v[f])
parts_checks={}
for label in SOURCE:
    shelf=[i for name,i,_,_ in collars if name==label]
    crown_all=sum((roles[label,s] for s in ["cage","cage ties"]),[])
    proj={i:MultiPoint(geometry[i][0][:,[0,2]]).convex_hull for i in shelf}
    saved_union=union_all(list(proj.values()),grid_size=1.e-7)
    bore_max_area=max(saved_union.intersection(b).area for l,b in probes.values() if l==label)
    assert bore_max_area<1.e-6
    samples=0
    shell_surface=np.concatenate([geometry[i][0][geometry[i][1]] for i in roles[label,"shell"]+crown_all])
    for qx in (-1.52,-.87,-.35,.35,.87,1.52):
        for dz in (-1.35,-.35,.35,1.35):
            hit=ray_hits((qx,27,SOURCE[label][1]+dz),(0,-1,0),shell_surface)
            samples+=not len(hit)
    assert samples>=16
    # Edge coverage after real save quantization. No artificial in-plane closure.
    matches = defaultdict(list)
    for name,i,piece,height in collars:
        if name!=label:
            continue
        for (x,z),y in zip(piece,height):
            for level in (y,y-THICKNESS):
                expect = np.array([x,level,z])
                v = geometry[i][0]
                actual = v[np.argmin(np.linalg.norm(v-expect,axis=1))]
                matches[tuple(expect.round(6))].append(actual)
    repeat_seams=[np.array(v) for v in matches.values() if len(v)>1]
    shelf_gap=max(float(np.linalg.norm(v[:,None]-v[None,:],axis=-1).max()) for v in repeat_seams)
    assert shelf_gap<.001
    records[label].update(shelf_common_vertices=len(repeat_seams),max_shelf_vertex_gap_m=shelf_gap)
    expected=union_all([Polygon(p) for l,i,p,_ in collars if l==label],grid_size=1.e-7)
    union_difference=expected.symmetric_difference(saved_union).area
    assert union_difference<1.0e-5,(label,union_difference)
    records[label].update(added=sum(len(ids) for (name,role),ids in roles.items() if label==name),
                          new_shelf_pieces=len(shelf),maximum_vent_bore_overlap_m2=bore_max_area,
                          smoke_mouth_clear_rays=int(samples),
                          smoke_mouth_sample_rays=24,
                          shelf_plan_difference_after_readback_m2=union_difference)

report={"input_sha256":sha256(BASE.read_bytes()).hexdigest(),"source_obj_sha256":sha256(OBJ.read_bytes()).hexdigest(),
        "result_sha256":sha256(OUT.read_bytes()).hexdigest(),"sections":records,
        "added":len(created),"removed":len(removed),"altered":len(altered),"net":len(created)-len(removed),
        "new_min_abcd_normal_and_offset":np.min(forward,axis=0).tolist(),
        "min_added_mesh_volume_m3":min(volumes),"max_stack_seam_m":gap,
        "added_ids":sorted(created),"removed_ids":sorted(removed),"altered_ids":sorted(altered),
        "game_runtime_test":False}
(HERE/"report.json").write_text(json.dumps(report,indent=2),"utf-8")
print("caps",len(removed),"->",len(created),"net",len(created)-len(removed),"seam",gap)






