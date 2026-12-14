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
from survey import geometry,load,native,np
from sculpt import Assembly, Decks, F, UPPER, groups, ids, shape, write_xyz, xml_xyz
from fit_radar import thin_radar
from detail import add_upper_details

INPUT=D/"input.na"
RADAR_INPUT=D/"radar_samples.na"
MODEL=D/"Alaska_Hull_V3.2.na"
CAP=2000


def deck_field(tree,parts):
    gb=groups(tree.find("ship"))
    deck_ids=[i for k in ("Main deck","Flight deck","Raised deck") for i in ids(gb[k])]
    return Decks([native.mesh(parts[i])[0][F[8:10]] for i in deck_ids])


def model_base(obj39):
    # The named Mk143 base object measures the seating footprint only.
    # All detailed upper architecture is taken from object 2.
    for ix in obj39.components():
        p=np.unique(obj39.vertices[obj39.faces[ix]].reshape(-1,3),axis=0)
        if p[:,0].max()<0 and np.ptp(p[:,2])>8:
            low=p[p[:,1]<=p[:,1].min()+.282]
            rz=np.unique(low[:,2])
            assert len(rz)==5
            return np.array([[z,low[low[:,2]==z,0].min(),low[low[:,2]==z,0].max()] for z in rz])
    raise ValueError("OBJ port-box base footprint missing")


def launcher(A,tree,old,obj39):
    box_id=next(i for i,p in old.items() if p.get("isCustomPart")=="true"
                and p.get("partName")=="导弹发射箱1")
    children={i:p for i,p in old.items() if p.get("customPartId")==str(box_id)}
    assert len(children)==53
    z,x0,x1=model_base(obj39).T
    dz=((z[0]+z[-1])/2)
    dx=((x0[1]+x1[1])/2)
    existing=native.mesh(old[1681])[0]
    footprint_basis=(existing.min(0)+existing.max(0))*.5
    feet=sorted(i for i,q in children.items()
                if q.get("id")=="0" and native.mesh(q)[0][:,1].min()<7.70)
    started=np.array([native.mesh(children[i])[0].min(0)[1] for i in feet])
    assert len(feet)==6 and np.ptp(started)<.00001
    deck=deck_field(tree,old)
    stations=sorted(set(z).union(p for p in np.unique(deck.tri[:,:,2].round(5)) if z[0]<p<z[-1]))
    yz=np.array([deck.y(dx,w) for w in stations])
    datum=float(yz.max())+.008
    d=np.array([dx-footprint_basis[0],datum-started.mean(),dz-footprint_basis[2]])
    for i,p in children.items():
        q=deepcopy(p)
        newpos=xml_xyz(p.find("position"))+d
        write_xyz(q.find("position"),newpos)
        if i in feet:
            # The stock feet flare to 2.6 m. Fit the same foot to the
            # source footprint with vertical sides at the support plane.
            ranges=np.interp(newpos[2]+np.array([-.1,.1]),z,x1)-np.interp(newpos[2]+np.array([-.1,.1]),z,x0)
            width=float(ranges.min())-.009
            for field in ("frontWidth","backWidth"):
                q.find("data").set(field,native.fmt(width,7))
            write_xyz(q.find("rotation"),[270,180,0])
        A.parts[i]=q
        A.new[i]={"label":"Position existing launcher assembly","group":None}
    p=deepcopy(old[box_id])
    write_xyz(p.find("position"),xml_xyz(p.find("position"))+d)
    # The yaw counter-rotates the authored custom-part file. Keep that
    # reference-axis conversion and zero the unused pitch/roll.
    write_xyz(p.find("rotation"),[0,float(p.find("rotation").get("y")),0])
    A.parts[box_id]=p
    A.new[box_id]={"label":"Position existing launcher instance","group":None}

    rails=[]
    for j,yy in zip(stations,yz):
        span=[float(np.interp(j,z,x0)),float(np.interp(j,z,x1))]
        rails.append((shape(span,yy-.001,z=j),shape(span,datum,z=j)))
    shims=[A.pairs(a,b,"Deck-matched launcher plinth",color="6F6F6F") for a,b in zip(rails,rails[1:])]
    return dict(instance=box_id,members=list(children),base_feet=feet,deck_plinth=shims,
                translate_xyz_m=d.tolist(),base_model_object=obj39.name,
                footprint_xz=[[dx,float(z[0])],[dx,float(z[-1])]],
                base_reference_span=round(float(x1[1]-x0[1]),6),horizontal_y_m=datum,
                base_model_controls= model_base(obj39).tolist())


def radar(A,old,stock):
    volumes=[native.mesh(old[i])[0][F] for i in range(1485,1496)]
    marks=[i for i,p in old.items() if p.find("color") is not None and p.find("color").get("hex")=="FF0000"]
    assert set(marks)=={1486,1487}
    for i in marks:
        p=deepcopy(old[i])
        p.find("color").set("hex",old[1485].find("color").get("hex"))
        A.parts[i]=p
        A.new[i]={"label":"Radar-bearing bridge exterior","group":None}
    result=[]
    for side in (-1,1):
        key="306"
        r=thin_radar(old[1487],volumes,stock[key],side)
        i=A.allocate()
        q=ET.Element("part",id=key,instanceId=str(i))
        for tag,values in (("position",r["position"]),("rotation",r["angles"]),("scale",[r["scale"]]*3)):
            write_xyz(ET.SubElement(q,tag),values)
        ET.SubElement(q,"color",hex="6F7275")
        ET.SubElement(q,"armor",value="50")
        A.parts[i]=q
        A.new[i]={"label":"AN/SPY-1 side panel","group":UPPER}
        result.append({"instance_id":i,"type":key,"side":side,**r})
    return result


def other_radars(A,seats,stock):
    shape279=stock["279"].reshape(-1,3)
    local_low=float(shape279[:,1].min())
    installed=[]
    for base,top,z in seats:
        i=A.allocate()
        p=ET.Element("part",id="279",instanceId=str(i))
        fields=(("position",[0,top-local_low-.001,z]),("rotation",[0,0 if z>0 else 180,0]),("scale",[1,1,1]))
        for name,v in fields:
            write_xyz(ET.SubElement(p,name),v)
        ET.SubElement(p,"color",hex="6F7275")
        ET.SubElement(p,"armor",value="50")
        A.parts[i]=p
        A.new[i]={"label":"AN/SPG-62 director","group":UPPER}
        installed.append({"instance_id":i,"base":base,"z":z,"seating_y":top})
    return installed


def build():
    tree,old=load(INPUT)
    ship=tree.find("ship")
    A=Assembly(old)
    objs,source,t,_=geometry()
    stock=np.load(D/"stock.npz")
    box=launcher(A,tree,old,objs[39])
    radar_info=radar(A,old,stock)
    seats=add_upper_details(A,objs[2],t)
    radar279=other_radars(A,seats,stock)
    all_parts={**old,**A.parts}
    assert len(all_parts)<=CAP
    m=groups(ship)[UPPER]
    extra=[i for i,r in A.new.items() if r["group"]==UPPER and i not in old]
    m.set("ids",",".join(map(str,ids(m)+extra)))
    for p in list(ship.findall("part")):
        ship.remove(p)
    for j,p in enumerate(all_parts.values()):
        ship.insert(j,p)
    ship.set("description","Alaska | 68.81x OBJ | V3.2 deck fittings and superstructure")
    ET.indent(tree)
    tree.write(MODEL,encoding="utf-8",xml_declaration=True)
    counts=Counter(r["label"] for i,r in A.new.items() if i not in old)
    doc=dict(input_sha256=sha256(INPUT.read_bytes()).hexdigest(),
             radar_samples_sha256=sha256(RADAR_INPUT.read_bytes()).hexdigest(),
             model_sha256=sha256(MODEL.read_bytes()).hexdigest(),obj_source=source,
             architecture_source=objs[2].name,parts=len(all_parts),parts_cap=CAP,
             added=list(extra),modified=[i for i in A.parts if i in old],counts=counts,
             placement=box,radar=radar_info,radar279=radar279,construction=A.new)
    (D/"Build.json").write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Total",len(all_parts),"new",len(extra),counts)
    print("Launcher",box,"\nRadar",radar_info)


if __name__=="__main__":
    build()
