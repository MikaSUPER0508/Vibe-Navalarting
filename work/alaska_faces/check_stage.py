from collections import Counter
from hashlib import sha256
import json
import xml.etree.ElementTree as ET

from build_stage import D, CAP, Decks, F, INPUT, MODEL, deck_field, load, native, np, xml_xyz
from survey import Image, ImageDraw, raster
from layout import normals,unit
from verify import jacobians


def prefab_world(p,t):
    return (t*xml_xyz(p.find("scale")))@native.rotation(p.find("rotation")).T+xml_xyz(p.find("position"))


def metrics(meta,parts,ww,stock,deck):
    box=meta["placement"]
    parent=parts[box["instance"]]
    member_set={i for i,p in parts.items() if p.get("customPartId")==str(box["instance"])}
    assert set(box["members"])==member_set and len(member_set)==53
    assert xml_xyz(parent.find("rotation"))[[0,2]].max()==0
    floor=Decks([ww[i][0][F[8:10]] for i in box["deck_plinth"]])
    feet_levels=[]
    touches=[]
    ground=[]
    seams=[]
    for i in box["deck_plinth"]:
        p=ww[i][0]
        bottom=p[[2,3,6,7]]
        dx=deck.y(bottom[:,0],bottom[:,2])-bottom[:,1]
        assert abs(dx-.001).max()<.0001,dx
        ground.extend(dx)
    for a,b in zip(box["deck_plinth"],box["deck_plinth"][1:]):
        seams.append(np.linalg.norm(ww[a][0][:4]-ww[b][0][4:],axis=1).max())
    assert max(seams)<.001
    for i in box["base_feet"]:
        p=ww[i][0]
        b=p[abs(p[:,1]-p[:,1].min())<1e-5]
        assert np.isfinite(floor.y(b[:,0],b[:,2])).all(), (i,b)
        feet_levels.extend(b[:,1])
        touches.extend(floor.y(b[:,0],b[:,2])-b[:,1])
    assert np.ptp(feet_levels)<1e-5 and max(abs(np.array(touches)))<.001
    seats=[]
    for x in meta["radar279"]:
        p=parts[x["instance_id"]]
        q=prefab_world(p,np.unique(stock["279"].reshape(-1,3),axis=0))
        low=q[abs(q[:,1]-q[:,1].min())<1e-5]
        b,f=ww[x["base"]]
        tops=b[f]
        tops=tops[abs(tops[:,:,1].min(1)-b[:,1].max())<.0001]
        seat=Decks(tops)
        inset=seat.y(low[:,0],low[:,2])-low[:,1]
        assert np.isfinite(inset).all() and inset.min()>.00090 and inset.max()<.00110
        seats.append({"instance_id":x["instance_id"],"seat_inset_m":float(inset.max())})
    radar=[]
    for row in meta["radar"]:
        p=parts[row["instance_id"]]
        rd=native.rotation(p.find("rotation"))
        n=np.array(row["bearing_normal"])
        d=prefab_world(p,np.array(row["local_plate_center"]))
        gap=float(np.linalg.norm(d-row["seating_ref"]))
        assert gap<.001
        s=np.array(row["stock_normal"])
        angle=float(np.degrees(np.arccos(np.clip(unit(rd@s)@n,-1,1))))
        assert angle<.20
        radar.append({"instance_id":row["instance_id"],"angle_to_outer_wall_degrees":angle,
                      "mount_transform_error_m":gap})
    return dict(level_launcher_box=dict(feet_world_y_m=[float(min(feet_levels)),float(max(feet_levels))],
                                        dock_contact_max_gap_m=float(max(abs(np.array(touches)))),
                                        adapter_deck_seat_embed_m=[float(min(ground)),float(max(ground))],
                                        adapter_joint_max_gap_m=float(max(seams))),
                radar_front_mounts=radar,fire_control_radar_mounts=seats)


def preview(parts,ww,stock):
    ts=[]
    cols=[]
    ignored=[]
    for i,p in parts.items():
        if p.get("isCustomPart")=="true":
            continue
        if i in ww:
            v,f=ww[i]
            t=v[f]
        elif p.get("id") in stock:
            t=prefab_world(p,stock[p.get("id")])
        else:
            ignored.append([i,p.get("id")])
            continue
        cx=p.find("color").get("hex")
        c=[int(cx[k:k+2],16) for k in [0,2,4]]
        ts.append(t)
        cols.append(np.tile(c,(len(t),1)))
    t,c=np.concatenate(ts),np.concatenate(cols)
    sheet=Image.new("RGB",(1520,1570),"#18202b")
    pen=ImageDraw.Draw(sheet)
    row=0
    for j,(title,eye,origin,extents,pixel) in enumerate([
        ("V3.2 / bridge, arrays and director platforms",[1,.44,.77],[0,27,-3],[38,28],20),
        ("Port launcher / level foundation",[-1,.32,.55],[-7,10.3,24.3],[15.2,8],25),
        ("Bridge / arrays and lookout",[.85,.54,1],[0,21,11],[15.2,8],25),
    ]):
        # Cull triangles outside the local image before rasterization.
        v=unit(np.array(eye))
        right=unit(np.cross([0,1,0],v))
        up=np.cross(v,right)
        pt=t-origin
        a,b=pt@right,pt@up
        hx,hy=extents
        mask=(a.min(1)<hx)&(a.max(1)>-hx)&(b.min(1)<hy)&(b.max(1)>-hy)
        im,_=raster(t[mask],c[mask],eye,origin,extents,pixel)
        x=760 if j==2 else 0
        pen.text((x+8,row+5),title,fill="white")
        sheet.paste(im,(x,row+24))
        if j in (0,2):
            row+=24+im.height
    sheet.crop((0,0,1520,row)).save(D/"Preview.png")
    return ignored


def check():
    old_tree,old=load(INPUT)
    _,parts=load(MODEL)
    meta=json.loads((D/"Build.json").read_text("utf-8"))
    assert sha256(MODEL.read_bytes()).hexdigest()==meta["model_sha256"] and len(parts)==meta["parts"]<=CAP
    assert set(parts)-set(old)==set(meta["added"])
    for i in set(old)-set(meta["modified"]):
        assert ET.tostring(old[i])==ET.tostring(parts[i])
    ww={i:native.mesh(p) for i,p in parts.items() if p.get("id") in ["0","701"]}
    v701=np.array([v for i,(v,f) in ww.items() if parts[i].get("id")=="701"])
    forward=v701[:,:4,2].mean(1)-v701[:,4:,2].mean(1)
    assert forward.min()>0
    assert np.min(normals(v701[:,F[:2]].reshape(-1,3,3))[:,2])>0
    assert jacobians(v701).min()>0
    for i in meta["added"]:
        if i in ww:
            assert native.volume(*ww[i])>0
    new_decor=[i for i in meta["added"] if meta["construction"][str(i)]["label"] in
              {"Pilothouse front glazing","Pilothouse side glazing","Pilothouse eyebrow","Lookout aft glazing",
               "Lookout corner glazing","Lookout side glazing","Deckhouse access door","Access door handle"}]
    assert all(parts[i].get("ignorePhysics")=="true" for i in new_decor)
    stock=np.load(D/"stock.npz")
    aligned=metrics(meta,parts,ww,stock,deck_field(old_tree,old))
    ignored=preview(parts,ww,stock)
    doc=dict(sha256=meta["model_sha256"],parts=len(parts),types=Counter(p.get("id") for p in parts.values()),
             abc_minimum_front_delta_m=float(forward.min()),unsupported_preview_ids=ignored,
             checked_decorative_parts=len(new_decor),game_load="Not checked",**aligned)
    (D/"Verification.json").write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(doc,ensure_ascii=False,indent=2))


if __name__=="__main__":
    check()
