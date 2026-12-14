import copy
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from session import CANDIDATE, GAME, HERE, INPUT, LIMIT, MARKS, V10_BUILD, V11_BUILD, read_full, sha
from check import ring_joins
from edit import HAWSE, HULL, WATER, ng
from supports import chosen_root, penetration, root_points
from verify import middle_rim, open_paths, read_geometry


def seams_at(mesh, ids, y, top):
    curves=[]
    for i in ids:
        v,f=mesh[i]
        u=float(v[:,1].max() if top else v[:,1].min())
        if abs(u-y)>.00026 or np.ptp(v[:,1])<.12:
            continue
        e=v[np.unique(np.sort(f[:,[(0,1),(1,2),(2,0)]].reshape(-1,2),axis=1),axis=0)]
        mask=(np.abs(e[:,:,1]-y).max(1)<.00027)&(np.abs(e[:,1,2]-e[:,0,2])>.0000005)
        curves.extend(e[mask])
    return np.asarray(curves)


def outboard(edges,z,side):
    z0,z1=edges[:,:,2].min(1),edges[:,:,2].max(1)
    slope=(edges[:,1]-edges[:,0])/(edges[:,1,2]-edges[:,0,2])[:,None]
    results=[]
    for t in z:
        ok=(z0-2.e-6<=t)&(t<=z1+2.e-6)
        if not ok.any():
            ok=(z0-.00022<=t)&(t<=z1+.00022)
        sample=np.clip(t,z0[ok],z1[ok])
        s=edges[ok,0]+(sample-edges[ok,0,2])[:,None]*slope[ok]
        results.append(s[np.argmax(s[:,0]*side)] if len(s) else [np.nan]*3)
    return np.asarray(results)


def armor(mesh,g):
    tiers=(-1.04,-.52,0.,.52,1.04)
    hull=np.concatenate([mesh[i][0] for i in g[HULL]])
    qs=np.r_[hull[:,2].min(),np.arange(-130.,141.,10.),hull[:,2].max()]
    results=[{"a":float(a),"b":float(b),"left_mm":0.,"right_mm":0.,"points":0}
             for a,b in zip(qs,qs[1:])]
    for y in tiers:
        a=seams_at(mesh,g[HULL if y==-1.04 else WATER],y,True)
        b=seams_at(mesh,g[HULL if y==1.04 else WATER],y,False)
        # Compare the actual transformed face outlines on the two sides of
        # each seam. A resaved float is allowed to sit at y +/- a few microns.
        lo=max(a[:,:,2].min(),b[:,:,2].min())
        hi=min(a[:,:,2].max(),b[:,:,2].max())
        point=np.unique(np.r_[np.arange(lo+.0002,hi-.0002,.09),
                              a[:,:,2].ravel(),b[:,:,2].ravel(),qs[1:-1]])
        point=point[(point>=lo+.0002)&(point<=hi-.0002)]
        for side,caption in ((1,"right_mm"),(-1,"left_mm")):
            v=outboard(a,point,side); w=outboard(b,point,side)
            e=np.linalg.norm(v-w,axis=1)*1000.
            assert np.isfinite(e).all(),(y,side,point[~np.isfinite(e)].tolist())
            for row in results:
                sel=(point>=row["a"])&(point<=row["b"])
                if sel.any():
                    row[caption]=max(row[caption],float(e[sel].max()))
                    row["points"]+=int(sel.sum())
    return results


def interfaces(plan,before,after,groups):
    new=set(map(int,plan["new"]))
    remain=set(before)&set(after)
    shell=set(groups[HULL]+groups[WATER]+groups[HAWSE])
    verts0=np.concatenate([after[i][0] for i in shell&remain])
    verts1=np.concatenate([after[i][0] for i in shell&new])
    regions={}
    b=np.asarray(plan["bow"]["complete_rings"])
    a1=np.asarray(plan["stern"]["guide"])
    bowl_ids=[int(i) for i,(g,r) in plan["new"].items() if r.endswith("锚穴同面外缘")]
    around_bowl=np.concatenate([verts0]+[after[i][0] for i in bowl_ids])
    bow_solids=np.concatenate([after[int(i)][0] for i,(g,r) in plan["new"].items() if r=="前艏全宽实心六面体"])
    for label,values,first,second in (("红标前端共截面",b[:,0],around_bowl,bow_solids),
                                      ("绿标艉水线起始截面",a1[:-1,6],verts0,verts1)):
        pairs=np.r_[values,values*[-1.,1.,1.]]
        e0=np.linalg.norm(pairs[:,None,:]-first[None,:,:],axis=2).min(1)
        e1=np.linalg.norm(pairs[:,None,:]-second[None,:,:],axis=2).min(1)
        regions[label]={"points":len(pairs),"old_side_mm":float(e0.max()*1000),"new_side_mm":float(e1.max()*1000)}
        assert max(e0.max(),e1.max())<=.001,(label,e0.max(),e1.max())
    return regions


def deck_z_seam(m,g,plan):
    # Both original cutout and new outer rim meet at the same deck station.
    from inspect_inputs import cut
    data=[]
    for where,profile in (("新艏甲板",plan["bow"]["roof"]),("艉翘段",plan["stern"]["sheer_roof"])):
        v=np.asarray(profile)
        p=v[np.argsort(v[:,2])]
        x=p[:,0]-np.minimum(.4,p[:,0]*.55)
        all_rim=np.concatenate([m[i][0][m[i][1]] for i in g["齐平勾边"]])
        all_deck=np.concatenate([m[i][0][m[i][1]] for i in g["甲板底板"]])
        differences=[]
        for u in np.linspace(p[0,2]+.00012,p[-1,2]-.00012,45):
            x0=np.interp(u,p[:,2],x)
            y=np.interp(u,p[:,2],p[:,1])
            for sign in (1.,-1.):
                expected=np.array([x0*sign,y,u])
                r=cut(all_rim,2,u);d=cut(all_deck,2,u)
                from verify import closest_on_slice
                q=closest_on_slice(r,expected)
                s=closest_on_slice(d,expected)
                differences.append(float(np.linalg.norm(q-s)))
        m0=max(differences)
        assert m0<.001,(where,m0)
        data.append({"name":where,"gap_mm":m0*1000.})
    return data


def shaft_report(g0,m0,g1,m1,plan):
    def mesh(g,m):
        return np.concatenate([m[i][0][m[i][1]] for family in (HULL,WATER) for i in g[family]])
    t0,t1=mesh(g0,m0),mesh(g1,m1)
    res=[]
    for r in plan["shaft_supports"]:
        i=r["instance"]
        a,b=m0[i][0],m1[i][0]
        axis=1 if np.ptp(a[:,1])>2.5 else 0
        root,foot=chosen_root(a,axis)
        e=np.linalg.norm(a[foot]-b[foot],axis=1).max()
        assert e<.0002
        depth=[]
        for v,w in ((a,t0),(b,t1)):
            p=root_points(v[root])
            f=w[(w[:,:,2].min(1)<p[:,2].max()+.02)&(w[:,:,2].max(1)>p[:,2].min()-.02)]
            depth.append(float(penetration(p,f).min()))
        assert depth[-1]>.075,(i,depth)
        res.append(dict(instance=i,old_m=depth[0],new_m=depth[-1],foot_max_mm=e*1000.))
    return res


def references():
    paths=(Path.home()/"Downloads/Schlachtschiff H.na", GAME/"KMS Württemberg.na")
    result=[]
    for file in paths:
        _,p,_,m=read_full(file)
        ids=[]
        for i,vf in m.items():
            if vf is None or p[i].get("id")!="701":
                continue
            v=vf[0]
            if max(abs(v[:,0]))<4.3 and v[:,2].mean()>120 and v[:,1].mean()>2:
                ids.append(i)
        result.append({"name":file.name,"sha256":sha(file),"examined_701":len(ids),
                       "bow_examples":sorted(ids,key=lambda i:-m[i][0][:,2].mean())[:8]})
    return result


def proof():
    plan=json.loads((HERE/"build.json").read_bytes())
    assert plan["source"]==sha(INPUT) and plan["final"]==sha(CANDIDATE)
    _,p0,g0,m0=read_full(INPUT);_,p,g,m=read_full(CANDIDATE)
    removed=set(map(int,plan["removed"]))
    added=set(map(int,plan["new"]))
    changed=set(plan["modified"])
    assert len(p)==plan["parts"]<=LIMIT and set(p0)-set(p)==removed and set(p)-set(p0)==added
    for family,members in g.items():
        assert set(members)<=p.keys() and len(members)==len(set(members))
        assert set(g0[family])-removed<=set(members)
    for i in set(p0)-removed-changed:
        assert ET.tostring(p0[i]).strip()==ET.tostring(p[i]).strip()
    frozen=[int(i) for i,(g0_,r) in V11_BUILD["new"].items()
            if r.endswith(("甲板整件出链环","甲板开口整板","导管至甲板出口座"))]
    assert all(ET.tostring(p0[i]).strip()==ET.tostring(p[i]).strip() for i in frozen)
    markers={key:len([q for q in values if q[0] in removed]) for key,values in MARKS.items()}
    assert all(markers[k]==len(MARKS[k]) for k in markers),markers
    ng_check=read_geometry(p,m,plan)
    assert not ng_check["invalid"] and ng_check["max_snap_mm"]<1.
    grade=armor(m,g)
    mx=max(max(row["left_mm"],row["right_mm"]) for row in grade)
    assert mx<=1.,mx
    mid=middle_rim(g,m)
    ds=deck_z_seam(m,g,plan)
    sh=shaft_report(g0,m0,g,m,plan)
    links=interfaces(plan,m0,m,g)
    op=[x["calculated_from"] for x in plan["pockets"]]
    aft=copy.deepcopy(next(x for x in V11_BUILD["openings"] if x["name"]=="艉中线"))
    aft["joints"][-2]=plan["stern"]["joint"]
    op.append(aft)
    ring=ring_joins(p,op)
    assert all(x["minimum_wall_overlap_mm"]>=1. for x in ring)
    passages=open_paths(m,{"openings":op})
    assert all(x["radial_probes"]["0.09"]["blocked"]==0 for x in passages)
    out={"sha256":sha(CANDIDATE),"source_sha256":sha(INPUT),"parts":len(p),"source_count":len(p0),
         "marks_rebuilt":markers,"limit":LIMIT,"armor_intervals":grade,"armor_max_mm":mx,
         "geometry":ng_check,"end_interfaces":links,"deck_rim":ds,"middle_rim":mid,
         "original_deck_opening_parts":len(frozen),"passages":passages,"ring_contacts":ring,
         "shaft_supports":sh,"reference_methods":references(),"game_previewed":False}
    (HERE/"verification.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf8")
    print("V12",len(p),"marks",markers,"armor max mm",mx,"701",ng_check)
    print("Deck",ds,"mid",mid,"interfaces",links)
    print("Ring",ring,"shaft",sh)
    print("Ref",out["reference_methods"])


if __name__=="__main__":
    proof()