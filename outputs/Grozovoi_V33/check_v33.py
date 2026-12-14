
from build_v33 import *
from hydro_v32 import SPEC,report

DRAFT_ASSET={"box":[4.599999904632568,4.0,4.599999904632568],"proxy":{"density":.5}}
SPEC["35913"]=DRAFT_ASSET


def face_coords(v,i,j):
    return np.array([v[i],v[j]])


def compare(a,b):
    distances=np.linalg.norm(a[:,None]-b[None],axis=2)
    return float(max(distances.min(0).max(),distances.min(1).max()))


def selected(v,points):
    return np.array([v[np.argmin(np.linalg.norm(v-q,axis=1))] for q in points])


def check_wing(parts,wing,meta):
    side=wing["side"]
    all_meshes={}
    faces={}
    for row_data in wing["plates"]:
        p=parts[row_data["id"]]
        assert p.get("id")=="701" and p.get("ignorePhysics") is None
        assert p.find("color").get("hex")=="536572"
        v,f=N.mesh(p)
        assert compare(v,np.array(row_data["corners_world"]))<.000001
        assert N.volume(v,f)>1e-8
        k,j=row_data["band"],row_data["station"]
        all_meshes[k,j]=v
        faces[k,j]=(v,f)
    a,b=row(LOW_OUT,13.644,side),row(LOW_IN,13.656,side)
    rows=[(row(LOW_OUT,12.624,side),row(LOW_IN,12.624,side)),
          (a,b),(row(TOP_OUT,13.8555,side),row(TOP_IN,13.8555,side))]
    seams=[]
    for k in range(2):
        for j in range(1,len(a)-1):
            common=np.array([rows[k][0][j],rows[k][1][j],
                             rows[k+1][0][j],rows[k+1][1][j]])
            seams.append(compare(selected(all_meshes[k,j-1],common),selected(all_meshes[k,j],common)))
    for j in range(len(a)-1):
        common=np.array([a[j],a[j+1],b[j],b[j+1]])
        seams.append(compare(selected(all_meshes[0,j],common),selected(all_meshes[1,j],common)))
    assert max(seams)<.001
    floor=next(x for x in meta["platforms"] if x["source"]==wing["source"])
    support=[i for i in floor["ids"] if meta["added"][str(i)].endswith("floor")]
    floor_tris=V.cat(parts,support)
    top=12.7245
    matches=[]
    for j in range(len(a)-1):
        probes=[]
        for f in np.linspace(.05,.95,19):
            outer=LOW_OUT[j]*(1-f)+LOW_OUT[j+1]*f
            inner=LOW_IN[j]*(1-f)+LOW_IN[j+1]*f
            d=inner-outer
            d*=np.array([side,1.])
            d/=np.linalg.norm(d)
            probes.append(inner*[side,1]+d*.0007)
        y=exterior(np.array(probes),floor_tris[:,:,[1,0,2]],1.)
        match=np.abs(y-top)<.00001
        if not match.all():
            print("foot",wing["source"],j,int(match.sum()),np.array(probes)[~match].round(5).tolist()[:6])
        matches.append(int(match.sum()))
    print(wing["source"],"world seams",len(seams),max(seams),"floor support probes",matches,flush=True)
    return {"side":side,"seams_checked":len(seams),"max_world_seam_m":max(seams),
            "obj_station_error_m":wing["obj_station_error_m"],"deck_edge_matches_by_segment":matches}


def paint_ids():
    root=V32.parent
    earlier=json.loads((root/"Grozovoi_V27/Build.json").read_text("utf-8"))["paint"]["skin"]
    later=json.loads((root/"Grozovoi_V28/Build.json").read_text("utf-8"))["upper_paint"]["color_panels"]
    merges=json.loads((root/"Grozovoi_V31_Livery_Compact/Grozovoi_V31_Livery_Compact.json").read_text("utf-8"))["merged_into"]
    result=set(earlier)|{p["id"] for p in later}
    assert len(result)==989
    for keep,absorbed in merges.items():
        result-=set(absorbed)-{int(keep)}
    assert len(result)==846
    return result


def check():
    report_data=json.loads((D/"Build.json").read_text("utf-8"))
    meta=json.loads((V32/"Geometry.json").read_text("utf-8"))
    s0,base,g0=R.read(BASE)
    s1,after,g1=R.read(OUT)
    removed,added=set(report_data["removed"]),set(report_data["added"])
    repaired=set(map(int,report_data["ABCD_rounding_repairs"]))
    assert base.keys()-after.keys()==removed and after.keys()-base.keys()==added
    assert set(report_data["marks"])<removed
    assert S.digest(BASE)==report_data["source_sha256"] and S.digest(OUT)==report_data["sha256"]
    assert s1.attrib==dict(s0.attrib,description=DESC)
    for i in (set(base)&set(after))-repaired:
        assert ET.tostring(base[i])==ET.tostring(after[i]),i
    for group,values in g0.items():
        assert g1[group]==[i for i in values if i not in removed]+(sorted(added) if group==GROUP else [])
    for i in repaired:
        assert np.max(np.linalg.norm(N.mesh(after[i])[0]-N.mesh(base[i])[0],axis=1))<.00005
    n701=0
    for i,p in after.items():
        if p.get("id")=="701":
            v,f=N.mesh(p)
            assert forward(v),i
            n701+=1
    paints=paint_ids()&set(after)
    assert all(after[i].get("ignorePhysics")=="true" for i in paints)
    a=report(base)
    b=report(after)
    wings=[check_wing(after,r,meta) for r in report_data["wings"]]
    audit={"sha256":S.digest(OUT),"parts":len(after),"701_world_forward":n701,
           "paint_only_panels_read_back":len(paints),"paint_only_ignorePhysics_true":len(paints),
           "wings":wings,"legacy_ABCD_precision_repairs_m":report_data["ABCD_rounding_repairs"],
           "physics_before":a,"physics_after":b,
           "extra_mod_part_calculation":{"35913":DRAFT_ASSET,"source":"local Weapon Collection prefab"},
           "in_game_checked":False}
    (D/"Verification.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding="utf-8")
    print("verified",len(after),n701,len(paints),a["mass_t"],b["mass_t"],b["static_waterline_y_m"])

if __name__=="__main__":check()

