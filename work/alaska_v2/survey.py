from collections import Counter
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

D = Path(__file__).resolve().parent
V1 = D.parent / "alaska_hull"
sys.path.insert(0, str(V1))
from build import native, np

INPUT = D / "input.na"


def get_parts(path):
    tree = ET.parse(path)
    return tree, {int(p.get("instanceId")):p for p in tree.findall("ship/part")}


def world_by_id(parts):
    return {i:native.mesh(p)[0] for i,p in parts.items()}


if __name__ == "__main__":
    _, marked = get_parts(INPUT)
    _, original = get_parts(V1 / "Alaska_Hull_68.81x.na")
    baseline = world_by_id(original)
    current = world_by_id(marked)
    print("Largest geometry delta", max(np.linalg.norm(current[i]-baseline[i],axis=1).max() for i in marked))
    print("Changes per element", Counter(k.tag for i,p in marked.items() for k in p
                                         if k.attrib!=original[i].find(k.tag).attrib))
    for color in ("FFFF00","0000FF","000000","00FF00"):
        ids = [i for i,p in marked.items() if p.find("color").get("hex")==color]
        grid_map = {}
        for i in ids:
            column, row=divmod(i-1,21)
            grid_map.setdefault(column,[]).append(row)
        print(color, len(ids), "ids", ids)
        for col,rows in grid_map.items():
            w = np.concatenate([current[21*col+r+1] for r in rows])
            print(col,rows,np.round(w.min(0),4),np.round(w.max(0),4))
