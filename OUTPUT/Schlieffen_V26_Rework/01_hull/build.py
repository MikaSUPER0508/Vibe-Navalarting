"""Replace the 48 red-region V25 cells with six long, two-strake stations."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(Path.home()/".codex/skills/navalart-native-shipwright/scripts"),
               str(ROOT/"work/schlieffen_v4")]
from audit_na import load_model, member_ids, signature
from native_geometry import F, make_vertex_hull, mesh, volume
from sections import components, crossings, cut
from survey import read_obj

BASE = HERE.parent/"input.na"
OBJ = ROOT/"OUTPUT/Schlieffen_V24_Repairs/reference.obj"
OUT = HERE/"branch.na"
OLD_CELLS = [1349,41002,41003,*range(110001,110046)]
ADJACENT = {1339:{"ax":-10.68577, "bx":10.68577},
            803:{"cx":-9.96131, "dx":9.96131},
            804:{"iiix":-9.96131, "ivx":9.96131}}
UNCHANGED = [801,802,1329,1342,1343,1365,41000,41001,41004,41005,70001]
LOWER_RAIL = [803,804,11911,11912,11913,11914,11921,11922,11923]
Z = np.array([77.113335,82.46,87.06,90.5,94.4,98.2,102.])
Y = np.array([3.0775,4.28,5.5])
# Source cross-sections with fixed grey junctions and an untouched upper shoulder.
# Normal-constrained fit of the two side-triangle planes and their area average.
X = np.array([[10.68577,10.9453114,11.20863],
              [9.96131,10.260893,10.5648023],
              [9.32989,9.6654465,10.0095704],
              [8.8659496,9.1995301,9.5829885],
              [8.3399706,8.6925512,9.115751],
              [7.8274783,8.1816809,8.6445413],
              [7.314986,7.65966,8.15041]])
OUTSIDE = F[4:8]
EDGES = np.array(sorted({tuple(sorted((int(a),int(b))))
                         for t in F for a,b in zip(t,np.roll(t,1))}))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def xyz(parts, i):
    return mesh(parts[i])[0]


def right_left_triangles(v, sign):
    # First triangle on the side is the one containing the whole forward edge.
    faces = F[4:6] if sign > 0 else F[[7,6]]
    a,b,c = v[faces].transpose(1,0,2)
    return np.cross(b-a,c-a)


def angle(a,b):
    return float(np.degrees(np.arctan2(np.linalg.norm(np.cross(a,b)),np.dot(a,b))))


def compare_normals(a,b,side):
    left,right = right_left_triangles(a,side),right_left_triangles(b,side)
    return {"edge_triangles_deg":angle(left[0],right[1]),
            "area_weighted_side_deg":angle(left.sum(0),right.sum(0))}


def end(k,b):
    x0,x1 = X[k,b:b+2]
    y0,y1 = Y[b:b+2]
    return [[-x0,y0,Z[k]],[x0,y0,Z[k]],[-x1,y1,Z[k]],[x1,y1,Z[k]]]


def place(part, verts):
    prop = make_vertex_hull(int(part.get("instanceId")), verts, decimals=8)
    for t in ("position","rotation","scale","vertexData"):
        part.find(t).attrib = prop.find(t).attrib.copy()


def edge_gap(a,b):
    allz = np.unique(np.r_[a[:,2],b[:,2]])
    z = allz[(allz>=max(a[:,2].min(),b[:,2].min())-2e-5) &
             (allz<=min(a[:,2].max(),b[:,2].max())+2e-5)]
    if not len(z):
        return 0.
    projections = []
    for points in (a,b):
        u = points[np.argsort(points[:,2])]
        projections.append(np.column_stack([np.interp(z,u[:,2],u[:,j]) for j in range(2)]))
    return float(np.linalg.norm(projections[0]-projections[1],axis=1).max())


def point_line(points,edge):
    a,b = edge
    v = b-a
    t = np.clip(((points-a)@v)/(v@v),0.,1.)
    return np.linalg.norm(points-(a+t[:,None]*v),axis=1)


def width_at(t,z,y,side):
    hits = crossings(cut(t,2,z),1,y,0)
    return np.array([np.nan if not len(v) else np.max(v*side) for v in hits])


def source_metrics(before,after):
    vertices, materials = read_obj(OBJ,scale=15)
    names = ("gsb038_schlieffen_1944_bow_1_0","gsb038_schlieffen_1944_midfront_255_0")
    source = np.concatenate([components(vertices[np.concatenate([
        face for (obj,_),face in materials.items() if obj==name])])[0] for name in names])
    tests = np.linspace(3.10,5.47,25)
    err = {"before":[],"after":[]}
    missing = {"before":0,"after":0}
    for side in (-1,1):
        for z in np.linspace(77.2,101.9,127):
            shape = width_at(source,z,tests,side)
            for key,data in (("before",before),("after",after)):
                v = width_at(data,z,tests,side)
                valid = np.isfinite(v) & np.isfinite(shape)
                missing[key] += int((~valid).sum())
                err[key].extend(np.abs(v[valid]-shape[valid]))
    return {k:{"samples":len(values), "missing":missing[k],
               "rms_m":float(np.sqrt(np.mean(np.square(values)))),
               "max_m":float(max(values))} for k,values in err.items()}


def original_stations(parts):
    pieces = {i:xyz(parts,i) for i in OLD_CELLS}
    rows=[]
    for i,a in pieces.items():
        for j,b in pieces.items():
            if i==j or np.linalg.norm(a[:4]-b[4:],axis=1).max()>.001:
                continue
            for side in (-1,1):
                row=compare_normals(a,b,side)
                rows.append(dict(row,z_m=float(a[:4,2].mean()),y_m=float(a[0,1]),side=side))
    return rows


def main():
    m = load_model(BASE)
    assert m.report["sha256"]=="2de0fe1b9f79af754eea02dba976727074968f3e3ed046dea4f3e78195570e90"
    untouched = {i:signature(p) for i,p in m.parts.items() if i not in set(OLD_CELLS)|ADJACENT.keys()}
    before_skin = np.concatenate([xyz(m.parts,i)[OUTSIDE] for i in OLD_CELLS])
    transition = {i:xyz(m.parts,i) for i in [1329,1339,802,803,804,11911]}
    before_angles = original_stations(m.parts)
    for i,changes in ADJACENT.items():
        v = m.parts[i].find("vertexData")
        for attr,value in changes.items():
            v.set(attr,str(value))
    deleted = OLD_CELLS[3:]
    for i in deleted:
        m.ship.remove(m.parts[i])

    reuses = {(0,0):1349,(2,0):41002,(2,1):41003}
    cells = {}
    added = []
    group = next(g for g in m.groups if g.get("hotkey")=="1")
    insert = list(m.ship).index(m.ship.find("partGroups"))
    for station in range(len(Z)-1):
        for band in range(len(Y)-1):
            cell=(station,band)
            if cell in reuses:
                part=m.parts[reuses[cell]]
            else:
                part=deepcopy(m.parts[41002 if band==0 else 41003])
                instance=210001+len(added)
                part.set("instanceId",str(instance))
                m.ship.insert(insert,part)
                insert+=1
                added.append(instance)
            place(part,np.asarray(end(station+1,band)+end(station,band)))
            cells[cell]=int(part.get("instanceId"))
    ids = [i for i in member_ids(group.get("ids")) if i not in deleted]+added
    group.set("ids",",".join(map(str,ids)))
    ET.indent(m.tree,space="  ")
    ET.ElementTree(m.tree).write(OUT,encoding="utf-8",xml_declaration=True)

    final = load_model(OUT)
    assert final.report["passed"]
    assert all(signature(final.parts[i])==data for i,data in untouched.items())
    for i in UNCHANGED:
        assert signature(final.parts[i])==untouched[i]
    v = {cell:xyz(final.parts,i) for cell,i in cells.items()}
    rebuild = {cells[c]:a for c,a in v.items()}
    rebuild.update({i:xyz(final.parts,i) for i in ADJACENT})
    joins = {"interior_longitudinal":[],"layer_shared":[],"aft_transition":[],
             "fore_end":[],"lower_edge_two_directions":[],"fixed_white_support":[],
             "adjacent_fixed_end":[]}
    angles = []
    diagonal = []
    white = xyz(final.parts,41000)
    shelf = []
    for (station,band),a in v.items():
        if (station+1,band) in v:
            joins["interior_longitudinal"].extend(np.linalg.norm(a[:4]-v[station+1,band][4:],axis=1))
        if (station,band+1) in v:
            joins["layer_shared"].extend(np.linalg.norm(a[[2,3,6,7]]-v[station,band+1][[0,1,4,5]],axis=1))
        if station==len(Z)-2:
            joins["fore_end"].extend(np.linalg.norm(a[:4]-xyz(final.parts,41004+band)[4:],axis=1))
        for side in (-1,1):
            # Both native faces are assessed on each side of each station.
            diag=right_left_triangles(a,side)
            diagonal.append(angle(*diag))
            if station==0:
                neighbor=xyz(final.parts,1339)
                row=compare_normals(neighbor,a,side)
                angles.append(dict(row,z_m=float(Z[0]),band=band,side=side))
                p0,p1=(0,2) if side<0 else (1,3)
                v0,v1=4+p0,4+p1
                joins["aft_transition"].extend(point_line(a[[v0,v1]],neighbor[[p0,p1]]))
            other=v[station+1,band] if (station+1,band) in v else xyz(final.parts,41004+band)
            row=compare_normals(a,other,side)
            angles.append(dict(row,z_m=float(Z[station+1]),band=band,side=side))
            i,j=(0,2) if side<0 else (1,3)
            if band==0:
                bottom_edge=a[[i,i+4]]
                for item in LOWER_RAIL:
                    bottom_lower=xyz(final.parts,item)[[j,j+4]]
                    joins["lower_edge_two_directions"].append(edge_gap(bottom_edge,bottom_lower))
            if band==1 and Z[station]>=87.06:
                top_line=a[[j,j+4]][::-1]
                shoe=white[[i+4,i]]
                zz=np.linspace(*top_line[:,2],51)
                xcontact=np.interp(zz,shoe[:,2],shoe[:,0])
                ycontact=np.interp(zz,shoe[:,2],shoe[:,1])
                over=(np.interp(zz,top_line[:,2],top_line[:,0])-xcontact)*side
                assert float(min(over))>-1e-5
                joins["fixed_white_support"].extend(np.abs(ycontact-Y[-1]))
                shelf.extend(over)
    # Adjacent original hull faces. Aft anchor and lower bands only moved
    # at the explicitly shared edges and preserve their far-end mating faces.
    for i,j in [(1329,1339),(802,803),(803,804),(804,11911)]:
        a,b=xyz(final.parts,i),xyz(final.parts,j)
        joins["adjacent_fixed_end"].extend(np.linalg.norm(a[:4]-b[4:],axis=1))
    adjacent_aft=xyz(final.parts,1339)
    assert np.array_equal(adjacent_aft[4:],transition[1339][4:])
    aft_angles=[dict(compare_normals(xyz(final.parts,1329),adjacent_aft,side),side=side)
                for side in (-1,1)]
    # Lower grey under #1339 was already wider on the aft edge. It seats on
    # coplanar hull backing and tapers to exact outer edge match at the repair.
    yback = []
    ledge = []
    for i in (801,802):
        u=xyz(final.parts,i)
        for side in (-1,1):
            p,q=(0,2) if side<0 else (1,3)
            yback.extend(np.abs(u[[q,q+4],1]-Y[0]))
            line=adjacent_aft[[p+4,p]]
            xx=np.interp(u[[q,q+4],2],line[:,2],line[:,0])
            signed=(u[[q,q+4],0]-xx)*side
            assert min(signed)>-1e-5
            ledge.extend(signed)
    joins["aft_old_shoulder_contact"]=yback
    geometry = {"minimum_edge_m":min(float(np.linalg.norm(a[EDGES[:,1]]-a[EDGES[:,0]],axis=1).min()) for a in rebuild.values()),
                "min_volume_m3":min(volume(a,F) for a in rebuild.values()),
                "max_gap_m":max(max(row) for row in joins.values()),
                "max_gap_by_joint_m":{k:float(max(row)) for k,row in joins.items()},
                "min_ABCD_advance_m":min(float(a[:4,2].mean()-a[4:,2].mean()) for a in rebuild.values()),
                "aft_existing_ledge_depth_m":float(max(ledge)),
                "white_foot_on_continuous_red_top":True,
                "white_shoulder_max_projection_m":float(max(shelf))}
    assert geometry["minimum_edge_m"]>.1
    assert geometry["min_volume_m3"]>0.
    assert geometry["max_gap_m"]<=.001
    assert geometry["min_ABCD_advance_m"]>0.
    for a in rebuild.values():
        f=a[F[:2]]
        assert np.min(np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0])[:,2])>0.
    max_tri=max(k["edge_triangles_deg"] for k in angles+aft_angles)
    max_mean=max(k["area_weighted_side_deg"] for k in angles+aft_angles)
    assert max(max_tri,max_mean,max(diagonal))<2.
    error=source_metrics(before_skin,np.concatenate([a[OUTSIDE] for a in v.values()]))
    report={
        "input_sha256":digest(BASE),"source_obj_sha256":digest(OBJ),"source_scale":15,
        "branch_sha256":digest(OUT),"count_input":len(m.parts),"count_branch":len(final.parts),
        "old_region_count":len(OLD_CELLS),"new_region_count":len(v),"added":added,"deleted":deleted,
        "changed":sorted([*ADJACENT,*reuses.values()]),"protected_same":UNCHANGED,
        "grey_transition_edits":ADJACENT,
        "stations_m":Z.tolist(),"levels_m":Y.tolist(),"cell_ids":{str(k):i for k,i in cells.items()},
        "normal_measurement":"World-space actual 701 F triangles, both sides, leading/trailing edge triangles and area-weighted side normals",
        "max_station_edge_triangle_deg":max_tri,"max_station_area_weighted_deg":max_mean,
        "max_panel_diagonal_deg":max(diagonal),"station_normals":angles,
        "extended_aft_join_1329_1339_normals":aft_angles,
        "old_max_station_area_weighted_deg":max(x["area_weighted_side_deg"] for x in before_angles),
        "old_reported_lower_stations":[x for x in before_angles if x["side"]==1 and abs(x["y_m"]-3.0775)<.001
                and any(abs(x["z_m"]-z)<.001 for z in (84.76,87.06,100.6))],
        "geometry":geometry,"source_width_fit":error,
        "white_joint":"The fixed upper white part keeps its full lower footprint. Its lower plane seats on the new red top; the wider source shoulder tapers into the shared fore endpoint.",
        "inherited_aftermid_joint":"Hex #1339 is a single original full-height gray section. The two reworked layer edges partition its unchanged planar forward cross section, measured against its actual full edge.",
    }
    (HERE/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:report[k] for k in ("count_branch","new_region_count","max_station_edge_triangle_deg",
                    "max_station_area_weighted_deg","max_panel_diagonal_deg","geometry","source_width_fit")},indent=2))


if __name__=="__main__":
    main()

