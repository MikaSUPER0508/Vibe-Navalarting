import json

import numpy as np

from build_v21_hull import (
    HERE, MARKED, ORIGINAL_ROWS, REFERENCE, SUPPORT, load, ng,
)
from check_inputs import distance_to_mesh
from verify_assembled_stage import distance_to_segments


def point_gap(a, b):
    return max(np.linalg.norm(a[:,None]-b,axis=2).min(axis=1).max(),
               np.linalg.norm(b[:,None]-a,axis=2).min(axis=1).max())*1000


def traces(v):
    outside = v[[1,3,7,5]]
    other = v[[0,2,6,4]]
    return np.concatenate([np.stack([q,np.roll(q,-1,axis=0)],axis=1) for q in (outside,other)])


def edge_points(v,z):
    return v[np.isclose(v[:,2],z,atol=1e-6,rtol=0)]


def sitting_face_distance(old, new):
    support = []
    for i in SUPPORT:
        v, f = ng.mesh(old[i])
        vs = v[f]
        support.extend(vs[np.isclose(vs[:,:,1],3.0775,atol=1e-8).all(axis=1)])
    support=np.array(support)
    gap=0
    for v in new:
        for a,b in [(v[1],v[5]),(v[0],v[4])]:
            gap=max(gap,max(distance_to_mesh(support,p) for p in np.linspace(a,b,33))*1000)
    return gap


def main():
    before, original=load(MARKED)
    tree, result=load(HERE/"candidate.na")
    _, template=load(REFERENCE)
    details=json.loads((HERE/"construction.json").read_text(encoding="utf-8"))
    roles={int(i):s for i,s in details["roles"].items()}
    frozen=original.keys()-set(details["replaced"])
    assert result.keys()==frozen|roles.keys()
    import xml.etree.ElementTree as ET
    for i in frozen:
        assert ET.tostring(original[i])==ET.tostring(result[i]),i
    for g,after in zip(before.findall(".//partGroups/group"),tree.findall(".//partGroups/group")):
        ids = lambda part: {int(i) for i in part.get("ids").split(",") if i}
        assert g.get("name")==after.get("name") and ids(g)&frozen==ids(after)&frozen
    actual={role:ng.mesh(result[i])[0] for i,role in roles.items()}
    fwd=0
    for i,p in result.items():
        if p.get("id")!="701":
            continue
        v, f = ng.mesh(p)
        for q in [v,v.astype(np.float32).astype(float)]:
            panes=q[f[:2]]
            n = np.cross(panes[:,1]-panes[:,0],panes[:,2]-panes[:,0])[:,2]
            assert np.all(n>0) and q[:4,2].mean()>q[4:,2].mean() and ng.volume(q,f)>0,i
        fwd+=1
    for i in roles:
        v,_=ng.mesh(result[i])
        assert len(np.unique(v,axis=0))==8,i
    first = actual["V21 #41 斜棱下板"]
    second = actual["V21 #78 斜棱上板"]
    seam = point_gap(first[[2,3,6,7]],second[[0,1,4,5]])
    assert seam <=1
    tolerance = []
    links=[(actual[f"V21 #{a}"][:4],actual[f"V21 #{b}"][4:])
           for a,b in zip(ORIGINAL_ROWS,ORIGINAL_ROWS[1:])]
    links.append((actual["V21 #1237"][4:],edge_points(ng.mesh(original[1227])[0],33.68)))
    aft=np.concatenate([edge_points(actual[k],87.06) for k in
                         ("V21 #75 平直承接","V21 #76 平直收口")])
    aft=np.unique(aft,axis=0)
    aft_fixed=np.unique(np.concatenate([edge_points(ng.mesh(original[i])[0],87.06) for i in (270039,270040)]),axis=0)
    links.append((aft,aft_fixed))
    links.append((np.concatenate([first[:4],second[:4]]),
                  np.concatenate([actual["V21 #7459 前部续板"][4:],actual["V21 #1412 前部续板"][4:]])))
    links.append((actual["V21 #7460 前部续板"][:4],edge_points(ng.mesh(original[1419])[0],106)))
    links.append((actual["V21 #1412 前部续板"][:4],edge_points(ng.mesh(original[1420])[0],106)))
    links.append((actual["104.55–106 接面上板"][:4],edge_points(ng.mesh(original[1418])[0],106)))
    base_rows=[v for role,v in actual.items() if role.startswith("既有座板共站下板")]
    # Role names repeat per existing foundation station; use all the rows
    # from the output rather than the last value in the name lookup.
    base_rows=[ng.mesh(result[i])[0] for i,k in roles.items() if k=="既有座板共站下板"]
    links.extend((a[:4],b[4:]) for a,b in zip(base_rows,base_rows[1:]))
    links.append((base_rows[-1][:4],edge_points(ng.mesh(original[1417])[0],106)))
    for a,b in links:
        tolerance.append(point_gap(a,b))
    supports = sitting_face_distance(original,base_rows)
    course_segments = np.concatenate([traces(actual[n]) for n in (
        "87.06–102 共棱下板","102–104.55 接面上板","104.55–106 接面上板")])
    middle = max(distance_to_segments(v[[2,3,6,7]],course_segments).max()
                 for v in base_rows)*1000
    assert max(tolerance+[supports,middle])<1, (tolerance,supports,middle)
    src_a, _=ng.mesh(template[41])
    src_b, _=ng.mesh(template[78])
    likeness = max(np.linalg.norm(first-src_a,axis=1).max(),np.linalg.norm(second-src_b,axis=1).max())*1000
    size=[np.ptp(ng.mesh(result[i])[0][:,2]) for i in roles]
    report={"frozen":len(frozen),"body_parts":len(result),"precise_chine_gap_mm":seam,
            "root_and_end_gap_mm":float(max(tolerance)),"lower_connector_gap_mm":float(max(supports,middle)),
            "v21_chine_corner_delta_mm":float(likeness),"length_mm_min_med_max":(np.quantile(size,[0,.5,1])*1000).tolist(),
            "all_701":fwd}
    (HERE/"checks.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(report)


if __name__=="__main__":
    main()
