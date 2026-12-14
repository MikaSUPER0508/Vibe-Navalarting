from collections import Counter
from hashlib import sha256
import json
import xml.etree.ElementTree as ET

from refit import D, F, INPUT, MODEL, V3, Decks, deck_field, load, native, np, xml_xyz
from survey import Image, ImageDraw, raster
from layout import normals


def mesh_at(p,t):
    return (t*xml_xyz(p.find("scale")))@native.rotation(p.find("rotation")).T+xml_xyz(p.find("position"))


def supports(p,v,cap,lower=True):
    r=native.rotation(p.find("rotation"))
    axis=r[:,1]*(1 if lower else -1)
    h=v@axis
    underside=v[abs(h-h.min())<1e-6]
    points=np.concatenate((underside,underside.mean(0)[None,:]),axis=0)
    dr=cap.y(points[:,0],points[:,2])-points[:,1]
    assert np.isfinite(dr).all()
    return [float(dr.min()),float(dr.max())]


def checks():
    previous,old=load(INPUT)
    tree,now=load(MODEL)
    doc=json.loads((D/"Build.json").read_text(encoding="utf-8"))
    assert len(now)==doc["count"]==1499
    assert sha256(MODEL.read_bytes()).hexdigest()==doc["model_sha256"]
    assert set(now)-set(old)==set(doc["added"]) and set(old).issubset(now)
    for i in set(old)-set(doc["modified"]):
        assert ET.tostring(now[i])==ET.tostring(old[i])
    assert sum(p.get("id")=="249" for p in now.values())==4
    ww={i:native.mesh(p) for i,p in now.items() if p.get("id") in {"701","0"}}
    abc_margin=min(float(v[:4,2].mean()-v[4:,2].mean())
                   for i,(v,_) in ww.items() if now[i].get("id")=="701")
    assert abc_margin>0
    assert all(normals(v[F[:2]])[:,2].min()>0 for i,(v,_) in ww.items() if now[i].get("id")=="701")
    new_shapes=[i for i in doc["added"]+doc["modified"] if i in ww]
    assert all(native.volume(*ww[i])>0 for i in new_shapes)

    stock=np.load(V3/"weapon_preview.npz")
    near=deck_field(previous,old)
    contact=[]
    for bank in doc["rack_positions"]:
        i=bank["instance_id"]
        m=np.unique(stock["249"].reshape(-1,3),axis=0)
        foot=m[m[:,1]<m[:,1].min()+1e-4]
        pts=mesh_at(now[i],foot)
        gaps=near.y(pts[:,0],pts[:,2])-pts[:,1]
        assert np.isfinite(gaps).all() and gaps.min()>0 and gaps.max()<.005
        placed=mesh_at(now[i],m)
        contact.append({"id":i,"contact_inset_m":[float(gaps.min()),float(gaps.max())],
                        "bbox_xyz_m":[placed.min(0).tolist(),placed.max(0).tolist()]})

    boxes=[]
    for box in doc["launcher_boxes"]:
        members=[box["plinth"],box["enclosure"],*box["covers"]]
        assert len(set(members))==box["pieces"]==6
        for i in box["covers"]:
            assert now[i].get("ignorePhysics")=="true"
        foot=ww[box["plinth"]][0][[2,3,6,7]]
        inset=near.y(foot[:,0],foot[:,2])-foot[:,1]
        assert np.isfinite(inset).all() and inset.min()>0
        base=Decks(ww[box["plinth"]][0][F[8:10]])
        i=box["enclosure"]
        v,f=ww[i]
        ground=supports(now[i],v,base)
        assert min(ground)>-.001 and max(ground)<.001,ground
        shell=v[f]
        upward=normals(shell)[:,1]>0
        roof=Decks(shell[upward])
        lid_info=[]
        for i in box["covers"]:
            lid_contact=supports(now[i],ww[i][0],roof)
            lid_info.append(lid_contact)
            assert min(lid_contact)>-.001 and max(lid_contact)<.035,(i,lid_contact)
        boxes.append({"side":box["side"],"count":len(members),"max_plinth_embed_m":float(inset.max()),
                      "enclosure_contact":ground,"cover_contact_m":lid_info})

    def draw(poses, mesh):
        t,c=[],[]
        for i,p in poses.items():
            g=native.mesh(p)
            tri=g[0][g[1]] if g else mesh_at(p,mesh[p.get("id")])
            hx=p.find("color").get("hex")
            t.append(tri)
            c.append(np.tile([int(hx[k:k+2],16) for k in [0,2,4]],(len(tri),1)))
        return np.concatenate(t),np.concatenate(c)

    t,c=draw(now,stock)
    sheet=Image.new("RGB",(1500,1050),"#18202b")
    pen=ImageDraw.Draw(sheet)
    y=0
    for title,eye,center,size,pix in [
        ("V3.1  /  four stock launchers and two box assemblies",[1,.57,.58],[0,10.5,26.5],[30,12],25),
        ("Port installations",[-1,.75,.33],[0,9.4,26.8],[15,8],25),
        ("Starboard installations",[1,.75,-.33],[0,9.4,26.8],[15,8],25),
    ]:
        im,_=raster(t,c,eye,center,size,pix)
        if title.startswith("V3.1"):
            x=0
        else:
            x=750 if title.startswith("Starboard") else 0
        pen.text((x+11,y+5),title,fill="white")
        sheet.paste(im,(x,y+24))
        if title.startswith(("V3.1","Starboard")):
            y+=24+im.height
    sheet.crop((0,0,1500,y)).save(D/"Preview.png")
    result={"sha256":doc["model_sha256"],"parts":len(now),"types":Counter(p.get("id") for p in now.values()),
            "all_701_forward_min_m":abc_margin,"other_v3_parts_preserved":len(old)-len(doc["modified"]),
            "launcher_mounts":contact,"box_mounts":boxes,"game_load":"Not checked"}
    (D/"Verification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    checks()
