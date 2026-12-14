import csv
import hashlib
import json
import xml.etree.ElementTree as ET

import numpy as np

from survey_marks import FLOOR, FORE_Z, HERE, INPUT, LOW_Z, RED, load, load_reference, ng, source, targets
from check_inputs import distance_to_mesh
from check_remaining_constraints import lower_edges
from fit_sections import LOWER_LIP, TOP_LIP, ray_x_batch
from plate_layout import build_field, floor_transform


def low_plate_points(panels):
    all_vertices = np.vstack([v for _, v, _ in panels])
    right = all_vertices[all_vertices[:, 0] > 0]
    y0 = floor_transform(np.c_[np.full(len(right), LOWER_LIP), right[:,2]])[:,0]
    take = right[np.isclose(right[:,1],y0,atol=1e-8,rtol=0)]
    points = {}
    for point in take:
        points.setdefault(round(point[2],7), point)
    z = np.array(sorted(points))
    return z, np.array([points[k] for k in z])


def make_lower_return(panels, parts, ref):
    z, inner = low_plate_points(panels)
    edges = [e for _, side, e in lower_edges(parts.values()) if side == 1]
    # The marked lower shell extends to Z=106, beyond the old V33 work.
    for iid, part in parts.items():
        if part.get("id") != "701":
            continue
        p, _ = ng.mesh(part)
        if not np.isclose(p[:,1].max(),FLOOR,atol=1e-7,rtol=0):
            continue
        edge = p[np.isclose(p[:,1],FLOOR,atol=1e-7,rtol=0)&(p[:,0]>5)]
        if edge.shape!=(2,3):
            continue
        edge = edge[edge[:,2].argsort()]
        if edge[1,2] >= LOW_Z-1e-8 and edge[0,2] <= FORE_Z+1e-4:
            edges.append(edge)
    last = 100.8645
    cuts = np.sort(np.unique(np.r_[z[z<=last],last,
                                  [round(p[2],7) for e in edges for p in e if LOW_Z<p[2]<last]]))
    # Game resaves encode a few original stations a fraction of a millimetre
    # apart. Keep the larger panel while snapping to the recovered edge.
    clean = [cuts[0]]
    for point in cuts[1:]:
        if point-clean[-1] > 0.08:
            clean.append(point)
    if clean[-1] < last-1e-7:
        clean[-1] = last
    z_values = np.asarray(clean)
    inner_x = np.interp(z_values,z,inner[:,0])
    inner_y = np.interp(z_values,z,inner[:,1])
    outer_x = []
    for zz in z_values:
        candidates = [np.interp(zz, e[:,2],e[:,0]) for e in edges
                      if e[0,2]-0.0004<=zz<=e[1,2]+0.0004]
        if not candidates:
            raise ValueError(f"No retained lower hull edge at station {zz}")
        actual = ray_x_batch(ref,np.array([[FLOOR,zz]]))[0]
        outer_x.append(min(np.mean(candidates),actual))

    def row(i):
        x0, x1 = outer_x[i], inner_x[i]
        return [[-x0,FLOOR,z_values[i]], [x0,FLOOR,z_values[i]],
                [-x1,inner_y[i],z_values[i]], [x1,inner_y[i],z_values[i]]]

    return [("lower return", np.asarray(row(i+1)+row(i)), (FLOOR,(z_values[i]+z_values[i+1])/2))
            for i in range(len(z_values)-1)]


def cross_surface(v, side):
    return v[ng.F[[4,5] if side==1 else [6,7]]] * [side,1,1]


def verify_patches(parts, by_id, ref):
    path = HERE/"deviation_refit.csv"
    extents = []
    away_max = 0.0
    with path.open("w",encoding="utf-8-sig",newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["instance_id","course","length_m","height_m","max_mm","max_input_margin_m",
                         "worst_Y_m","worst_Z_m"])
        for iid, layer in by_id.items():
            v, f = ng.mesh(parts[iid])
            assert len(np.unique(v,axis=0))==8 and ng.volume(v,f)>0 and v[:4,2].mean()>v[4:,2].mean()
            front = v[f[:2]]
            assert (np.cross(front[:,1]-front[:,0],front[:,2]-front[:,0])[:,2] > 0).all(), iid
            errors = []
            for side in (1,-1):
                surface = cross_surface(v,side)
                u,w = [q.ravel() for q in np.meshgrid(np.linspace(0,1,9),np.linspace(0,1,9))]
                bary = np.c_[(1-u)*(1-w),u,(1-u)*w]
                samples = np.concatenate([bary @ face for face in surface])
                points = ref[side]
                box_lo, box_hi = samples.min(axis=0), samples.max(axis=0)
                near = points[((points.min(axis=1)<=box_hi+0.15)&(points.max(axis=1)>=box_lo-0.15)).all(axis=1)]
                # Measure source-aligned three-dimensional distance. This
                # also covers the horizontal surface of the real lower chime.
                dist = np.array([distance_to_mesh(near,p) for p in samples])
                away = (samples[:,2] >= 36.63-1e-8) & (samples[:,2] <= 105.465+1e-8)
                if away.any():
                    away_max = max(away_max,float(dist[away].max())*1000)
                j = int(np.argmax(dist))
                y, z = samples[j,1:]
                errors.append((dist[j]*1000,y,z))
            error,y,z=max(errors)
            length,height=np.ptp(v[:,2]),np.ptp(v[:,1])
            margin=min(z-LOW_Z,FORE_Z-z)
            extents.append((error,iid,layer,float(length),float(height),float(z)))
            writer.writerow([iid,layer,f"{length:.6f}",f"{height:.6f}",f"{error:.6f}",f"{margin:.6f}",
                             f"{y:.6f}",f"{z:.6f}"])
    print("largest deviations",sorted(extents,reverse=True)[:10])
    print("maximum away from the locked red-end transitions",away_max,"mm")
    return extents, away_max


def main():
    tree, old = load()
    authorized = targets(old)
    skin = source(load_reference())
    panels = build_field(skin[1],old)
    panels += make_lower_return(panels,old,skin[1])
    ship = tree.find("ship")
    earliest = min(list(ship).index(old[i]) for i in authorized)
    for iid in authorized:
        ship.remove(old[iid])
    incoming_id = max(old) + 1
    by_id = {}
    for j, (layer, v, at) in enumerate(panels):
        armor = 0 if layer=="upper" and at[1]>=102 else 16
        part = ng.make_vertex_hull(incoming_id,v,color="6B777B",armor=armor,decimals=8)
        ship.insert(earliest+j,part)
        by_id[incoming_id] = layer
        incoming_id += 1
    for group in tree.findall(".//partGroups/group"):
        ids=[int(i) for i in group.get("ids").split(",") if i]
        if not set(ids).intersection(authorized) and group.get("name") != "实体船壳":
            continue
        remaining=[i for i in ids if i not in authorized]
        if group.get("name") == "实体船壳":
            remaining.extend(by_id)
        if int(group.get("primary")) in authorized:
            group.set("primary",str(remaining[0]))
        group.set("ids",",".join(map(str,remaining)))
    output = HERE/"candidate.na"
    tree.write(output,encoding="utf-8")
    actual = {int(p.get("instanceId")):p for p in ET.parse(output).findall("./ship/part")}
    assert actual.keys() == (old.keys() - authorized.keys()) | by_id.keys()
    for iid in old.keys()-authorized.keys():
        assert ET.tostring(actual[iid])==ET.tostring(old[iid]),iid
    print("candidate count",len(actual),"replaced",len(authorized),"new hull",len(by_id))
    extents, away_max = verify_patches(actual,by_id,skin)
    data={"sha256":hashlib.sha256(output.read_bytes()).hexdigest(),
          "input_sha256":hashlib.sha256(INPUT.read_bytes()).hexdigest(),
          "parts":len(actual),"targets":authorized,"new":by_id,"statistics":extents,
          "away_max_mm":away_max}
    (HERE/"candidate_summary.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")


if __name__=="__main__":
    main()
