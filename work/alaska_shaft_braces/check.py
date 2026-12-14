from collections import Counter
from hashlib import sha256
import json
import xml.etree.ElementTree as ET

from revise import D,F,INPUT,MODEL,LIMIT,BELOW,BULWARK,DECK,face_data,load,native,np
from verify import jacobians
from layout import normals,unit
from study import Image,ImageDraw,raster
from sculpt import Decks,groups,ids,xml_xyz


def samples(vertices,face):
    weights=np.array([(a/4,b/4,1-(a+b)/4) for a in range(5) for b in range(5-a)])
    return (weights@vertices[face]).reshape(-1,3)


def closest(a,b):
    return np.linalg.norm(a[:,None]-b[None,:],axis=2)


def verify_braces(rows,halves,deck,geometry):
    roots=[]
    feet=[]
    front=[]
    exact=[]
    for row in rows:
        v,f=geometry[row["instance_id"]]
        side=row["side"]
        requested=np.array([q[key] for q in row["heel_head"] for key in ("wall_low","wall_high")])
        dm=closest(requested,v)
        choice=set(dm.argmin(1))
        faces=np.array([s for s in f if set(s).issubset(choice)])
        assert len(faces)==2
        exact.append(float(dm.min(1).max()))
        hit_dirs=np.array([float(side),0,0])
        for x,y,z in samples(v,faces):
            p=native.ray_hits(np.array([0,y,z]),hit_dirs,halves[side])
            assert len(p)>=2
            roots.append([abs(x)-p[0],p[-1]-abs(x)])
        points=samples(v,f[10:12])
        floor=deck.y(points[:,0],points[:,2])
        assert np.isfinite(floor).all()
        feet.extend(floor-points[:,1])
        front.append(row["station_z"])
    r=np.array(roots)
    assert min(feet)>.008 and max(feet)<.018,(min(feet),max(feet))
    assert r.min()>-.001,r.min()
    assert max(exact)<.001
    return dict(counts=Counter("Port" if row["side"]<0 else "Starboard" for row in rows),
                station_z_m=front[:15],floor_inset_m=[float(min(feet)),float(max(feet))],
                wall_inset_min_m=float(r[:,0].min()),wall_outer_clearance_min_m=float(r[:,1].min()),
                XML_vertex_error_m=max(exact))


def verify_shaft(rows,geometry,hull):
    result=[]
    for row in rows:
        rings=[]
        for i in row["ids"]:
            v,f=geometry[i]
            assert native.volume(v,f)>0
            rings.append(sorted((v[:24],v[24:]),key=lambda w:w[:,2].mean()))
        peak=0.
        for a,b in zip(rings,rings[1:]):
            d=closest(a[1],b[0])
            peak=max(peak,float(d.min(0).max()),float(d.min(1).max()))
        end=rings[-1][1]
        inset=hull.width(end[:,1],end[:,2])-abs(end[:,0])
        assert peak<.001 and inset.min()>.06
        result.append(dict(side=row["side"],count=len(rings),max_shared_end_gap_m=peak,
                           final_end_minimum_hull_inset_m=float(inset.min()),
                           shaft_extents_z_m=[float(rings[0][0][:,2].min()),float(end[:,2].max())],
                           root_extension_m=row["extension_to_hull_along_z_m"]))
    return result


def verify_deck_markings(doc,tree,old,current,meshes):
    m=doc["deck_detail"]
    gs=groups(tree.find("ship"))
    roof=Decks([meshes[i][0][F[8:10]] for k in ("Main deck","Flight deck","Raised deck") for i in ids(gs[k])])
    inset=[]
    relief=[]
    for i in m["ids"]:
        p=current[i]
        v,f=meshes[i]
        assert p.get("ignorePhysics")=="true" and native.volume(v,f)>0
        bot,top=samples(v,f[10:12]),samples(v,f[8:10])
        inset.extend(roof.y(bot[:,0],bot[:,2])-bot[:,1])
        relief.extend(top[:,1]-roof.y(top[:,0],top[:,2]))
    a,b=np.array(inset),np.array(relief)
    assert np.isfinite(a).all() and np.isfinite(b).all()
    assert a.min()>0 and b.min()>.006,(a.min(),b.min())
    feet=[]
    for i in m["fittings"]:
        v,_=meshes[i]
        lower=v[:24] if v[:24,1].mean()<v[24:,1].mean() else v[24:]
        yy=roof.y(lower[:,0],lower[:,2])-lower[:,1]
        assert np.isfinite(yy).all() and yy.min()>0
        feet.append(float(yy.min()))
    return dict(paint_parts=m["parts"],paint_bed_inset_m=[float(a.min()),float(a.max())],
                paint_surface_relief_m=[float(b.min()),float(b.max())],
                fittings=len(feet),fitting_foot_min_inset_m=min(feet),
                rings_xz_radius_m=m["marked_circles"])


def preview(ps,ww):
    stock=np.load(D.parent/"alaska_faces/stock.npz")
    tt=[]
    colors=[]
    omit=[]
    for i,p in ps.items():
        if i in ww:
            v,f=ww[i]
            t=v[f]
        elif p.get("id") in stock:
            t=stock[p.get("id")]*xml_xyz(p.find("scale"))
            t=t@native.rotation(p.find("rotation")).T+xml_xyz(p.find("position"))
        else:
            omit.append([i,p.get("id")])
            continue
        hx=p.find("color").get("hex")
        colors.append(np.tile([int(hx[x:x+2],16) for x in (0,2,4)],(len(t),1)))
        tt.append(t)
    tri,palette=np.concatenate(tt),np.concatenate(colors)
    sheet=Image.new("RGB",(1320,1580),"#18202b")
    dr=ImageDraw.Draw(sheet)
    y=0
    for name,eye,center,half,px in [
        ("Foredeck / 15 reinforcement plates per side",[.75,.73,.44],[0,10.4,86],[24,10],27),
        ("Foredeck / deck plan",[0,1,0],[0,0,86],[24,10],27),
        ("Stern / propeller shafts and sleeves",[.8,-.61,-.47],[0,-2.9,-82.2],[27.5,9],24),
    ]:
        points=tri-center
        view=unit(np.array(eye))
        right=unit(np.cross([0,1,0],view)) if abs(view[1])<.999 else np.array([0,0,-1.])
        up=np.cross(view,right)
        a,b=points@right,points@up
        ok=(a.min(1)<half[0])&(a.max(1)>-half[0])&(b.min(1)<half[1])&(b.max(1)>-half[1])
        img,_=raster(tri[ok],palette[ok],eye,center,half,px)
        dr.text((10,y+4),name,fill="white")
        sheet.paste(img,(0,y+22))
        y+=img.height+22
    sheet.crop((0,0,1320,y)).save(D/"Preview.png")
    layout=Image.new("RGB",(1320,743),"#18202b")
    pen=ImageDraw.Draw(layout)
    for name,center,half,scale,x,y in [
        ("Flight deck", [0,0,-48], [15,12],22,0,0),
        ("Foredeck work markings", [0,0,47], [16.5,12],20,660,0),
        ("Aft deck markings", [0,0,-93], [16.5,10.5],20,0,552),
    ]:
        p=tri-center
        ok=(p[:,:,0].min(1)<half[1])&(p[:,:,0].max(1)>-half[1])&(p[:,:,2].min(1)<half[0])&(p[:,:,2].max(1)>-half[0])
        img,_=raster(tri[ok],palette[ok],[0,1,0],center,half,scale)
        if y==552:
            y=0
            # Place the shorter aft view beneath the two primary views.
            ext=Image.new("RGB",(1320,1010),"#18202b")
            ext.paste(layout,(0,0))
            layout=ext
            pen=ImageDraw.Draw(layout)
            x,y=330,553
        pen.text((x+10,y+4),name,fill="white")
        layout.paste(img,(x,y+22))
    layout.save(D/"Paint_Preview.png")
    return omit


def check():
    t,old=load(INPUT)
    candidate,ps=load(MODEL)
    doc=json.loads((D/"Build.json").read_text("utf-8"))
    assert sha256(MODEL.read_bytes()).hexdigest()==doc["model_sha256"]
    assert len(ps)==doc["parts"]<=LIMIT
    assert set(ps)-set(old)==set(doc["added"])
    assert all(ET.tostring(ps[i])==ET.tostring(p) for i,p in old.items())
    before=groups(t.find("ship"))
    after=groups(candidate.find("ship"))
    assert list(before)==list(after)
    group_additions={
        BELOW:[i for shaft in doc["shafts"] for i in shaft["ids"]],
        BULWARK:[row["instance_id"] for row in doc["braces"]],
        DECK:doc["deck_detail"]["ids"]+doc["deck_detail"]["fittings"],
    }
    for name,group in before.items():
        expected=group.attrib.copy()
        expected["ids"]=",".join(map(str,ids(group)+group_additions.get(name,[])))
        assert after[name].attrib==expected,name
    w={i:native.mesh(p) for i,p in ps.items() if p.get("id") in {"0","701"}}
    v=np.array([x for i,(x,f) in w.items() if ps[i].get("id")=="701"])
    front=v[:,:4,2].mean(1)-v[:,4:,2].mean(1)
    assert front.min()>0
    assert normals(v[:,F[:2]].reshape(-1,3,3))[:,2].min()>0
    new=np.array([w[row["instance_id"]][0] for row in doc["braces"]])
    assert jacobians(new).min()>0
    halves,deck,hull=face_data(t,old)
    braces=verify_braces(doc["braces"],halves,deck,w)
    assert braces["counts"]=={"Port":15,"Starboard":15}
    shafts=verify_shaft(doc["shafts"],w,hull)
    paint=verify_deck_markings(doc,t,old,ps,w)
    omitted=preview(ps,w)
    d=dict(sha256=doc["model_sha256"],parts=len(ps),unchanged_input_parts=len(old),
           preserved_groups=len(before),group_additions={k:len(v) for k,v in group_additions.items()},
           abc_minimum_z_delta_m=float(front.min()),braces=braces,shafts=shafts,deck=paint,
           preview_omitted_ids=omitted,game_load="Not checked")
    (D/"Verification.json").write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(d,indent=2))


if __name__=="__main__":
    check()
