import json
import xml.etree.ElementTree as ET
import numpy as np

from stage import *
from check import ring_joins
from check_shape import grade
from counter import frame
from delivery import raster
from edit import unit
from fairlead_tip import GROUP
from loft import perimeter
from path_check import segment_probes
from proof import armor, outboard, shaft_report
from verify import read_geometry
from check_bow_exposure import visible
from quality_read import shape


def edges(mesh,ids,y,top):
    curves=[]
    for i in ids:
        v,f=mesh[i]
        h=float(v[:,1].max() if top else v[:,1].min())
        if abs(h-y)>.00022 or np.ptp(v[:,1])<.003:
            continue
        k=np.unique(np.sort(f[:,[[0,1],[1,2],[2,0]]].reshape(-1,2),axis=1),axis=0)
        w=v[k]
        good=(abs(w[:,:,1]-y).max(1)<.00022)&(np.abs(w[:,0,2]-w[:,1,2])>1.e-6)
        curves.extend(w[good])
    return np.asarray(curves)


def yellow_readout(m,g,e0,e1,y):
    ids=g[HULL]+g[WOOD]+g[RIM]+g[FLOOR]
    a=edges(m,ids,y,True)
    b=edges(m,ids,y,False)
    stations=np.linspace(e0+.00025,e1-.00025,205)
    values=[]
    for side in (1.,-1.):
        l,r=outboard(a,stations,side),outboard(b,stations,side)
        gap=np.linalg.norm(l-r,axis=1)
        values.append(dict(valid=int(np.isfinite(gap).sum()),max_mm=float(np.nanmax(gap)*1.e3),
                           p90_mm=float(np.nanquantile(gap,.90)*1.e3)))
    return values


def outside_visibility(p,g,m,plan,old=False):
    center=np.array([0.,2.40,-137.91])
    ids=set(g[HULL]+g[WATER]+g[HAWSE]+g[FLOOR]+g[RIM])
    ring=plan["stern"]["collar"]
    v=p[ring]
    scale=rvec(v,"scale")
    orient=ng.rotation(v.find("rotation"))
    origin=rvec(v,"position")+orient[:,1]*scale[1]*.5
    x,y=scale[[0,2]]*.5*.91
    circle=np.linspace(0.,2*np.pi,25)[:-1]
    segments=np.c_[np.cos(circle)*x,np.zeros(len(circle)),np.sin(circle)*y]@orient.T+origin
    face=np.stack([np.repeat(origin[None,:],len(segments),axis=0),segments,np.roll(segments,-1,axis=0)],axis=1)
    red=plan["stern"]["before_liner" if old else "connector"]
    geometry=[]
    colors=[]
    for i in ids:
        v,f=m[i]
        if v[:,2].min()>-134.7 or v[:,1].max()<1.5:
            continue
        q=v[f]
        geometry.append(q)
        colors.extend([[246,1,1] if i in red else [95,103,110]]*len(q))
    results=[]
    for view in (np.array([.64,.10,-.76]),np.array([-.64,.10,-.76]),np.array([0.,.12,-1.])):
        a=np.array(raster(np.concatenate(geometry),np.array(colors),center,view,[1.,0.,0.],(340,410),220.))
        poly=np.array(raster(face,np.tile([240,1,1],(len(face),1)),center,view,[1.,0.,0.],(340,410),220.))
        visible=(a[:,:,0]>150)&(a[:,:,1]<28)
        clear=(poly[:,:,0]>150)&(poly[:,:,1]<28)
        widened=clear.copy()
        # The known prefab triangulation can differ by a pixel at the edge.
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(2,0),(-2,0),(0,2),(0,-2)):
            widened|=np.roll(clear,(dx,dy),axis=(0,1))
        results.append(int(np.sum(visible&~widened)))
    return results


def deck_y(mesh,pts,upper=True):
    answer=[]
    for x,z in pts:
        hit=ng.ray_hits(np.array([x,12.,z]),np.array([0.,-1.,0.]),mesh)
        answer.append(12.-float(hit.min() if upper else hit.max()) if len(hit) else np.nan)
    return np.array(answer)


def guide_check(p,g,m,plan):
    ids=plan["fairlead"]["ids"]
    assert set(ids)==set(g[GROUP]) and all(p[i].get("id")=="701" for i in ids)
    assert all(m[i][0][:,2].min()>141.50 for i in ids)
    from fairlead_tip import ROOF
    f0=np.concatenate([m[i][0][m[i][1]] for group in (HULL,FLOOR,RIM) for i in g[group]
        if m[i][0][:,2].max()>141.49 and m[i][0][:,1].max()>8.8])
    foot=[]
    for i in ids:
        role=plan["new"][str(i)][1]
        if not role.endswith(("下槛","基座")):
            continue
        v,f=m[i]
        center=v.mean(0)
        low=deck_y(v[f],[center[[0,2]]],False)[0]
        top=deck_y(f0,[center[[0,2]]])[0]
        foot.append([i,float(top-low)])
    assert min(q[1] for q in foot)>.005,foot
    mount=np.concatenate([m[i][0][m[i][1]] for i in ids[:-2]])
    join=[]
    for i in ids[-2:]:
        v,f=m[i]
        a,b=v[:4].mean(0),v[4:].mean(0)
        direction=unit(b-a)
        marks=np.array([a+.038*direction,b-.038*direction])
        lo=deck_y(v[f],marks[:,[0,2]],False)
        y=deck_y(mount,marks[:,[0,2]])
        join.append((y-lo).tolist())
    assert np.isfinite(join).all(),join
    assert np.min(join)>-.008,join
    return dict(parts=len(ids),deck_min_mm=min(q[1] for q in foot)*1e3,bridge_overlap_m=join)


def proof():
    plan=json.loads((HERE/"build.json").read_bytes())
    r0,p0,g0,m0=read_full(INPUT);r,p,g,m=read_full(CANDIDATE)
    assert len(p)==2600 and len(p0)==2464
    assert plan["source"]==sha(INPUT) and plan["final"]==sha(CANDIDATE)
    before,after=set(p0),set(p)
    removed=set(map(int,plan["removed"]));new=set(map(int,plan["new"]))
    assert before-after==removed and after-before==new
    assert set(map(int,plan["marked_input"]))<=removed|set(plan["modified"])
    for i in before-removed-set(plan["modified"]):
        assert ET.tostring(p0[i]).strip()==ET.tostring(p[i]).strip()
    for key,ids in g.items():
        assert set(ids)<=after and len(ids)==len(set(ids))
    assert set(j["exterior"] for j in plan["openings"])==set(j["exterior"] for j in V13["openings"])
    frozen=[int(i) for i,(_,role) in V11_BUILD["new"].items()
            if role.endswith(("甲板整件出链环","甲板开口整板","导管至甲板出口座"))]
    assert all(ET.tostring(p[i]).strip()==ET.tostring(p0[i]).strip() for i in frozen)
    n=read_geometry(p,m,plan)
    assert not n["invalid"] and n["max_snap_mm"]<1.
    paths=segment_probes(m,plan["openings"])
    assert all(seg["probes"]["0.12"]["blocked"]==0 for s in paths for seg in s["segments"])
    ring=ring_joins(p,plan["openings"])
    assert min(r["minimum_wall_overlap_mm"] for r in ring)>1.
    checked=armor(m,g)
    max_armor=max(max(r["left_mm"],r["right_mm"]) for r in checked)
    assert max_armor<1.
    lower=[yellow_readout(a,b,97.8,114.,3.0775) for a,b in [(m0,g0),(m,g)]]
    upper=[yellow_readout(a,b,91.66,97.8,5.5) for a,b in [(m0,g0),(m,g)]]
    print("yellow lower",lower,"upper",upper,flush=True)
    assert all(q["valid"]==205 and q["max_mm"]<=1. for q in lower[-1]+upper[-1])
    a,b=grade(m0,V13["stern"]["ids"]),grade(m,plan["stern"]["ids"])
    assert a["max_deg"]>b["max_deg"] and a["p90_deg"]>b["p90_deg"],(a,b)
    intrusion=[outside_visibility(c,d,e,plan,k==0) for k,(c,d,e) in enumerate([(p0,g0,m0),(p,g,m)])]
    print("aft liner exterior",intrusion,flush=True)
    assert not any(intrusion[1]),intrusion
    guides=guide_check(p,g,m,plan)
    shafts=shaft_report(g0,m0,g,m,V12)
    direction=[]
    bow_visibility=[]
    for k,op in enumerate(plan["openings"]):
        part=p[op["exterior"]]
        center=rvec(part,"position")
        nvec=ng.rotation(part.find("rotation"))[:,1]
        nodes=np.asarray(op["clear_path"])
        assert (nodes[0]-center)@nvec>0. and (nodes[2]-center)@nvec<0.
        if op["name"].startswith("艏"):
            side=np.sign(center[0])
            assert nvec[0]*side>0. and nvec[2]>0.
            assert abs(nodes[2,0])<abs(nodes[1,0])
            row=plan["bow"][k]
            bow_visibility.append(dict(name=op["name"],
                                       before=visible(m0,p0,g0,V13["openings"][k],side),
                                       after=visible(m,p,g,op,side,row["liner"])))
        else:
            assert nvec[2]<0.
        direction.append(dict(name=op["name"],center=center.tolist(),normal=nvec.tolist()))
    assert not any(v for row in bow_visibility for v in row["after"])
    red_profile=shape(plan,m0,m,g0,g)
    assert red_profile[1]["p90_mm"]<.70*red_profile[0]["p90_mm"]
    result=dict(candidate_sha256=sha(CANDIDATE),input_sha=sha(INPUT),parts=len(p),base_parts=len(p0),
                repair_marker_count=len(plan["marked_input"]),original_deck_exits=len(frozen),edge_check=n,
                armor_intervals=checked,armor_max_mm=max_armor,ring_contacts=ring,clear_passages=paths,
                yellow_lower=lower,yellow_upper=upper,shaft_attachment=shafts,
                stern_seams=[a,b],stern_liner_pixels_outside_mouth=intrusion,fairlead=guides,
                bow_liner_visibility=bow_visibility, mouth_directions=direction, red_OBJ_fit=red_profile,
                bow_grid=[dict(name=q["name"],panels=len(q["ids"]),collar=len(q["rim"]),old=q["old_plate_count"])
                          for q in plan["bow"]])
    (HERE/"verification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    print("count",len(p),"armor",max_armor,"snaps",n["max_snap_mm"],"fairlead",guides)

if __name__=="__main__":
    proof()

