from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import xml.etree.ElementTree as ET

from refit import D,F,INPUT,MODEL,REAR_COARSE_STATIONS,REAR_COARSE_CAP,as_group_ids,id_for
from survey import V1,get_parts,native,np,world_by_id
from verify import game_points,jacobians
from layout import normals,unit
from study import Image,ImageDraw,raster
from trimesh.triangles import closest_point


def snap_check(before,after,groups,meta):
    removed=set(meta["removed"])
    coarse=set(map(int,meta["merged"]))
    regular={(i,r):id_for(i,r) for i in range(63) for r in range(21)
             if id_for(i,r) not in (removed|coarse)}
    blue=set(meta["markers"]["0000FF"])
    yellow=set(meta["markers"]["FFFF00"])
    rail_by_deck={}
    for i,record in meta["bow_lower_rail"].items():
        rail_by_deck.setdefault(record["deck"],[]).append(int(i))
    peak=0.

    def match(a,b):
        nonlocal peak
        distance=np.linalg.norm(a[:,None,:]-b[None,:,:],axis=-1)
        peak=max(peak,float(distance.min(0).max()),float(distance.min(1).max()))

    def face_points(a, ts):
        nonlocal peak
        f=np.repeat(ts,len(a),axis=0)
        q=np.tile(a,(len(ts),1))
        d=np.linalg.norm(q-closest_point(f,q),axis=1).reshape(len(ts),len(a))
        peak=max(peak,float(d.min(0).max()))

    for (i,r),pid in regular.items():
        p=after[pid]
        if r==20 and pid in blue:
            continue
        if (j:=regular.get((i+1,r))):
            if r==20 and j in blue:
                for k in [j]+rail_by_deck[j]:
                    face_points(after[k][4:],p[F[:2]])
                continue
            if r==19 and (id_for(i,20) in yellow)!=(id_for(i+1,20) in yellow):
                long,short=(pid,j) if id_for(i,20) in yellow else (j,pid)
                long_face=after[long][F[:2] if long==pid else F[2:4]]
                short_face=after[short][:4] if short==pid else after[short][4:]
                face_points(short_face,long_face)
                end_a=[0,1] if short==pid else [4,5]
                face_points(after[id_for(i if short==pid else i+1,20)][end_a],long_face)
            else:
                match(p[:4],after[j][4:])
        if (j:=regular.get((i,r+1))):
            if j not in blue:
                match(p[[0,1,4,5]],after[j][[2,3,6,7]])
            else:
                tri=p[F[8:10]]
                for k in [j]+rail_by_deck[j]:
                    face_points(after[k][[2,3,6,7]],tri)

    for a,b in zip(REAR_COARSE_STATIONS,REAR_COARSE_STATIONS[1:]):
        r=REAR_COARSE_CAP
        cell=after[id_for(a,0)]
        for i in range(a,b):
            face_points(after[id_for(i,r)][[2,3,6,7]],cell[F[8:10]])
        if b==REAR_COARSE_STATIONS[-1]:
            for j in range(r):
                face_points(after[id_for(b,j)][4:],cell[F[:2]])
        else:
            match(cell[:4],after[id_for(b,0)][4:])

    deck_ids=set().union(*(groups[name] for name in ["Main deck","Raised deck","Flight deck"]))
    errors=[]
    shoulder_drift=0.
    for i in deck_ids:
        p=after[i]
        hi=p[[0,1,4,5]]
        bot=p[[2,3,6,7]]
        errors.extend(abs(hi[:,1]-bot[:,1]-.05))
        assert abs(hi[:,1]-before[i][[0,1,4,5],1]).max()<1e-5
        if i>1323:
            match(bot,after[i-1][[0,1,4,5]])
        if i in blue:
            for k in rail_by_deck[i]:
                rail=after[k]
                record=meta["bow_lower_rail"][str(k)]
                old=after[record["wall_template"]][[2,3,6,7]]
                foot=rail[[0,1,4,5]]
                starboard=rail[:,0].mean()>0
                inner=[1,3,5,7] if starboard else [0,2,4,6]
                dside=[0,2,4,6] if starboard else [1,3,5,7]
                match(p[dside],rail[inner])
                disparity=np.linalg.norm(old[:,None]-foot[None,:,:],axis=-1)
                shoulder_drift=max(shoulder_drift,float(disparity.min(0).max()),float(disparity.min(1).max()))
            index=(i-1)//21
            if id_for(index+1,20) in blue:
                match(p[:4],after[id_for(index+1,20)][4:])
                for a,b in zip(rail_by_deck[i],rail_by_deck[id_for(index+1,20)]):
                    match(after[a][:4],after[b][4:])

    for i in yellow:
        p=after[i-1][[0,1,4,5]]
        candidates=[after[k][[2,3,6,7]] for k in groups["Raised structure"]]
        b=min(candidates,key=lambda q:np.linalg.norm(p-q))
        match(p,b)
    assert peak<.001,peak
    deck_err=float(max(errors))
    assert deck_err<.00001 and shoulder_drift<.001
    return dict(max_checked_join_gap_m=peak,remaining_deck_parts=len(deck_ids),
                maximum_deck_thickness_error_m=deck_err,maximum_bulwark_foot_gap_m=shoulder_drift)


def angular_results(before,after,marked):
    def normal_map(parts):
        return {i:unit(normals(v[F[6:8]])) for i,v in parts.items()}
    a,b=normal_map(before),normal_map(after)
    results={}
    for name,sub in (("aft",{i for i in marked if i<600}),("bow",{i for i in marked if i>900})):
        refs=[]
        for i in range(63):
            for r in range(14):
                j=id_for(i,r)
                for k,ja,ka in ((id_for(i+1,r),1,0),(id_for(i,r+1),0,1)):
                    if k not in b or j not in b or (j not in sub and k not in sub):
                        continue
                    refs.append((j,k,ja,ka))
        results[name]={"comparable_seams":len(refs)}
        for name2,m in [("v1",a),("v2",b)]:
            angle=np.array([np.degrees(np.arccos(np.clip(m[j][i1]@m[k][i2],-1,1))) for j,k,i1,i2 in refs])
            results[name][name2]={"median_degrees":float(np.median(angle)),"p90_degrees":float(np.quantile(angle,.9)),
                                  "maximum_degrees":float(angle.max())}
    return results


def preview(original,marked,done):
    def triangles(ps):
        verts=np.array([game_points(p) for p in ps.values()])
        colors=np.array([[int(p.find("color").get("hex")[i:i+2],16) for i in [0,2,4]] for p in ps.values()])
        return verts[:,F].reshape(-1,3,3),np.repeat(colors,12,axis=0)

    baseline={i:original[i] for i in marked}
    tri,col=triangles(done)
    old_t,old_col=triangles(baseline)
    sheet=Image.new("RGB",(1320,1188),"#18202b")
    draw=ImageDraw.Draw(sheet)
    rows=[
        ("V2  /  profile", [1,.21,.15],[0,1.7,0],[110,18],6),
        ("Aft run and skeg", [1,-.52,-.33],[0,-4,-69],[33,11],10),
        ("Bow bulb and shoulder", [1,-.43,.34],[0,-3,88],[33,14],10),
        ("Foredeck and bulwark", [1,.58,.74],[0,10,86],[33,13],10),
    ]
    y=0
    for iteration,(title,eye,center,extents,px) in enumerate(rows):
        variants=[(tri,col)] if iteration==0 else [(old_t,old_col),(tri,col)]
        for j,(a,b) in enumerate(variants):
            im,_=raster(a,b,eye,center,extents,px)
            label=title if iteration==0 else f"{'V1' if j==0 else 'V2'}  /  {title}"
            x=j*660
            draw.text((x+10,y+5),label,fill="#f4f6fb")
            sheet.paste(im,(x,y+24))
        y+=im.height+24
    sheet.crop((0,0,1320,y)).save(D/"Preview.png")


def check():
    meta=json.loads((D/"Build.json").read_text(encoding="utf-8"))
    _,base=get_parts(INPUT)
    tree,parts=get_parts(MODEL)
    _,original=get_parts(V1/"Alaska_Hull_68.81x.na")
    groups=as_group_ids(tree.find("ship"))
    w=world_by_id(base)
    current={i:game_points(p) for i,p in parts.items()}
    assert len(parts)==meta["parts"]<=1500 and sorted(parts)==sorted(x for g in groups.values() for x in g)
    arr=np.array(list(current.values()))
    vol=np.array([native.volume(x,F) for x in arr])
    front=arr[:,:4,2].mean(1)-arr[:,4:,2].mean(1)
    n=normals(arr[:,F[:2]].reshape(-1,3,3))[:,2]
    jac=jacobians(arr)
    assert vol.min()>0 and front.min()>0 and n.min()>0 and jac.min()>0
    assert all(len(np.unique(x,axis=0))==8 for x in arr)
    props=Counter(p.find("color").get("hex") for p in parts.values())
    assert not set(props)&set(meta["markers"])
    palette=meta["underwater_color"]
    _,prior=get_parts(D/"pre_palette"/MODEL.name)
    assert sorted(prior)==sorted(parts)
    allowed=set(groups["Underwater hull"])
    recolored=0
    for i,p in prior.items():
        if i in allowed and p.find("color").get("hex")==palette["before"]:
            p=deepcopy(p)
            p.find("color").set("hex",palette["after"])
            recolored+=1
        assert ET.tostring(p)==ET.tostring(parts[i]),i
    assert recolored==palette["parts"]==821
    joins=snap_check(w,current,groups,meta)
    before_after=angular_results(w,current,meta["markers"]["00FF00"])
    black=set(meta["markers"]["000000"])
    changed=set(meta["adjusted_vertices"])
    assert all(np.array_equal(native.mesh(base[i])[0],native.mesh(parts[i])[0])
               for i in set(parts)&set(base)-changed)
    grid=np.load(D/"grids.npz")
    delta=abs(grid["before"][:,:,0]-grid["after"][:,:,0])
    preview(original,base,parts)
    report=dict(sha256=sha256(MODEL.read_bytes()).hexdigest(),total_parts=len(parts),
                group_counts={k:len(v) for k,v in groups.items()},black_marked_v1=len(black),
                black_marked_regions_v2=sum(i in current for i in black),
                buried_yellow_decks_removed=sum(i not in current for i in meta["markers"]["FFFF00"]),
                min_volume_m3=float(vol.min()),min_abc_z_delta_m=float(front.min()),min_abc_normal_z=float(n.min()),
                min_sampled_jacobian=float(jac.min()),angles=before_after,**joins,
                aft_maximum_half_width_change_m=float(delta[:30].max()),
                bow_maximum_half_width_change_m=float(delta[40:].max()),
                underwater_color_only_update=palette,
                game_load="Not checked")
    assert report["sha256"]==meta["candidate_sha256"]
    (D/"Verification.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    check()
