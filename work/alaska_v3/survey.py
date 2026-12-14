from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
BASE=D.parent/"alaska_hull"
sys.path.insert(0,str(BASE if BASE.exists() else D))
from build import cut,native,np
from source import read_source
from study import Image,ImageDraw,raster

INPUT=D/"input.na"


def load(file):
    tree=ET.parse(file)
    return tree,{int(p.get("instanceId")):p for p in tree.findall("ship/part")}


def geometry():
    objs,metadata=read_source()
    main=objs[2]
    face=main.vertices[main.faces]
    c0=np.sort(main.components()[0])
    return objs,metadata,face,c0


def survey():
    objs,meta,t,ids=geometry()
    tree,parts=load(INPUT)
    print("Snapshot",sha256(INPUT.read_bytes()).hexdigest(),Counter(p.get('id') for p in parts.values()))
    print("groups",[(g.get("name"),len(g.get("ids").split(","))) for g in tree.findall("ship/partGroups/group")])
    for i in [1370,1371,1389,1390,1408,1409]:
        p=parts.get(i)
        if p is not None:
            print("wall",i,native.mesh(p)[0].round(4).tolist())
    print("source bow ends")
    mask=(t[:,:,2].max(1)<=70.)&(t[:,:,2].max(1)>65.4)&(t[:,:,2].min(1)>63.8)&(t[:,:,1].max(1)>9.5)
    for i in ids[mask[ids]]:
        print(i,t[i].round(4).tolist())
    print("Turret foundation")
    for i in [20,43,44,45,46]:
        j=main=objs[2]
        c=j.components()[i]
        points=np.unique(j.vertices[j.faces[c]].reshape(-1,3),axis=0)
        print(i,len(c),points.min(0).round(4),points.max(0).round(4))
        for y in np.unique(points[:,1]):
            a=points[np.isclose(points[:,1],y,atol=1e-5)]
            print(round(y,4),len(a),a[:,[0,2]].min(0).round(3),a[:,[0,2]].max(0).round(3))
    print("OBJ turret",objs[36].vertices.min(0).round(4),objs[36].vertices.max(0).round(4))
    a=objs[36].vertices
    print("lowest turret vertex rings",Counter(np.round(np.unique(a,axis=0)[:,1],3)).most_common(12))
    g=objs[5]
    for k in (4,8,9,12,13,14,15,17,18,19,22,30,31):
        a=g.vertices[g.faces[g.components()[k]]]
        q=np.unique(a.reshape(-1,3),axis=0).round(3)
        print("deck",k,len(a),q.min(0),q.max(0),q[np.lexsort((q[:,0],q[:,2]))].tolist())

    # Use the source architecture together with the current hull.
    meshes=np.array([native.mesh(p)[0] for p in parts.values() if p.get("id")=="701"])
    hull=meshes[:,native.F].reshape(-1,3,3)
    color=np.tile([90,99,107],(len(hull),1))
    ts=np.concatenate([hull,t[ids],g.vertices[g.faces],objs[41].vertices[objs[41].faces]])
    co=np.concatenate([color,np.tile([160,177,189],(len(ids),1)),
                       np.tile([104,134,150],(len(g.faces),1)),
                       np.tile([133,176,183],(len(objs[41].faces),1))])
    views=[
        ("Source architecture (profile)",[1,0,0],[0,15,-4],[59,21],9),
        ("Source architecture (plan)",[0,1,0],[0,0,-4],[59,14],9),
        ("Source architecture (forward)",[.8,.42,.70],[0,15,-2],[46,22],10),
        ("Source architecture (aft)",[.8,.43,-.65],[0,15,-3],[47,22],10)]
    output=Image.new("RGB",(1062,1560),"#18202b")
    draw=ImageDraw.Draw(output)
    row=0
    for title,eye,center,half,pixel in views:
        im,_=raster(ts,co,eye,center,half,pixel)
        draw.text((10,row+5),title,fill="white")
        output.paste(im,(0,row+23))
        row+=im.height+23
    output.crop((0,0,1062,row)).save(D/"source.png")


if __name__=="__main__":
    survey()
