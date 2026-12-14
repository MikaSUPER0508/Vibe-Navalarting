"""Rebuild the fore tower's stepped collar and native cantilever supports."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
WORK = BASE.parents[1]/"work"
sys.path[:0] = [str(WORK/"schlieffen_v4"), str(BASE),
                str(Path.home()/".codex/skills/navalart-native-shipwright/scripts")]
from source import load_source
from sections import components
from native_geometry import mesh, rotation, fmt, make_round_hull, volume
from audit_na import load_model, signature

TOWER = "gsb038_schlieffen_1944_midfront_254"
MATERIAL = "a1163b82-9034-4c95-98c2-b5a440c23456"
BRACKETS = (
    981, 982, 1020, 1022, 1045, 1047, 1053, 1054, 1077, 1079, 1085, 1087,
    1095, 1096, 1097, 1098, 1113, 1115, 1117, 1119, 1125, 1126, 1127, 1131,
    1145, 1146, 1151, 1152, 1164, 1166, 1176, 1179, 1182, 1183, 1184, 1185,
    1202, 1203, 1205,
)
OLD_BRACKETS = {1022:62071, 1087:62072, 1119:62073, 1020:62074, 1085:62075, 1117:30188}


def vec(part, tag):
    return np.array([float(part.find(tag).get(k)) for k in "xyz"])


def vectors(part, **tags):
    for name, values in tags.items():
        node = ET.SubElement(part, name)
        node.attrib.update({k:fmt(v,8) for k,v in zip("xyz",values)})


def surface(parts, ids, y):
    faces = []
    for instance in ids:
        v,f = mesh(parts[instance])
        t = v[f]
        for triangle in t[np.max(abs(t[:,:,1]-y),axis=1)<.00005]:
            poly = Polygon(triangle[:,[0,2]])
            if poly.area > 1e-10:
                faces.append(poly)
    return unary_union(faces).buffer(.00003)


def stations(component):
    v = np.unique(component.reshape(-1,3),axis=0)
    ymin,ymax = v[:,1].min(), v[:,1].max()
    ring = v[np.isclose(v[:,1],ymax),:][:,[0,2]]
    lengths = np.linalg.norm(ring[:,None]-ring[None,:],axis=-1)
    a = np.unravel_index(np.argmax(lengths),lengths.shape)[0]
    ix = np.argsort(lengths[a])
    ends = [ring[ix[:2]].mean(0),ring[ix[2:]].mean(0)]
    ends.sort(key=lambda p: np.linalg.norm(p-[0,26.178]))
    d = ends[1]-ends[0]
    direction = d/np.linalg.norm(d)
    width = np.ptp(ring @ [direction[1],-direction[0]])
    return *ends, width, ymin,ymax


def bracket(instance, source, floor, deck, body, stock, mtl):
    root, nose, width, y0, _ = stations(source)
    direction = (nose-root)/np.linalg.norm(nose-root)
    extent = np.linalg.norm(nose-root)
    kind = str(min((969,970,971,972,973),
                   key=lambda k:abs(np.log(extent/np.ptp(stock[str(k)][:,:,2])))))
    stock_mesh = stock[kind]
    lo, hi = stock_mesh.min((0,1)), stock_mesh.max((0,1))
    # Extend toward the modelled tower only as far as needed for the root to seat.
    reach = LineString([root-.5*direction, nose])
    contact = body.intersection(reach)
    if contact.is_empty:
        raise ValueError(("unsupported bracket",instance, root,nose))
    intersections = list(contact.geoms) if hasattr(contact,"geoms") else [contact]
    nearest = max(((np.array(seg.coords)-root) @ direction).max() for seg in intersections)
    root_shift = min(0., nearest-.07)
    root = root+root_shift*direction
    # A finite flange must fit the actual floor outline across its full width.
    lateral = np.array([direction[1],-direction[0]])
    inset = max(.004,width/2)
    inside = deck.buffer(-inset)
    line = LineString([root,nose])
    hit = inside.intersection(line)
    segments = list(hit.geoms) if hasattr(hit,"geoms") else [hit]
    if not segments or hit.is_empty:
        raise ValueError(("no deck seat",instance))
    limit = max(((np.array(seg.coords)-root) @ direction).max() for seg in segments)
    extent = min(np.linalg.norm(nose-root),limit-.002)
    dimensions = np.array([width,floor+.015-y0,extent])
    scales = dimensions/(hi-lo)
    angles = [0., np.rad2deg(np.arctan2(direction[0],direction[1])) % 360, 0.]
    part = ET.Element("part",id=kind,instanceId=str(instance))
    offset = lo[2]*scales[2]
    vectors(part, position=[root[0]-offset*direction[0],y0-lo[1]*scales[1],
                            root[1]-offset*direction[1]], rotation=angles,scale=scales)
    for name in ("color","armor"):
        part.append(deepcopy(mtl.find(name)))
    if mtl.get("ignorePhysics") is not None:
        part.set("ignorePhysics",mtl.get("ignorePhysics"))
    return part, max(0.,np.linalg.norm(nose-root)-extent), -root_shift


def collar(instance, component, material, top=None):
    v = component.reshape(-1,3)
    lo,hi = v.min(0),v.max(0)
    x,z = ((lo+hi)/2)[[0,2]]
    radius = (hi[0]-lo[0])/2
    y1 = hi[1] if top is None else top
    p = make_round_hull(instance,[x,lo[1],z],radius,[x,y1,z],radius,decimals=8)
    for tag in ("color","armor"):
        p.find(tag).attrib = material.find(tag).attrib.copy()
    if material.get("ignorePhysics") is None:
        p.attrib.pop("ignorePhysics",None)
    else:
        p.set("ignorePhysics",material.get("ignorePhysics"))
    return p


def main():
    source = load_source(objects={TOWER})
    sf = components(source[TOWER,MATERIAL])
    model = load_model(BASE/"input.na")
    parts = model.parts
    lower_ids = list(range(12020,12031))+list(range(62008,62012))
    upper_ids = list(range(12335,12350))
    lower_floor,upper_floor = 22.179,27.579
    lower_deck = surface(parts,lower_ids,lower_floor)
    upper_deck = surface(parts,upper_ids,upper_floor)
    lower_body = surface(parts,[62001],lower_floor)
    upper_body = surface(parts,range(12250,12258),upper_floor)
    p = parts[62002]
    out = {140001:collar(140001,sf[26],p),140002:collar(140002,sf[93],p)}

    with np.load(WORK/"schlieffen_v24"/"upper"/"stock.npz") as data:
        stock = {str(i):data[str(i)] for i in range(969,974)}
    upper = model.ship.find("./partGroups/group[@hotkey='0']")
    new_id = 140003
    rows = {}
    for source_id in BRACKETS:
        item = sf[source_id]
        lower = item[:,:,1].max()<23
        use_id = OLD_BRACKETS.get(source_id,new_id)
        existing = parts.get(use_id)
        material = existing if existing is not None else parts[62071]
        floor,deck,body = ((lower_floor,lower_deck,lower_body) if lower
                          else (upper_floor,upper_deck,upper_body))
        try:
            replacement,trim,shift = bracket(use_id,item,floor,deck,body,stock,material)
        except ValueError as exc:
            if existing is not None:
                raise
            print("missing intersection",source_id,str(exc))
            continue
        out[use_id] = replacement
        rows[use_id] = {"source_component":source_id,"stock_id":replacement.get("id"),
                        "tip_trim_m":trim,"root_extension_m":shift,
                        "deck_y":floor}
        if existing is None:
            new_id += 1

    ship = model.ship
    membership = upper.get("ids").split(",")
    for instance,replacement in out.items():
        old = parts.get(instance)
        if old is None:
            ship.insert(list(ship).index(ship.find("partGroups")),replacement)
            membership.append(str(instance))
        else:
            index = list(ship).index(old)
            ship.remove(old)
            ship.insert(index,replacement)
    upper.set("ids",",".join(membership))
    file = HERE/"branch.na"
    ET.indent(model.tree)
    ET.ElementTree(model.tree).write(file,encoding="utf-8",xml_declaration=True)

    loaded = load_model(file)
    assert loaded.report["passed"]
    hull_ids = [62002,140002,140001]  # lower ring, stem, cap
    vv = [mesh(loaded.parts[i])[0] for i in hull_ids]
    assert all(volume(*mesh(loaded.parts[i]))>0 for i in hull_ids)
    collar_seats = [float(vv[i][:,1].max()-vv[i+1][:,1].min()) for i in (0,1)]
    assert min(collar_seats)>0
    base_deck = surface(loaded.parts,range(12351,12355),30.177)
    disk = surface(loaded.parts,[62002],30.177)
    unsupported = disk.difference(base_deck).area
    assert unsupported<1e-7
    for instance,row in rows.items():
        p = loaded.parts[instance]
        native = stock[p.get("id")]
        world = native*vec(p,"scale") @ rotation(p.find("rotation")).T + vec(p,"position")
        yt = world[:,:,1].max()
        deck = lower_deck if row["deck_y"]==lower_floor else upper_deck
        full_flange = unary_union([Polygon(t[:,[0,2]]) for t in world[np.max(abs(world[:,:,1]-yt),axis=1)<.00005]])
        outside = full_flange.difference(deck).area
        assert outside<2e-8, (instance,outside)
        row["flange_outside_deck_m2"] = outside
        row["flange_engagement_m"] = float(yt-row["deck_y"])
        body = lower_body if row["deck_y"]==lower_floor else upper_body
        root = world[native[:,:,2] < native[:,:,2].min()+.00005]
        distance = min(body.boundary.distance(Point(v[[0,2]])) for v in root)
        assert all(body.covers(Point(v[[0,2]])) for v in root), (instance,root)
        row["minimum_root_inside_tower_m"] = distance
    untouched = all(signature(loaded.parts[i])==signature(part) for i,part in parts.items() if i not in out)
    assert untouched
    report = {"input_sha256":model.report["sha256"],"candidate_sha256":loaded.report["sha256"],
              "before":len(parts),"after":len(loaded.parts),"changed":sorted(out.keys() & parts.keys()),
              "added":sorted(out.keys() - parts.keys()),"collar_ids_bottom_to_top":hull_ids,
              "collar_vertical_overlap_m":collar_seats,"lower_collar_unsupported_area_m2":unsupported,
              "brackets":rows,"reference_object":TOWER,"reference_collar_components":[37,93,26],
              "reference_scale":15,"game_runtime_test":False}
    (HERE/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print(len(rows),"stock brackets",len(parts),"->",len(loaded.parts),"collar seats",collar_seats)


if __name__ == "__main__":
    main()

