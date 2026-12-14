"""Verify the installed geometry from serialized NavalArt parts."""
from collections import Counter
import json

import numpy as np
from shapely.geometry import MultiPoint, Point
from shapely.ops import unary_union

from builder import HERE, OBJ, OUTPUT, INPUT_SHA, digest
from audit_na import load_model
from geometry import document, load_source, ng, part_triangles, stock_meshes
from orientation import forward_score
from rails import Decks, RAILS, feet, in_mouth, openings, rail_axis


def signature(p):
    return (p.tag,tuple(sorted(p.attrib.items())),(p.text or "").strip(),
            tuple(signature(x) for x in p))


def barbette_geometry(rings, parts):
    result=[]
    for ring in rings["rings"]:
        ids=ring["ids"]
        segments=rings["segments_each"]
        assert len(ids) == segments == 36
        center=np.array(ring["center"])
        outer,inner=ring["outer_radius_m"],ring["inner_radius_m"]
        verts=[]
        footprints=[]
        largest_error=0.
        max_seam=0.
        for j,i in enumerate(ids):
            p=parts[i]
            assert p.get("id")=="0" and p.get("ignorePhysics")!="true"
            v,f=ng.mesh(p)
            assert ng.volume(v,f)>0
            verts.append(v)
            footprints.append(MultiPoint(v[:,[0,2]]).convex_hull)
            for k in (j,j+1):
                angle=k*2*np.pi/segments
                for y in (ring["base_y_m"],ring["top_y_m"]):
                    for r in (outer,inner):
                        target=np.array([center[0]+r*np.sin(angle),y,center[2]+r*np.cos(angle)])
                        tn=float(np.linalg.norm(v-target,axis=1).min())
                        largest_error=max(largest_error,tn)
        for j,v in enumerate(verts):
            angle=(j+1)*2*np.pi/segments
            next_v=verts[(j+1)%segments]
            for y in (ring["base_y_m"],ring["top_y_m"]):
                for r in (outer,inner):
                    target=np.array([center[0]+r*np.sin(angle),y,center[2]+r*np.cos(angle)])
                    aa=v[np.argmin(np.linalg.norm(v-target,axis=1))]
                    bb=next_v[np.argmin(np.linalg.norm(next_v-target,axis=1))]
                    max_seam=max(max_seam,float(np.linalg.norm(aa-bb)))
        outline=unary_union(footprints)
        expect=segments/2*np.sin(2*np.pi/segments)*(outer**2-inner**2)
        core_clear=not outline.intersects(Point(center[0],center[2]).buffer(inner*np.cos(np.pi/segments)-.002))
        assert core_clear and abs(outline.area-expect)<.0001
        assert largest_error<.001 and max_seam<.001
        result.append({"parts":segments,"center_z_m":float(center[2]),"clear_center":core_clear,
                       "inside_diameter_m":2*inner,"corner_error_mm":largest_error*1000,
                       "seam_mm":max_seam*1000})
    return result


def rail_geometry(rails, by_role, parts, geo):
    stock=stock_meshes()
    masks=openings(parts,stock)
    decks=Decks(parts,geo)
    residual=[]
    for i,p in parts.items():
        if p.get("id") in RAILS:
            for stair,end,_ in in_mouth(rail_axis(p),masks):
                residual.append((i,stair,end))
    assert not residual,residual
    fitted=set(by_role.get("rail_source",[])+by_role.get("rail_reseated",[])+
               by_role.get("rail_landing_trim",[]))
    unsupported=[]
    max_deviation=0.
    samples=0
    for i in sorted(fitted):
        p=parts[i]
        assert p.get("id") in RAILS and p.get("ignorePhysics")=="true"
        for fp in feet(p,stock):
            samples+=1
            dy=decks.supports(fp,.040)
            if dy is None:
                unsupported.append(i)
            else:
                max_deviation=max(max_deviation,float(abs(fp[1]-dy)))
    assert not unsupported,sorted(set(unsupported))
    return {"source_matched_rails":len(rails["added"]),"reseated":len(rails["reseated"]),
            "trimmed":len(by_role.get("rail_landing_trim",[])),
            "removed_crossings":rails["removed_crossings"],
            "stair_approaches":len(masks),"stair_approach_crossings":residual,
            "stock_rail_feet":samples,"maximum_foot_level_deviation_mm":max_deviation*1000}


def main(path=OUTPUT):
    plan=json.loads((HERE/"build.json").read_text("utf-8"))
    assert digest(path)==plan["output_sha256"]
    assert digest(HERE/"input.na")==INPUT_SHA
    audit=load_model(path)
    assert audit.report["passed"],audit.report
    _,_,parts,groups=document(path)
    _,_,before,before_groups=document(HERE/"input.na")
    assert len(parts)==plan["total_parts"]<=4500
    groups_before={k:set(map(int,g.get("ids").split(","))) for k,g in before_groups.items()}
    groups_after={k:set(map(int,g.get("ids").split(","))) for k,g in groups.items()}
    assert {k:g.get("name") for k,g in before_groups.items()}=={k:g.get("name") for k,g in groups.items()}
    removed=set(before)-set(parts)
    added=set(parts)-set(before)
    changed={i for i in before.keys()&parts.keys() if signature(before[i])!=signature(parts[i])}
    roles={i for ids in plan["by_role"].values() for i in ids}
    assert removed==set(plan["removed"]) and (added|changed)<=roles,(added|changed)-roles
    assert {parts[i].get("id") for i in added}<={"0","701","1293","1294","1295","1557"}
    for group,aids in groups_after.items():
        stable=(set(before)&set(parts))-changed
        assert aids&stable==groups_before[group]&stable,(group,aids&stable^groups_before[group]&stable)
    models=0
    new_wood=0
    for i,p in parts.items():
        if i in added and p.find("color").get("deckType")=="Wooden":
            assert p.get("ignorePhysics")=="true",i
            new_wood+=1
        if p.get("id")!="701":
            continue
        v,f=ng.mesh(p)
        direction,advance=forward_score(v)
        assert direction>0 and advance>0 and ng.volume(v,f)>0,(i,direction,advance)
        if i in (added|changed):
            normals=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
            assert np.all(np.linalg.norm(normals,axis=1)>1e-9),(i,"degenerate triangle")
            assert normals[:2,2].min()>=-1e-8,(i,normals[:2,2])
        models+=1
    assert not any(p.find("color").get("hex") in {"0000FF","FF0000"} for p in parts.values())
    geo=part_triangles(parts)
    report={"sha256":digest(path),"source_sha256":INPUT_SHA,"parts":len(parts),
            "added":len(added),"removed":len(removed),"modified":len(changed),
            "types_added":dict(Counter(parts[i].get("id") for i in added)),
            "groups":{group:len(ids) for group,ids in groups_after.items()},
            "701_forward_and_positive":models,"new_wood_physics_off":new_wood,
            "missing_stock_meshes":dict(Counter(parts[i].get("id") for i in parts.keys()-geo.keys())),
            "game_runtime":False}
    report["barbettes"]=barbette_geometry(plan["barbettes"],parts)
    report["rails"]=rail_geometry(plan["rails"],plan["by_role"],parts,geo)
    import bow
    report["bow"]=bow.verify(path,plan["bow"],load_source(OBJ))
    (HERE/"verification.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),"utf-8")
    print(json.dumps(report,indent=2,ensure_ascii=False))
    return report


if __name__=="__main__":
    main()
