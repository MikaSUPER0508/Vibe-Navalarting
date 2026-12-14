from collections import Counter
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
V3=D.parent/"alaska_v3"
sys.path.insert(0,str(V3))
from survey import geometry, load, native, np
from sculpt import Assembly, Decks, F, UPPER, groups, hull, ids, shape, write_xyz, xml_xyz

INPUT=D/"input.na"
MODEL=D/"Alaska_Hull_V3.1.na"
ATTACHMENT=D/"Reference.png"
if not ATTACHMENT.exists():
    ATTACHMENT=Path.home()/"AppData/Local/Temp/codex-clipboard-9e97e7d9-f2d2-438d-a739-fb9be6e4577b.png"


def deck_field(tree,parts):
    group=groups(tree.find("ship"))
    faces=[native.mesh(parts[i])[0][F[8:10]]
           for title in ("Main deck","Raised deck","Flight deck") for i in ids(group[title])]
    return Decks(faces)


def make_bank(p,mesh,deck,x,z,side):
    p=deepcopy(p)
    local=np.unique(mesh.reshape(-1,3),axis=0)
    foot=local[local[:,1]<local[:,1].min()+1e-4]
    yaw=270 if side>0 else 90
    slope=float(deck.y(x,z+.92)-deck.y(x,z-.92))/1.84
    tilt=np.degrees(np.arctan(slope))
    # Local Z is transverse in both banks. Its tilt makes the lowest
    # support faces follow the shear of the real raised deck.
    angles=[0,yaw,side*tilt]
    write_xyz(p.find("rotation"),angles)
    r=native.rotation(p.find("rotation"))
    foot=(foot*xml_xyz(p.find("scale")))@r.T
    center=(foot.max(0)+foot.min(0))*.5
    px,pz=x-center[0],z-center[2]
    yy=deck.y(foot[:,0]+px,foot[:,2]+pz)
    assert np.all(np.isfinite(yy))
    delta=yy-foot[:,1]
    py=float(delta.min()-.001)
    write_xyz(p.find("position"),[px,py,pz])
    return p,{"target_center_xz":[x,z],"rotation":angles,
              "foot_inset_m":[float(delta.min()-py),float(delta.max()-py)]}


def adjustable_block(A,center,angle,length,width,height,upper_curve,paint,label,decorative=False):
    i=A.allocate()
    p=native._base(i,0,paint,0,5,not decorative)
    ET.SubElement(p,"data",**{k:native.fmt(v,7) for k,v in {
        "length":length,"height":height,"frontWidth":width,"backWidth":width,
        "frontSpread":0,"backSpread":0,"upCurve":upper_curve,"downCurve":0,
        "heightScale":1,"heightOffset":0,
    }.items()})
    A.parts[i]=native._finish(p,center,[angle%360,0,0],paint,0,5,7)
    A.new[i]={"label":label,"group":UPPER}
    return i


def launcher_box(A,deck,side,base_id):
    x=8.88*side
    z_lo,z_hi=20.69,28.04
    w_base=2.08
    wl,wr=x-w_base/2,x+w_base/2
    y_lo=float(deck.y(x,z_lo))
    y_hi=float(deck.y(x,z_hi))
    z_samples=np.linspace(z_lo,z_hi,33)
    shear=(y_hi-y_lo)/(z_hi-z_lo)
    flat_error=float(np.max(abs(deck.y(x,z_samples)-y_lo-shear*(z_samples-z_lo))))
    assert flat_error<.006,flat_error
    plinth=.16
    rails=[(shape([wl,wr],y-.009,z),shape([wl,wr],y+plinth,z)) for y,z in (
        (y_lo,z_lo),(y_hi,z_hi))]
    A.raw(hull(*rails[0],*rails[1]),"Launcher box plinth",UPPER,color="697376",reuse=base_id)
    A.parts[base_id].find("color").set("hex","697376")
    angle=-np.degrees(np.arctan(shear))
    r=native.rotation(ET.Element("rotation",x=str(angle),y="0",z="0"))
    y_mid=(y_lo+y_hi)/2+plinth
    z_mid=(z_lo+z_hi)/2
    body_h=2.13
    origin=np.array([x,y_mid,z_mid])
    transform=lambda p:np.asarray(p)@r.T+origin
    core=adjustable_block(A,transform([0,body_h/2,0]),angle,7.12,1.90,body_h,.19,
                          "7B898B","Launcher box enclosure")
    lids=[]
    for z in [-2.57,-.86,.855,2.57]:
        lid=adjustable_block(A,transform([0,body_h+.017,z]),angle,.73,.70,.070,0,
                             "849294","Launcher box cover",decorative=True)
        lids.append(lid)
    return {"side":side,"centerline_world_z_m":[z_lo,z_hi],
            "plinth":base_id,"enclosure":core,"covers":lids,"pieces":2+len(lids),
            "shear_error_m":flat_error}


def build():
    tree,parts=load(INPUT)
    ship=tree.find("ship")
    A=Assembly(parts)
    deck=deck_field(tree,parts)
    src,model,t,_=geometry()
    comps=src[2].components()
    stocks=np.load(V3/"weapon_preview.npz")["249"]
    current={i:p for i,p in parts.items() if p.get("id")=="249"}
    assert len(current)==2
    prior_meta=json.loads((V3/"Build.json").read_text(encoding="utf-8"))
    old_bases={item["id"]:item["foundation"] for item in prior_meta["game_placements"] if item["part"]==249}
    assert all(i in old_bases and old_bases[i] in parts for i in current)
    banks=[]
    boxes=[]
    for old_id,p in current.items():
        side=1 if xml_xyz(p.find("position"))[0]>0 else -1
        for j,k in enumerate((87,86) if side>0 else (89,88)):
            q=t[comps[k]].reshape(-1,3)
            landing=q[q[:,1]<q[:,1].min()+.02]
            x,z=(landing.min(0)+landing.max(0))[[0,2]]/2
            equipment,e=make_bank(p,stocks,deck,x,z,side)
            i=old_id if j==0 else A.allocate()
            equipment.set("instanceId",str(i))
            A.parts[i]=equipment
            A.new[i]={"label":"Harpoon rack","group":None}
            banks.append({"instance_id":i,"part":249,"source_component":k,**e})
        boxes.append(launcher_box(A,deck,side,old_bases[old_id]))

    revised={**parts,**A.parts}
    assert len(revised)<=1500
    group=groups(ship)[UPPER]
    new=[i for i,entry in A.new.items() if entry["group"]==UPPER and i not in parts]
    group.set("ids",",".join(map(str,ids(group)+new)))
    for p in list(ship.findall("part")):
        ship.remove(p)
    for j,p in enumerate(revised.values()):
        ship.insert(j,p)
    ship.set("description","Alaska | 68.81x OBJ | V3.1 launcher layout")
    ET.indent(tree)
    tree.write(MODEL,encoding="utf-8",xml_declaration=True)
    meta={"input_sha256":sha256(INPUT.read_bytes()).hexdigest(),"model_sha256":sha256(MODEL.read_bytes()).hexdigest(),
          "count":len(revised),"type_counts":Counter(p.get("id") for p in revised.values()),
          "source_mesh":src[2].name,"source_obj_sha256":model["obj_sha256"],
          "image_sha256":sha256(ATTACHMENT.read_bytes()).hexdigest(),
          "photo_file":str(ATTACHMENT),"modified":[i for i in A.parts if i in parts],
          "added":[i for i in A.parts if i not in parts],"rack_positions":banks,"launcher_boxes":boxes}
    (D/"Build.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(meta,ensure_ascii=False,indent=2))


if __name__=="__main__":
    build()
