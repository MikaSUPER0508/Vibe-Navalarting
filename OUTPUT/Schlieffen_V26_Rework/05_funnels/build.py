"""Build two compact raised crowns from aligned OBJ stations and native rib presets."""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import math
import sys
import xml.etree.ElementTree as ET

import numpy as np
from shapely.geometry import LineString, MultiPoint, Polygon, Point
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
PREVIOUS = PROJECT/"OUTPUT/Schlieffen_V24_Repairs"
BASE = HERE.parent/"input.na"
OBJ = PREVIOUS/"reference.obj"
OUT = HERE/"branch.na"
WORK = PROJECT/"work"
sys.path[:0] = [
    str(PREVIOUS), str(Path.home()/".codex/skills/navalart-native-shipwright/scripts"),
    str(WORK/"schlieffen_v4"), str(next(WORK.glob("*07_5000/orientation.py")).parent),
]
from source import load_source
from sections import components
from native_geometry import F, fmt, make_vertex_hull, make_round_hull, mesh, ray_hits, rotation, volume
from orientation import orders, forward_score

SOURCES = {
    "fore": ("gsb038_schlieffen_1944_midfront_254", 12.30375, "4d4c5355", "87ffd7b6",
             range(43062,43082), range(150001,150242), range(150242,150248), range(150235,150242)),
    "aft": ("gsb038_schlieffen_1944_midback_59", -9.747, "5a5d0b6a", "04edc764",
            range(43234,43248), range(150248,150439), range(150439,150445), range(150432,150439)),
}
RIM, INNER, BASE_Y, TOP_Y, THICKNESS = 23.0385, 23.4165, 22.629, 25.5795, .034
EXPECTED = "2de0fe1b9f79af754eea02dba976727074968f3e3ed046dea4f3e78195570e90"
tree = ET.parse(BASE)
ship = tree.find("ship")
parts = {int(p.get("instanceId")):p for p in ship.findall("part")}
assert sha256(BASE.read_bytes()).hexdigest() == EXPECTED
stock = dict(np.load(WORK/"schlieffen_v24/funnels/stock.npz"))
stock.update(dict(np.load(HERE/"stock.npz")))
source = load_source(OBJ, {s[0] for s in SOURCES.values()})
created, removed, replacement = {}, set(), {}
records, seams, datum = {}, [], {}
new_id = 250001


def append(part, ident=None):
    global new_id
    if ident is None:
        ident = new_id
        new_id += 1
        created[ident] = part
    else:
        replacement[ident] = part
    part.set("instanceId", str(ident))
    return ident


def cloud(t):
    return np.unique(np.round(t.reshape(-1,3),7),axis=0)


def ring(t, y, cz):
    p = t[np.isclose(t[:,1],y)][:,[0,2]]
    p = p[np.argsort(np.arctan2(p[:,1]-cz,p[:,0]))]
    assert len(p) == 26
    return p


def forward_angles(vertices):
    a,b,c = vertices[F[:2]].transpose(1,0,2)
    n = np.cross(b-a,c-a)
    return n[:,2], float(vertices[:4,2].mean()-vertices[4:,2].mean())


def block(q, low, high, color):
    # The corners come from the two contour rings, never a perturbed orientation aid.
    q = np.asarray(q)[[0,1,3,2]]
    low,high = np.broadcast_to(low,(4,)), np.broadcast_to(high,(4,))
    v = np.vstack([np.c_[q[:,0],low,q[:,1]],np.c_[q[:,0],high,q[:,1]]])
    choices = []
    for ind in orders:
        w = v[ind]
        zpart, offset = forward_angles(w)
        if zpart.min() > -1e-10 and zpart.sum() > 1e-8 and offset > 1e-7 and volume(w,F) > 1e-10:
            choices.append((forward_score(w)[0],w))
    if not choices:
        raise ValueError(("orientation on shared stations",v))
    w = max(choices,key=lambda pair:pair[0])[1]
    return append(make_vertex_hull(new_id,w,color=color,armor=0,physics=True,decimals=7))


def intersect_ring_coord(apex, target, middle):
    end = apex + 2*(target-apex)
    g = LineString([apex,end]).intersection(middle)
    assert g.geom_type == "Point",g
    return np.asarray(g.coords[0])


def native_world(part):
    coord = lambda name: np.array([float(part.find(name).get(k)) for k in "xyz"])
    return (stock[part.get("id")]*coord("scale")) @ rotation(part.find("rotation")).T + coord("position")


def line_distance(a, b):
    e = np.diff(b,axis=0)
    d = a[:,None]-b[None,:-1]
    s = np.clip(np.sum(d*e,axis=2) / np.sum(e*e,axis=1),0,1)
    return np.min(np.linalg.norm(d-s[:,:,None]*e,axis=2),axis=1)


def euler_zxy(matrix):
    pitch = np.arcsin(np.clip(-matrix[1,2],-1,1))
    if abs(np.cos(pitch)) > 1e-8:
        yaw = np.arctan2(matrix[0,2],matrix[2,2])
        roll = np.arctan2(matrix[1,0],matrix[1,1])
    else:
        yaw = np.arctan2(-matrix[2,0],matrix[0,0])
        roll = 0
    return np.degrees([pitch,yaw,roll])%360


def make_rib(center, axes, scale):
    p = ET.Element("part",id="1528")
    for tag,data in (("position",center),("rotation",euler_zxy(axes)),("scale",scale)):
        ET.SubElement(p,tag,**{k:fmt(v,8) for k,v in zip("xyz",data)})
    ET.SubElement(p,"color",hex="343A3C",gloss="0")
    ET.SubElement(p,"armor",value="0")
    assert np.max(np.abs(rotation(p.find("rotation"))-axes))<1e-7
    return p


def cage_profiles(detail):
    # Weld only exact source crest vertices and walk each radial rib from its apex.
    heights = [25.629,26.0295,26.0715,26.349,26.496,26.538,26.0835]
    result = []
    for t in detail:
        v = cloud(t)
        if not (np.isclose(v[:,1].max(),26.538) and len(t) in (210,120,90)):
            continue
        top = tuple(v[np.isclose(v[:,1],26.538)][0])
        plateau = v[np.isclose(v[:,1],25.578)]
        edges = defaultdict(set)
        for tri in np.round(t,7):
            valid = np.isin(tri[:,1],heights)
            for i,j in ((0,1),(1,2),(2,0)):
                if valid[i] and valid[j] and np.linalg.norm(tri[i]-tri[j])>.15:
                    a,b=tuple(tri[i]),tuple(tri[j])
                    edges[a].add(b)
                    edges[b].add(a)
        for neighbor in sorted(edges[top]):
            line = [top,neighbor]
            while len(edges[line[-1]])>1:
                nxt = edges[line[-1]]-{line[-2]}
                assert len(nxt)==1
                line.append(next(iter(nxt)))
            q = np.array(line)
            p = plateau[np.argsort(np.linalg.norm(plateau[:,[0,2]]-q[-1,[0,2]],axis=1))[:3]].mean(0)
            q[:,1] -= .018
            q[-1,[0,2]] = p[[0,2]]
            q[-1,1] = TOP_Y-.012
            # A source transverse rib is level in Z. Straighten its millimetric export residue.
            if np.ptp(q[:,2])<.001:
                q[:,2] = q[0,2]
            result.append(q)
    assert len(result)==14
    return result


def apply_rib(q,middle):
    a,b=q[[0,-1]].copy()
    b[[0,2]]=intersect_ring_coord(a[[0,2]],b[[0,2]],middle)
    u=b-a
    u[1]=0
    width=np.linalg.norm(u)
    u/=width
    up=np.array([0.,1.,0.])
    normal=np.cross(up,u)
    drop=a[1]-b[1]
    # True native 1528 centreline, using the middle of the 2.46–2.50m stock ring.
    theta=np.linspace(math.pi/2,0,7)
    surface=np.c_[2.48*np.cos(theta),np.zeros(len(theta)),2.48*np.sin(theta)]
    data = []
    for angle in np.radians(np.linspace(-15,0,121)):
        cosine,sine=np.cos(angle),np.sin(angle)
        x=cosine*u+sine*up
        z=-sine*u+cosine*up
        a_scale=(width*cosine-drop*sine)/2.48
        b_scale=(width*sine+drop*cosine)/2.48
        if min(a_scale,b_scale) <= .05:
            continue
        basis=np.column_stack([x,normal,z])
        center=a-b_scale*2.48*z
        scale=np.array([a_scale,1.,b_scale])
        trace=(surface*scale)@basis.T+center
        errors=line_distance(q,trace)
        data.append((np.max(errors),center,basis,scale,trace,errors))
    err,center,basis,scale,trace,errors=min(data,key=lambda d:d[0])
    idx=append(make_rib(center,basis,scale))
    return idx,q,trace,a,b,err


for label,(obj,cz,body_material,detail_material,tubes,old_pieces,rails,old_ties) in SOURCES.items():
    mats={mat.split("-")[0]:t for (name,mat),t in source.items() if name==obj}
    def region(t):
        return t[(t[:,:,1].max(1)>22)&(t[:,:,1].min(1)<29)&
                 (np.abs(t[:,:,2]-cz).max(1)<6)&(np.abs(t[:,:,0]).max(1)<5)]
    body=components(region(mats[body_material]))
    detail=components(region(mats[detail_material]))
    cowl=next(t for t in body if len(t)==76 and np.isclose(t[:,:,1].max(),INNER))
    shell=next(t for t in body if len(t)==180 and np.isclose(t[:,:,1].max(),TOP_Y))
    outer_ref=ring(cloud(cowl),RIM,cz)
    inner_ref=ring(cloud(cowl),INNER,cz)
    top=cloud(shell)
    rim_top=top[np.isclose(top[:,1],TOP_Y)][:,[0,2]]
    nearest=np.argsort(np.linalg.norm(rim_top[None,:,:]-inner_ref[:,None,:],axis=2),axis=1)
    bore_ref=inner_ref+rim_top[nearest[:,1]]-rim_top[nearest[:,0]]
    station=[*range(0,13,2),*range(13,26,2)]
    outer,inner,bore=(q[station] for q in (outer_ref,inner_ref,bore_ref))
    shell_ids,shelf_ids=[],[]
    shelf_seams,shell_seams=[],[]
    for i,j in zip(range(len(station)),np.roll(np.arange(len(station)),-1)):
        shelf_ids.append(block([outer[i],outer[j],inner[j],inner[i]],
                               np.array([RIM,RIM,INNER,INNER])-THICKNESS,
                               np.array([RIM,RIM,INNER,INNER]),"68747A"))
        shell_ids.append(block([inner[i],inner[j],bore[j],bore[i]],BASE_Y,TOP_Y,"303437"))
        shelf_seams.append(np.array([[outer[i,0],y,outer[i,1]] for y in (RIM-THICKNESS,RIM)]+
                                    [[inner[i,0],y,inner[i,1]] for y in (INNER-THICKNESS,INNER)]))
        shell_seams.append(np.array([[p[0],y,p[1]] for p in (inner[i],bore[i]) for y in (BASE_Y,TOP_Y)]))
    seams+=list(zip(np.roll(shelf_ids,1),shelf_ids,shelf_seams))
    seams+=list(zip(np.roll(shell_ids,1),shell_ids,shell_seams))
    middle=Polygon((inner+bore)/2).boundary
    ribs=[apply_rib(q,middle) for q in cage_profiles(detail)]
    ties=[]
    for i in old_ties:
        v,_=mesh(parts[i])
        ends=np.array([v[:24].mean(0),v[24:].mean(0)])
        for endpoint in ends:
            x,z=endpoint[[0,2]]
            candidates=[r[2] for r in ribs if abs(r[3][2]-z)<.001 and abs(r[4][2]-z)<.001
                        and x*r[4][0]>=0]
            assert candidates,(i,x,z)
            trace=candidates[0]
            order=np.argsort(trace[:,0])
            endpoint[1]=np.interp(x,trace[order,0],trace[order,1])
        ties.append(append(make_round_hull(i,ends[0],.014,ends[1],.014,
                                          color="343A3C",armor=0,physics=True,decimals=7),i))
    # The V25 ties are retained in place as selectable IDs, with endpoints reseated.
    removed.update(set(old_pieces)-set(old_ties))
    assert all(parts[i].get("id")=="1148" for i in tubes)
    datum[label]=dict(tubes=list(tubes),rails=list(rails),shelf=shelf_ids,shell=shell_ids,ribs=ribs,
                      ties=ties,outer=outer,inner=inner,bore=bore,
                      outer_ref=outer_ref,inner_ref=inner_ref,bore_ref=bore_ref)

for i in removed:
    ship.remove(parts[i])
for i,p in replacement.items():
    at=list(ship).index(parts[i])
    ship.remove(parts[i])
    ship.insert(at,p)
at=next(i for i,p in enumerate(ship) if p.tag!="part")
for p in created.values():
    ship.insert(at,p)
    at+=1
for group in ship.findall("partGroups/group"):
    ids=[int(i) for i in group.get("ids").split(",") if i]
    assert int(group.get("primary")) not in removed
    ids=[i for i in ids if i not in removed]
    if group.get("hotkey")=="0":
        ids+=list(created)
    group.set("ids",",".join(map(str,ids)))
ET.indent(tree,space="  ")
tree.write(OUT,encoding="utf-8",xml_declaration=True)

# Verify serialized actual geometry. Element order and every retained stream remain intact.
result={int(p.get("instanceId")):p for p in ET.parse(OUT).findall("ship/part")}
solids={i:mesh(result[i]) for i in created if result[i].get("id")=="701"}
min_edge,min_face,min_volume,min_offset=float("inf"),float("inf"),float("inf"),float("inf")
for i,(v,f) in solids.items():
    t=v[f]
    area=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)/2
    sizes=np.linalg.norm(t-np.roll(t,-1,axis=1),axis=2)
    n,d=forward_angles(v)
    assert min(n)>-1e-10 and sum(n)>1e-8 and d>1e-6
    assert min(area)>1e-5 and np.min(sizes)>.002 and volume(v,f)>1e-5
    assert result[i].get("ignorePhysics")!="true"
    min_edge=min(min_edge,float(sizes.min()))
    min_face=min(min_face,float(area.min()))
    min_volume=min(min_volume,volume(v,f))
    min_offset=min(min_offset,d)
gap=0.
for a,b,points in seams:
    q,r=solids[a][0],solids[b][0]
    qa=np.linalg.norm(points[:,None]-q,axis=2).argmin(1)
    rb=np.linalg.norm(points[:,None]-r,axis=2).argmin(1)
    assert len(set(qa))==len(set(rb))==4
    gap=max(gap,np.linalg.norm(q[qa]-r[rb],axis=1).max(),
            np.linalg.norm(q[qa]-points,axis=1).max(),np.linalg.norm(r[rb]-points,axis=1).max())
assert gap<=.001


def sample_outline(reference,reduced):
    ideal=Polygon(reference)
    compact=Polygon(reduced)
    return float(ideal.boundary.hausdorff_distance(compact.boundary))


def local_basis_arc(part):
    parameter=np.linspace(math.pi/2,0,7)
    nodes=np.c_[2.48*np.cos(parameter),np.zeros(len(parameter)),2.48*np.sin(parameter)]
    coord=lambda tag:np.array([float(part.find(tag).get(k)) for k in "xyz"])
    return (nodes*coord("scale"))@rotation(part.find("rotation")).T+coord("position")


for label,group in datum.items():
    st,sh=group["shelf"],group["shell"]
    ribs,ti=group["ribs"],group["ties"]
    ts=np.concatenate([v[f] for v,f in (solids[i] for i in st)])
    shaft=np.concatenate([v[f] for v,f in (solids[i] for i in sh)])
    shell_band=Polygon(group["inner"],[group["bore"]])
    reshaped_tie_gap=0.
    max_rib_source_error=0.
    max_rib_attach_gap=0.
    traces=[]
    for i,source_points,build_trace,a,b,error in ribs:
        p=result[i]
        actual=local_basis_arc(p)
        max_rib_attach_gap=max(max_rib_attach_gap,float(np.linalg.norm(actual[-1]-b)))
        max_rib_source_error=max(max_rib_source_error,float(max(line_distance(source_points,actual))))
        assert shell_band.buffer(1e-6).covers(Point(actual[-1,[0,2]]))
        assert TOP_Y-.02 <= actual[-1,1] <= TOP_Y
        traces.append(actual)
    for i in ti:
        v,_=mesh(result[i])
        ends=np.array([v[:24].mean(0),v[24:].mean(0)])
        reshaped_tie_gap=max(reshaped_tie_gap,float(np.max(np.min([line_distance(ends,t) for t in traces],axis=0))))
    assert max_rib_attach_gap < .001 and reshaped_tie_gap < .001
    cage=np.concatenate([native_world(result[r[0]]) for r in ribs]+[v[f] for v,f in
                         (mesh(result[i]) for i in ti)])
    inner_foot=Polygon(group["bore"])
    holes=[]
    tube_min_free=float("inf")
    for i in group["tubes"]:
        assert ET.tostring(parts[i])==ET.tostring(result[i])
        tube=native_world(result[i])
        top=tube[:,:,1].max()
        p=np.array([float(result[i].find("position").get(k)) for k in "xyz"])
        scale=np.array([float(result[i].find("scale").get(k)) for k in "xyz"])
        angles=np.linspace(0,math.tau,12,endpoint=False)
        local=np.vstack([[0.,0.,0.],np.c_[.34*np.cos(angles),np.zeros(len(angles)),.34*np.sin(angles)]])
        points=((local*scale)@rotation(result[i].find("rotation")).T+p)[:,[0,2]]
        # Check the mouth and its free depth; the hidden mid-body intersects the single shelf on purpose.
        for x,z in points:
            d=ray_hits((x,top+.005,z),(0,-1,0),np.concatenate([ts,shaft,tube]))
            tube_min_free=min(tube_min_free,float(d[0]-.005) if len(d) else 1.)
        holes.append(float(top))
    assert tube_min_free>.20,(label,tube_min_free)
    zc=SOURCES[label][1]
    open_rays=0
    for x in (-1.52,-.87,-.35,.35,.87,1.52):
        for dz in (-1.35,-.35,.35,1.35):
            assert inner_foot.covers(Point(x,zc+dz))
            open_rays+=not len(ray_hits((x,27,zc+dz),(0,-1,0),np.concatenate([shaft,cage])))
    assert open_rays>=16
    # Height clearance refers to the annular cover outer underside, relative to the stock lower cap shoulder.
    clearance=min(float(solids[i][0][:,1].min()) for i in st)-BASE_Y
    inner_join_gap=0.
    for shelf_i,shell_i in zip(st,sh):
        shelf=solids[shelf_i][0]
        wall=solids[shell_i][0]
        wall_floor=wall[np.isclose(wall[:,1],BASE_Y)]
        q=shelf[np.isclose(shelf[:,1],INNER)]
        inner_join_gap=max(inner_join_gap,float(np.linalg.norm(q[:,None,[0,2]]-wall_floor[None,:,[0,2]],axis=2).min(1).max()))
    assert inner_join_gap<=.001
    reworked=len(st)+len(sh)+len(ribs)+len(ti)
    records[label]=dict(
        shelf_parts=len(st), shell_parts=len(sh), native_radial_ribs=len(ribs),
        reseated_reused_ties=len(ti), preserved_rails=len(group["rails"]),retained_1148=len(group["tubes"]),
        new_parts=len(st)+len(sh)+len(ribs),
        total_with_reused_rail_and_tubes=reworked+len(group["rails"])+len(group["tubes"]),
        rim_y_m=RIM,inner_top_y_m=INNER,outer_shelf_underside_over_base_m=clearance,
        min_1148_sampled_mouth_clear_depth_m=tube_min_free,
        max_1148_top_y_m=max(holes),
        open_smoke_rays=open_rays,smoke_rays=24,smoke_aperture_m2=inner_foot.area,
        max_rib_source_centerline_error_m=max_rib_source_error,
        max_rib_base_snap_m=max_rib_attach_gap,max_tie_joint_m=reshaped_tie_gap,
        shelf_shell_contact_projected_error_m=inner_join_gap,
        max_outer_shelf_outline_approx_m=sample_outline(group["outer_ref"],group["outer"]),
        max_shell_outline_approx_m=sample_outline(group["inner_ref"],group["inner"]),
        affected_ids={"shelf":st,"shell":sh,"ribs":[r[0] for r in ribs],"ties":ti,
                      "rails":group["rails"],"tubes":group["tubes"]},
    )

assert len(created)+len(replacement) <= 130
refit_total=sum(r["total_with_reused_rail_and_tubes"] for r in records.values())
report=dict(input_sha256=EXPECTED,source_obj_sha256=sha256(OBJ.read_bytes()).hexdigest(),
            branch_sha256=sha256(OUT.read_bytes()).hexdigest(),
            parts=len(result),added=len(created),removed=len(removed),changed=len(replacement),
            net=len(result)-len(parts),total_refit_with_existing_rail_and_1148=refit_total,
            total_refit_without_existing_1148=refit_total-34,
            max_shared_vertex_gap_m=float(gap),common_faces=len(seams),
            min_701_world_edge_m=min_edge,min_701_native_triangle_area_m2=min_face,
            min_701_world_volume_m3=min_volume,degenerate_edges=0,degenerate_triangles=0,
            min_701_abcd_front_delta_m=min_offset,structural_new_parts_physics_enabled=len(created),
            structural_reused_ties_physics_enabled=len(replacement),sections=records,
            added_ids=list(created),removed_ids=sorted(removed),changed_ids=list(replacement),
            roof_parts="Source closed-ring chord sampling with direct native prismatic sectors. No hand-positioned vertex bias.",
            vent_overlap="Hidden overlap with 1148 tube interiors below the rim, allowed by the V26 correction brief.",
            game_runtime_test=False)
(HERE/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print({k:report[k] for k in ("parts","added","removed","changed","net","total_refit_with_existing_rail_and_1148","max_shared_vertex_gap_m","min_701_world_edge_m")})
for label,summary in records.items():
    print(label,{k:v for k,v in summary.items() if k!="affected_ids"})

