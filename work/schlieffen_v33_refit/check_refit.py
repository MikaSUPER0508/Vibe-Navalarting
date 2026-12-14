import hashlib
import json
import xml.etree.ElementTree as ET

import numpy as np
from shapely import Polygon, union_all

from survey_marks import FLOOR, FORE_Z, HERE, HIGH_Z, INPUT, LOW_Z, RED, load, ng
from plate_layout import FORE_TRANSITION, floor_transform, main_domains
from check_inputs import distance_to_mesh
from verify_assembled_stage import distance_to_segments

HARD_TRACE = np.array([[9.7695,5.4795,89.100], [9.7695,6.0765,91.665],
                       [9.7695,7.5585,98.022], [9.417,7.560,100.8645],
                       [8.8005,7.584,105.465]])


def geometry(tree):
    return {int(p.get("instanceId")):p for p in tree.findall("./ship/part")}


def render_edges(meshes, side):
    f = ng.F[[4,5] if side == 1 else [6,7]]
    all_triangles = np.concatenate([v[f] for v in meshes])
    return np.stack([all_triangles,np.roll(all_triangles,-1,axis=1)],axis=2).reshape(-1,2,3)


def red_faces(marked, new_meshes):
    points = np.concatenate(new_meshes)
    result = {}
    for z, ids in ((LOW_Z,[1227]), (HIGH_Z,[270039,270040]), (FORE_Z,[1417,1418,1419,1420])):
        worst_point, worst_trace = 0.0, 0.0
        for side in (-1,1):
            old = []
            for i in ids:
                v,_ = ng.mesh(marked[i])
                old.append(v[(v[:,0]*side>0)&np.isclose(v[:,2],z,rtol=0,atol=1e-7)])
            joins = points[(points[:,0]*side>0)&np.isclose(points[:,2],z,rtol=0,atol=1e-7)]
            corners = np.concatenate(old)
            worst_point=max(worst_point,np.linalg.norm(corners[:,None]-joins,axis=2).min(axis=1).max()*1000)
            joined_edges = render_edges(new_meshes,side)
            joined_edges = joined_edges[np.isclose(joined_edges[:,:,2],z,rtol=0,atol=1e-7).all(axis=1)]
            samples = np.concatenate([np.linspace(*edge,17) for edge in old])
            worst_trace=max(worst_trace,distance_to_segments(samples,joined_edges).max()*1000)
        assert worst_point<=1 and worst_trace<=1,(z,worst_point,worst_trace)
        result[z] = [float(worst_point),float(worst_trace)]
    return result


def present(trace, patches):
    result={}
    for sign in (1,-1):
        profile=trace*[sign,1,1]
        sample=np.concatenate([np.linspace(a,b,33) for a,b in zip(profile,profile[1:])])
        all_edges=render_edges(patches,sign)
        separation=distance_to_segments(sample,all_edges).max()*1000
        result[sign]=float(separation)
    return result


def coverage(patches):
    expected = union_all(main_domains())
    skin = union_all([Polygon(v[[1,3,7,5],1:]) for v in patches])
    must_fill = expected.buffer(-0.003)
    # The 2-mm stepped chime and its connection at the exact red face
    # are outside this inward buffer. Internal holes remain observable.
    residual=must_fill.difference(skin.buffer(0.001))
    return {
        "uncovered_square_m":float(residual.area),
        "maximum_island_m":float(max((Polygon(s).length for s in residual.geoms),default=0))
        if hasattr(residual,"geoms") else float(residual.length),
    }


def underbody_gap(before, current, regions):
    support = []
    for iid, p in before.items():
        if p.get("id")!="701":
            continue
        v,f=ng.mesh(p)
        if not (v[:,2].max()>=LOW_Z and v[:,2].min()<=FORE_Z):
            continue
        if abs(v[:,1].max()-FLOOR)>1e-8 or v[:,0].max()<5:
            continue
        faces = v[f]
        support.extend(faces[np.isclose(faces[:,:,1],FLOOR,atol=1e-8,rtol=0).all(axis=1)])
    support = np.array(support)
    error = 0.0
    for iid, group in regions.items():
        v, _ = ng.mesh(current[iid])
        for sign in (1,-1):
            if group == "lower return":
                low = v[np.isclose(v[:,1],FLOOR,atol=1e-8,rtol=0)&(sign*v[:,0]>0)]
            else:
                y = floor_transform(np.c_[np.full(8,3.0795),v[:,2]])[:,0]
                low = v[np.isclose(v[:,1],y,atol=1e-7,rtol=0)&(v[:,2]>=100.8645-1e-7)&(sign*v[:,0]>0)]
            if low.shape==(2,3):
                error = max(error,max(distance_to_mesh(support,q) for q in np.linspace(*low,33))*1000)
    return error


def main():
    meta=json.loads((HERE/"candidate_summary.json").read_text(encoding="utf-8"))
    by_id={int(i):k for i,k in meta["new"].items()}
    prior=load()[1]
    path=HERE/"candidate.na"
    updated=geometry(ET.parse(path))
    assert hashlib.sha256(path.read_bytes()).hexdigest()==meta["sha256"]
    parts={i:ng.mesh(updated[i])[0] for i in by_id}
    for iid in RED:
        assert ET.tostring(prior[iid])==ET.tostring(updated[iid])
    normals=[]
    for iid,part in updated.items():
        if part.get("id")!="701":
            continue
        v,f=ng.mesh(part)
        positive=ng.volume(v,f)>0
        fac=v[f[:2]]
        toward=(np.cross(fac[:,1]-fac[:,0],fac[:,2]-fac[:,0])[:,2]>0).all()
        assert positive and toward and v[:4,2].mean()>v[4:,2].mean(),iid
        rounded=v.astype(np.float32).astype(float)
        a=rounded[f[:2]]
        assert ng.volume(rounded,f)>0 and rounded[:4,2].mean()>rounded[4:,2].mean(),iid
        assert (np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0])[:,2]>0).all(),iid
        normals.append(iid)
    core=[q for i,q in parts.items() if by_id[i]!="lower return"]
    inboard=[q for q in core if np.max(q[:,2]) <= FORE_TRANSITION+1e-7]
    sizes=np.array([np.ptp(q[:,2]) for q in core])
    red=red_faces(prior,list(parts.values()))
    diagonal=present(HARD_TRACE,inboard)
    holes=coverage(inboard)
    floor_gap=underbody_gap(prior,updated,by_id)
    print("red point/edge mm",red)
    print("real diagonal sampled deviation mm",diagonal)
    print("core panel count/length mm",len(core),np.round(np.quantile(sizes,[0,.5,1])*1000,2).tolist())
    print("coverage",holes,"all forward 701",len(normals))
    print("distance to retained underbody contact surface mm",floor_gap)
    assert holes["uncovered_square_m"] < 1e-7
    assert max(diagonal.values())<=0.5
    assert floor_gap<=1
    (HERE/"refit_checks.json").write_text(json.dumps(
        {"sha256":meta["sha256"],"diagonal_mm":diagonal,"coverage":holes,"red":red,
         "core_panels":len(core),"median_core_length_m":float(np.median(sizes)),
         "minimum_core_length_m":float(sizes.min()),"maximum_core_length_m":float(sizes.max()),
         "701":len(normals),"floor_contact_mm":floor_gap},indent=2),encoding="utf-8")


if __name__=="__main__":
    main()
