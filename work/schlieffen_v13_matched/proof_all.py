import json
import xml.etree.ElementTree as ET
import numpy as np

from base import INPUT, CANDIDATE, HERE, V11_BUILD, V12, MARKED, read_full, sha, ng, FLOOR, RIM, WOOD, HULL
from check import ring_joins
from check_shape import interfaces
from fairleads import deck_hits
from proof import armor, deck_z_seam, shaft_report
from path_check import segment_probes
from base import rvec
from verify import middle_rim, open_paths, read_geometry


def verify_fairleads(plan,p,g,m):
    roof=np.concatenate([m[i][0][m[i][1]] for group in (FLOOR,RIM,WOOD,HULL) for i in g[group]])
    records=[]
    ids=[]
    for fitting in plan["fairleads"]:
        members=fitting["ids"]
        ids.extend(members)
        assert len(members)==9 and all(p[i].get("id")=="701" for i in members)
        bed=m[members[0]][0][m[members[0]][1]]
        center=np.asarray(fitting["base_center"])
        frame=np.asarray(fitting["frame"])
        size=np.asarray(fitting["source_size"])
        coords=np.asarray(fitting["deck_samples"])
        depth=[]
        for (x,z),y in zip(coords,deck_hits(roof,coords)):
            inside=ng.ray_hits(np.array([x,14.,z]),np.array([0.,-1.,0.]),bed)
            if len(inside):
                depth.append(y-(14.-inside.max()))
        assert len(depth)==len(coords) and min(depth)>0.004,(fitting["source"],depth)
        all_guide=np.concatenate([m[i][0][m[i][1]] for i in members])
        open_samples=0
        for y in (.29,.49,.69,.84):
            for xyz in (-.11,0.,.11):
                local=np.array([-.74,y,xyz])
                hit=ng.ray_hits(center+(local*size)@frame.T,frame[:,0],all_guide)
                assert not len(hit),(fitting["source"],y,xyz,hit)
                open_samples+=1
        records.append(dict(source=fitting["source"], parts=len(members),
                       min_deck_penetration_mm=float(min(depth)*1e3),
                       max_deck_penetration_mm=float(max(depth)*1e3),
                       clear_opening_m=fitting["open_length_m"], unobstructed_rays=open_samples))
    assert set(ids)==set(g["导缆器"])
    return records


def proof():
    plan=json.loads((HERE/"build.json").read_bytes())
    assert plan["source"]==sha(INPUT) and plan["final"]==sha(CANDIDATE)
    _,p0,g0,m0=read_full(INPUT)
    _,p,g,m=read_full(CANDIDATE)
    deleted=set(map(int,plan["removed"]))
    added=set(map(int,plan["new"]))
    modified=set(plan["modified"])
    assert len(p)==2500 and len(p0)==2162
    assert p0.keys()-p.keys()==deleted and p.keys()-p0.keys()==added
    assert MARKED<=deleted
    for group,ids in g.items():
        assert set(ids)<=p.keys() and len(set(ids))==len(ids)
    for i in p0.keys()-modified-deleted:
        assert ET.tostring(p[i]).strip()==ET.tostring(p0[i]).strip()
    frozen=[int(i) for i,(_,r) in V11_BUILD["new"].items()
            if r.endswith(("甲板整件出链环","甲板开口整板","导管至甲板出口座"))]
    for i in frozen:
        assert ET.tostring(p[i]).strip()==ET.tostring(p0[i]).strip()

    native=read_geometry(p,m,plan)
    assert not native["invalid"] and native["max_snap_mm"]<=1.,native
    joints=interfaces(plan,g0,m0,g,m)
    assert max(q["max_vertex_gap_mm"] for q in joints["junctions"].values())<=1.
    a,b=joints["counter_dihedral_before"],joints["counter_dihedral_after"]
    assert b["max_deg"]<a["max_deg"] and b["p90_deg"]<a["p90_deg"]
    border=armor(m,g)
    thickness=max(max(v["left_mm"],v["right_mm"]) for v in border)
    assert thickness<1.
    decks=deck_z_seam(m,g,V12)
    supports=shaft_report(g0,m0,g,m,V12)
    rings=ring_joins(p,plan["openings"])
    assert min(q["minimum_wall_overlap_mm"] for q in rings)>.99
    paths=open_paths(m,{"openings":[q for q in plan["openings"] if "clear_path" not in q]})
    assert all(q["radial_probes"]["0.09"]["blocked"]==0 for q in paths)
    bow_paths=segment_probes(m,plan["openings"])
    assert all(segment["probes"]["0.12"]["blocked"]==0
               for q in bow_paths for segment in q["segments"])
    guides=verify_fairleads(plan,p,g,m)
    pockets=[]
    for q in plan["pockets"]:
        d=np.asarray(q["measured_depth_m"])
        part=p[q["ring"]]
        axis=ng.rotation(part.find("rotation"))[:,1]
        mouth=rvec(part,"position")+axis*.5*rvec(part,"scale")[1]
        ref=np.asarray(q["source_center_m"])
        gap=np.linalg.norm(mouth-ref)
        assert gap<.0101,(q["name"],gap)
        pockets.append(dict(name=q["name"], source_center_m=ref.tolist(),
                            saved_exposed_mouth_m=mouth.tolist(), source_mouth_offset_mm=float(gap*1000.),
                            normal=axis.tolist(), median_recess_mm=float(np.median(d)*1e3),
                            max_recess_mm=float(d.max()*1e3)))
    result=dict(candidate_sha256=sha(CANDIDATE), marked_v12_sha256=sha(INPUT), parts=len(p),
                red_marks_rebuilt=sorted(MARKED), native_701=native, hull_interfaces=joints, armor=border,
                armor_max_mm=thickness, deck_interfaces=decks, retained_deck_hawse_parts=len(frozen),
                midship_rims=middle_rim(g,m), shafts=supports, anchor_recesses=pockets,
                hawse_joins=rings, stern_passages=paths, bow_passages=bow_paths, fairleads=guides)
    (HERE/"verification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":
    proof()

