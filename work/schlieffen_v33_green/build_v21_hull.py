import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "schlieffen_v33"))
from check_inputs import ng

MARKED = HERE / "marked_input.na"
PREVIOUS = HERE.parent / "schlieffen_v33_refit"
REFERENCE = next((Path.home() / "AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves").glob("Schlieffen-V21*"))
ORIGINAL_ROWS = [1237,1247,1257,1267,1275,1283,1291,1301,1311,1321,1329,1339,1349]
SUPPORT = [11911,11912,11913,11914,11921,11922,11923,11924,11925,11926]


def load(path):
    tree = ET.parse(path)
    return tree, {int(p.get("instanceId")):p for p in tree.findall("./ship/part")}


def upper_point(part, z, y=None):
    verts, _ = ng.mesh(part)
    y = verts[:,1].max() if y is None else y
    side = verts[(verts[:,0]>0)&np.isclose(verts[:,2],z,atol=1e-4,rtol=0)&
                np.isclose(verts[:,1],y,atol=1e-5,rtol=0)]
    assert len(side)==1,(part.get("instanceId"),z,y)
    p = side[0].copy()
    p[2] = z
    return p


def pair(p):
    return [p*np.array([-1,1,1]),p]


def plate(a0,a1,b0,b1):
    return np.asarray(pair(b0)+pair(b1)+pair(a0)+pair(a1))


def cross_rows(old, ref):
    # Restore the authenticated V21 full-width lower strakes in their
    # original sequence, so the kept adjacent tiers remain aligned.
    layout=[(f"V21 #{i}",ng.mesh(ref[i])[0],16) for i in ORIGINAL_ROWS]
    foot = np.round(upper_point(old[11911],87.06),7)
    anchor = np.round(upper_point(old[270039],87.06,5.5),7)
    mid = (foot+anchor)/2
    last = ng.mesh(ref[1349])[0]
    a0,a1=last[1],last[3]
    center=(a0+a1)/2
    layout.extend([
        ("82.46–87.06 下板",plate(a0,center,foot,mid),16),
        ("82.46–87.06 上板",plate(center,a1,mid,anchor),16),
    ])
    # V24 joined the missing lower bay against these V21 plates.
    # Match the retained foundation stations exactly at the lower edge.
    front_102_b = np.round(upper_point(ref[7459],102,5.5),7)
    mid_102 = np.round(upper_point(ref[11935],102,4.28),7)
    mid_106 = np.round(upper_point(old[1417],106,4.28),7)
    ends = sorted((float(v[2]),float(v[0])) for i in SUPPORT for v in ng.mesh(old[i])[0]
                  if v[0]>0 and abs(v[1]-3.0775)<1e-7)
    groups = []
    for point in ends:
        if groups and point[0]-groups[-1][-1][0]<0.001:
            groups[-1].append(point)
        else:
            groups.append([point])
    lower_stations=np.asarray([np.mean(group,axis=0) for group in groups])
    z = lower_stations[:,0].copy()
    for lock in (87.06,102,106):
        z[np.isclose(z,lock,rtol=0,atol=0.001)] = lock
    middle = np.array([mid,mid_102,mid_106])
    supports = np.c_[lower_stations[:,1],np.full(len(z),foot[1]),z]
    upper_supports=np.c_[np.interp(z,middle[:,2],middle[:,0]),np.interp(z,middle[:,2],middle[:,1]),z]
    for j in range(len(z)-1):
        layout.append(("既有座板共站下板",plate(supports[j],upper_supports[j],supports[j+1],upper_supports[j+1]),16))
    layout.append(("87.06–102 共棱下板",plate(mid,anchor,mid_102,front_102_b),16))
    front_104_mid=np.array([np.interp(104.55,middle[:,2],middle[:,0]),4.28,104.55])
    front_104_top=np.round(upper_point(ref[7459],104.55,5.5),7)
    front_106_top=np.round(upper_point(old[1418],106,5.5),7)
    layout.extend([
        ("102–104.55 接面上板",plate(mid_102,front_102_b,front_104_mid,front_104_top),16),
        ("104.55–106 接面上板",plate(front_104_mid,front_104_top,mid_106,front_106_top),16)
    ])
    return layout


def chine(old, ref):
    anchor = np.round(upper_point(old[270039],87.06,5.5),7)
    other = np.round(upper_point(old[270039],87.06,6.63),7)
    top = np.round(upper_point(old[270040],87.06,7.7369),7)
    lower = np.round(upper_point(ref[7459],102,5.5),7)
    center = np.round(upper_point(ref[7459],102,6.63),7)
    upper = np.round(upper_point(ref[1412],102,7.74634),7)
    # Read the author's two shared斜截面 points from the actual V21 plates,
    # then use the same corner objects in both new native parts.
    bridge = np.round(upper_point(ref[41],92.43,6.619925),6)
    crest = np.round(upper_point(ref[78],97.8,7.73985),6)
    sloping=[
        ("V21 #41 斜棱下板",plate(anchor,bridge,lower,center),16),
        ("V21 #78 斜棱上板",plate(bridge,crest,center,upper),16)
    ]
    close = anchor+(bridge-anchor)*0.00002
    inherited = [
        ("V21 #75 平直承接",plate(other,top,bridge,crest),16),
        ("V21 #76 平直收口",plate(anchor,other,close,bridge),16)
    ]
    continuity=[]
    for i in (7459,7460,1412):
        continuity.append((f"V21 #{i} 前部续板",ng.mesh(ref[i])[0],0))
    return sloping+inherited+continuity, np.asarray([anchor,bridge,crest])


def main():
    tree, old = load(MARKED)
    _, ref = load(REFERENCE)
    former = json.loads((PREVIOUS / "candidate_summary.json").read_text(encoding="utf-8"))
    previous_pieces = set(map(int,former["new"]))
    marked = {i for i,p in old.items() if p.find("color") is not None and p.find("color").get("hex")=="00FF00"}
    assert marked <= previous_pieces
    # Unmarked former returns and the fragmented inboard support were
    # generated for the last plate scheme. They overlap the restored
    # whole-width V21 plates and are included when replacing that scheme.
    shape = cross_rows(old,ref)
    upper, ridge = chine(old,ref)
    shape += upper
    ship=tree.find("ship")
    first=min(list(ship).index(old[i]) for i in previous_pieces)
    for i in previous_pieces:
        ship.remove(old[i])
    roles={}
    next_id=max(old)+1
    for offset,(name,v,armor) in enumerate(shape):
        p=ng.make_vertex_hull(next_id,v,color="6B777B",gloss=0,armor=armor,decimals=8)
        ship.insert(first+offset,p)
        roles[next_id]=name
        next_id+=1
    for group in tree.findall(".//partGroups/group"):
        ids=[int(n) for n in group.get("ids").split(",") if n]
        if not previous_pieces.intersection(ids):
            continue
        remain=[i for i in ids if i not in previous_pieces]
        if group.get("name")=="实体船壳":
            remain.extend(roles)
        if int(group.get("primary")) in previous_pieces:
            group.set("primary",str(remain[0]))
        group.set("ids",",".join(map(str,remain)))
    output=HERE/"candidate.na"
    tree.write(output,encoding="utf-8")
    details={"parts":len(old)-len(previous_pieces)+len(roles),"green":sorted(marked),
             "replaced":sorted(previous_pieces),"roles":roles,"ridge":ridge.tolist(),
             "input_sha256":hashlib.sha256(MARKED.read_bytes()).hexdigest(),
             "ref_sha256":hashlib.sha256(REFERENCE.read_bytes()).hexdigest(),
             "sha256":hashlib.sha256(output.read_bytes()).hexdigest()}
    (HERE/"construction.json").write_text(json.dumps(details,ensure_ascii=False,indent=2),encoding="utf-8")
    print("V21-reference construction",details["parts"],"old pieces removed",len(previous_pieces),
          "new plates",len(roles),"green selected",len(marked))


if __name__=="__main__":
    main()
