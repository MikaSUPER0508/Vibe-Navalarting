from collections import Counter
from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
LIVE=Path.home()/"AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
DELIVERY=HERE.parents[1]/"OUTPUT"
CUSTOM_DIR=LIVE.parent/"CustomParts"


def parts(path):
    doc=ET.parse(path)
    return doc,{int(p.get("instanceId")):p for p in doc.findall("ship/part")}


if __name__=="__main__":
    for name in ("Alaska_Hull_V3.1.na","Alaska_Hull_V3.na"):
        current=LIVE/name
        t,ps=parts(current)
        _,old=parts(DELIVERY/name)
        print(name,len(ps),sha256(current.read_bytes()).hexdigest(),Counter(p.get("id") for p in ps.values()))
        print("Colors",Counter(p.find("color").get("hex") for p in ps.values() if p.find("color") is not None).most_common(32))
        print("Removed",sorted(set(old)-set(ps)),"Added",sorted(set(ps)-set(old)))
        for i,p in ps.items():
            c=p.find("color")
            col="" if c is None else c.get("hex")
            if i not in old or col.upper().startswith("FF0000") or p.get("isCustomPart") or p.get("id") in {"278","282"}:
                print(i,p.attrib,col,[(t.tag,t.attrib) for t in p if t.tag!="vertexData"])
        print("groups",[(g.get("name"),len(g.get("ids").split(","))) for g in t.findall("ship/partGroups/group")])
