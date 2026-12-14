from collections import Counter
from hashlib import sha256
import json

from sculpt import D, F, INPUT, MODEL, Decks, groups, ids, xml_xyz
from survey import Image, ImageDraw, load, raster, native, np
from verify import jacobians
from layout import normals
from trimesh.triangles import closest_point
import xml.etree.ElementTree as ET


def face_distance(points,triangles):
    a=np.tile(points,(len(triangles),1))
    b=np.repeat(triangles,len(points),axis=0)
    d=np.linalg.norm(a-closest_point(b,a),axis=1)
    return d.reshape(len(triangles),len(points)).min(0).max()


def measure_arc(data,parts,w):
    join_gaps=[]
    for e in data["curved_shoulder"]:
        ps=np.array([w[k] for k in e["ids"]]).reshape(2,5,8,3)
        for segment in ps:
            for lower,upper in zip(segment,segment[1:]):
                join_gaps.append(face_distance(lower[[0,1,4,5]],upper[F[10:12]]))
        for a,b in zip(ps[0],ps[1]):
            join_gaps.append(face_distance(a[:4],b[F[2:4]]))
        for cell in ps[1]:
            join_gaps.append(face_distance(cell[:4],w[e["anchor"]][F[2:4]]))
        floor=w[1408] if e["side"]<0 else w[1409]
        join_gaps.append(face_distance(ps[1,0][[2,3,6,7]],floor[F[8:10]]))
        join_gaps.append(face_distance(ps[0,0][[2,3,6,7]],w[924][F[8:10]]))
    peak=float(max(join_gaps))
    assert peak<.001,(peak,join_gaps)
    return peak


def mount_contact(meta,ps,w,stock):
    return_rows=[]
    wing=Decks([w[int(k)][F[8:10]] for k,v in meta["construction"].items() if v["label"]=="Wing platform"])
    for e in meta["game_placements"]:
        i=e["id"]
        p=ps[i]
        key=p.get("id")
        src=stock[key].reshape(-1,3)
        v=(src*xml_xyz(p.find("scale")))@native.rotation(p.find("rotation")).T+xml_xyz(p.find("position"))
        y=v[:,1].min()
        low=v[abs(v[:,1]-y)<1e-5]
        if e["foundation"] is not None:
            mount=w[e["foundation"]]
            if key=="255":
                _,faces=native.mesh(ps[e["foundation"]])
                top_tri=mount[faces]
                top_tri=top_tri[top_tri[:,:,1].min(1)>y-.001]
            else:
                top_tri=mount[F[8:10]]
            deck=Decks(top_tri)
        else:
            deck=wing
        support=np.asarray(deck.y(low[:,0],low[:,2]))
        assert np.isfinite(support).all(),(key,i,low[~np.isfinite(support)])
        clearance=float(abs(support-low[:,1]).max())
        assert clearance<.001,(key,i,clearance)
        return_rows.append({"instance_id":i,"game_id":key,"foot_max_gap_m":clearance,"world_minimum":v.min(0).tolist(),
                            "world_maximum":v.max(0).tolist()})
    return return_rows


def mast_check(meta,parts,w):
    matched=[]
    records=meta["construction"]
    rods=[int(k) for k,v in records.items() if v["label"] in
          ("Mast leg","Mast horizontal frame","Mast diagonal brace","Main round mast","Round mast landing")]
    roofs=Decks([w[int(k)][F[8:10]] for k,v in records.items() if v["label"] in
              ("Connecting deckhouse","Bridge base shoulder","Upper mast trunk")])
    footing=[]
    for k in rods:
        source=np.array(records[str(k)]["axial_endpoints"])
        v=w[k]
        centers=np.array([v[:24].mean(0),v[24:].mean(0)])
        d=np.linalg.norm(source[:,None,:]-centers[None,:,:],axis=-1).min(0).max()
        assert d<.001,(k,d)
        assert parts[k].get("id")=="0"
        matched.append(float(d))
        if records[str(k)]["label"] in ("Mast leg","Main round mast"):
            ring=v[:24] if centers[0,1]<centers[1,1] else v[24:]
            inset=roofs.y(ring[:,0],ring[:,2])-ring[:,1]
            assert np.isfinite(inset).all() and inset.min()>0,(k,inset.min())
            footing.append(float(inset.min()))
    return len(rods),max(matched),min(footing)


def images(geometry,parts,stock,file):
    tris=[]
    colors=[]
    for k,p in parts.items():
        if k in geometry:
            w=geometry[k]
            _,faces=native.mesh(p)
            t=w[faces]
        else:
            t=(stock[p.get("id")]*xml_xyz(p.find("scale")))@native.rotation(p.find("rotation")).T+xml_xyz(p.find("position"))
        c=p.find("color").get("hex")
        rgb=[int(c[a:a+2],16) for a in [0,2,4]]
        tris.append(t)
        colors.append(np.tile(rgb,(len(t),1)))
    tris=np.concatenate(tris)
    colors=np.concatenate(colors)
    views=[
        ("Alaska V3 / full profile",[1,.16,.16],[0,19,0],[111,34],6),
        ("Superstructure / fore quarter",[1,.42,.70],[0,27,-6],[41,29],10),
        ("Superstructure / aft quarter",[1,.42,-.70],[0,26,-5],[41,29],10),
        ("Bow / curved bulwark and Mark 71",[1,.50,.52],[0,9.5,70],[31,16],13),
        ("Forward deck / launcher positions",[.27,.94,.1],[0,12,44],[31,16],13),
    ]
    canvas=Image.new("RGB",(1640,1510),"#18202b")
    dr=ImageDraw.Draw(canvas)
    y=0
    for j,(caption,eye,center,half,pp) in enumerate(views):
        img,_=raster(tris,colors,eye,center,half,pp)
        x=(j-1)%2*820 if j else 0
        dr.text((x+9,y+4),caption,fill="white")
        canvas.paste(img,(x,y+22))
        if j in (0,2,4):
            y+=img.height+22
    canvas.crop((0,0,1640,y)).save(file)


def check():
    _,old=load(INPUT)
    tree,parts=load(MODEL)
    meta=json.loads((D/"Build.json").read_text(encoding="utf-8"))
    assert sha256(MODEL.read_bytes()).hexdigest()==meta["checksum"]
    assert set(old).issubset(parts) and set(parts)-set(old)==set(meta["added"])
    for i in set(old)-set(meta["modified"]):
        assert ET.tostring(parts[i])==ET.tostring(old[i])
    for child in old[0]:
        if child.tag!="position":
            assert child.attrib==parts[0].find(child.tag).attrib
    arrays={i:native.mesh(p)[0] for i,p in parts.items() if p.get("id") in ("0","701")}
    cells=np.array([v for i,v in arrays.items() if parts[i].get("id")=="701"])
    abc=np.array([normals(v[F[:2]])[:,2].min() for v in cells])
    forward=cells[:,:4,2].mean(1)-cells[:,4:,2].mean(1)
    assert forward.min()>0 and abc.min()>0
    j=jacobians(cells)
    assert j.min()>0
    arc_gap=measure_arc(meta,parts,arrays)
    tube_count,end_error,root_depth=mast_check(meta,parts,arrays)
    catalog=np.load(D/"weapon_preview.npz")
    footprints=mount_contact(meta,parts,arrays,catalog)
    groupmap=groups(tree.find("ship"))
    for group in groupmap.values():
        m=set(ids(group))
        assert int(group.get("primary")) in m and m.issubset(parts)
    images(arrays,parts,catalog,D/"Preview.png")
    d=dict(model_sha256=meta["checksum"],part_count=len(parts),
           types=Counter(p.get("id") for p in parts.values()),unchanged_base_parts=len(old)-len(meta["modified"]),
           source=meta["object_ref"],abc_minimum_forward_delta_m=float(forward.min()),
           abc_normal_z_minimum=float(abc.min()),minimum_701_sampled_jacobian=float(j.min()),
           arc_maximum_decoded_join_m=arc_gap,mast_round_members=tube_count,
           mast_member_endpoint_max_error_m=end_error,mast_minimum_foot_inset_m=root_depth,
           weapon_mount_checks=footprints,
           game_load="Not checked")
    (D/"Verification.json").write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps(d,indent=2,ensure_ascii=False))


if __name__=="__main__":
    check()
