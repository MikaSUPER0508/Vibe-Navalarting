import json, math
import xml.etree.ElementTree as ET
import numpy as np

from model17 import *
from check17 import run,ray_table
from platform_check import contact
from inspect_inputs import cut

def radius_on_segments(point,s):
    w=s[:,1]-s[:,0]
    q=point-s[:,0]
    u=np.clip(np.einsum("ij,ij->i",q,w)/np.maximum(np.einsum("ij,ij->i",w,w),1.e-12),0.,1.)
    return np.linalg.norm(q-w*u[:,None],axis=1).min()


def geometry_of(parts,mesh,ids):
    return np.concatenate([mesh[i][0][mesh[i][1]] for i in ids
                           if mesh[i] is not None and parts[i].get("id") in {"701","0"}])


def inspect_tip(plan,parts,g,m):
    q=plan["tip_rim"]
    body=geometry_of(parts,m,q["mounts"])
    rim=geometry_of(parts,m,[i for i in g[RIM] if m[i][0][:,2].max()>141.50])
    pts=np.array(q["contacts"])
    distances=[]
    for a in pts:
        near=[]
        for dz in (0.,-.00011,.00011):
            t=cut(rim,2,a[2]+dz)
            if len(t):
                near.append(radius_on_segments(a,t))
        distances.append(min(near)*1000.)
    assert max(distances)<1.,distances
    v=np.concatenate([m[i][0] for i in q["mounts"]])
    gap=np.linalg.norm(v[None,:,:]-pts[:,None,:],axis=2).min(1)
    assert gap.max()<.001,gap
    return dict(matches=len(pts),rim_clearance_mm=max(distances),mounts=len(q["mounts"]),refilled_deck=q["infill"])


def inspect_stacks(plan,parts,m):
    records=[]
    for row in plan["funnels"]:
        ids=row["skin"]+row["crown"]+row["detail"]
        shapes=geometry_of(parts,m,ids)
        h=row["levels"][-1]+.31
        slots=[]
        for x in (-1.63,-.65,.65,1.63):
            for z in (-4.37,-2.55,-.88,.87,2.55,4.32):
                q=[x,h,z+row["z"]]
                d=ng.ray_hits(q,np.array([0,-1.,0.]),shapes)
                result=not (d<1.90).any()
                slots.append(bool(result))
        count=sum(slots)
        assert count>=19,(row["name"],count)
        records.append(dict(name=row["name"],components=len(ids)+len(row["base"]),mouth_open_samples=count,sampled=len(slots),
                            lips=row["levels"][-3:]))
    return records


def main():
    run()
    tested=json.loads((HERE/"engineering.json").read_bytes())
    plan=json.loads((HERE/"build.json").read_bytes())
    _,p,g,m=read_full(FILE)
    _,p0,g0,m0=read_full(INPUT)
    assert len(p)==3200
    assert not any(p[i].find("color").get("hex")=="FF0000" for i in p if i in g[HULL]+g[FLOOR]+g[RIM])
    assert set(plan["red"]["raw_ids"])<=set(map(int,plan["removed"]))
    assert tested["red"]["sections"]==16
    assert max(v for k,v in tested["red"].items() if k.endswith("_mm"))<=1.
    assert min(tested["fittings"]["wavebreak_mm"])>6 and min(tested["fittings"]["guide_seats_mm"])>6
    assert tested["rails"]["faults"]==[]
    assert all(1293<=int(p[i].get("id"))<=1312 for i in g[RAIL])
    assert set(tested["wood"])=={WOOD_COLOR}
    assert GRAY=="303D43"
    assert tested["armor"]["max_mm"]<1.
    plates=contact(p,g,m,plan)
    assert all(r["area"]>0. for r in plates)
    fillets=inspect_tip(plan,p,g,m)
    stacks=inspect_stacks(plan,p,m)
    brace_count=len(plan["brace_contacts"])
    assert all(row["mated_part"] in p and row["part"] in p for row in plan["brace_contacts"])
    # Installed anchors and steering remain the player's original units,
    # with their original native shape and physics attributes.
    for i in set(g0["锚窝与锚筒"]+g0["推进轴系"]+g0["舭龙骨"]):
        assert p[i].get("id")==p0[i].get("id")
        a,b=m[i],m0[i]
        if a and b:
            assert np.array_equal(a[0],b[0])
    result={**tested,"platforms":plates,"funnel_mouths":stacks,"tip_rim":fillets,
            "braced_foot_count":brace_count,"part_count":len(p),"source_hull_swatch":GRAY,"wood_rgb":WOOD_COLOR,
            "foredeck_gray_sample_png":"codex-clipboard-3f1cff24-58ee-4c2a-a8d7-7d9836e62ddb.png",
            "V16_only_warped_quads":tested["geometry"]["invalid"],
            "unsupplied_weapon_example_locations":plan["unmatched_weapons"],
            "in_game_loadout_observed":False}
    (HERE/"Acceptance.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    print("FINAL",len(p),"platforms",len(plates),"funnel",stacks,"guide",fillets,"braces",brace_count,
          "weapon number",len(tested["weapons"]),flush=True)

if __name__=="__main__":
    main()

