"""Edit the V27 snapshot with closed native solids and existing selection groups."""
from collections import defaultdict
from hashlib import sha256
import json
import sys
import xml.etree.ElementTree as ET

import numpy as np
from shapely import get_parts, make_valid
from shapely.geometry import Polygon

from geometry import HERE, PROJECT, OBJ, document, load_source, ng, part_triangles

sys.path.append(str((next(PROJECT.glob("work/*07_5000/orientation.py"))).parent))
from orientation import orient, forward_score

INPUT_SHA = "f73a86ba2b4734058bcdcea8529fa81e4e1f8fa0506556bc13d0632882b94322"
OBJ_SHA = "35d78403b8a5f5937979eee6877ac2a10c99d017b4e9202c2ddc6428a4d4e46d"
OUTPUT = HERE / "Schlieffen_V28.na"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def tier_corners(a, b, c, d, y0, y1):
    """Two XZ spans from aft (a,b) to fore (c,d)."""
    return np.array([[x,y,z] for left,right in ((c,d),(a,b))
                     for y in (y0,y1) for x,z in (left,right)])


def finalize_pieces(q):
    q = np.asarray(q)
    keep = np.linalg.norm(q - np.roll(q,1,axis=0), axis=1) > 1e-7
    q = q[keep]
    if len(q) == 4:
        yield q
    elif len(q) == 3:
        center = q.mean(0)
        mid = (q+np.roll(q,-1,axis=0))/2
        for i in range(3):
            yield np.array([q[i], mid[i], center, mid[i-1]])


def deck_quads(shape):
    """Vertical strip decomposition in plan, with exact solid tips."""
    for polygon in get_parts(make_valid(shape)):
        if polygon.geom_type != "Polygon" or polygon.area < 1e-6:
            continue
        rings = [np.array(r.coords) for r in (polygon.exterior,*polygon.interiors)]
        a = np.concatenate([r[:-1] for r in rings])
        b = np.concatenate([r[1:] for r in rings])
        stations = np.unique(np.r_[a[:,1],b[:,1]].round(7))
        for lo,hi in zip(stations,stations[1:]):
            if hi-lo < .000002:
                continue
            z = (lo+hi)/2
            hits = (np.minimum(a[:,1],b[:,1]) < z) & (np.maximum(a[:,1],b[:,1]) > z)
            pa,pb = a[hits],b[hits]
            slope = (pb[:,0]-pa[:,0])/(pb[:,1]-pa[:,1])
            rows = np.c_[pa[:,0]+(lo-pa[:,1])*slope,pa[:,0]+(hi-pa[:,1])*slope]
            rows = rows[np.argsort(rows.mean(1))]
            if len(rows) % 2:
                raise ValueError(f"Open deck polygon at Z={z:.6f}")
            for left,right in rows.reshape(-1,2,2):
                q = np.array([[left[0],lo],[right[0],lo],[right[1],hi],[left[1],hi]])
                if Polygon(q).area > 1e-6:
                    yield from finalize_pieces(q)


class Builder:
    def __init__(self):
        self.input = HERE/"input.na"
        if digest(self.input) != INPUT_SHA or digest(OBJ) != OBJ_SHA:
            raise ValueError("The V27 snapshot or the Schlieffen OBJ has changed")
        self.tree, self.ship, self.parts, self.groups = document(self.input)
        self.original = self.parts.copy()
        self.group_ids = {k: list(map(int,g.get("ids").split(","))) for k,g in self.groups.items()}
        self.geo = part_triangles(self.original)
        self.src = load_source(OBJ)
        self.next_id = 280001
        self.record = {}
        self.removed = []
        self.roles = defaultdict(list)

    def template(self, template):
        return self.original[template] if isinstance(template,int) else template

    def assign(self, ident, *groups):
        for name, ids in self.group_ids.items():
            if ident in ids and name not in groups:
                ids.remove(ident)
            elif name in groups and ident not in ids:
                ids.append(ident)

    def remove(self, ids):
        for ident in ids:
            if ident in self.parts:
                self.ship.remove(self.parts.pop(ident))
                self.assign(ident)
                self.removed.append(int(ident))

    def add(self, part, group="0", role=""):
        while self.next_id in self.parts or self.next_id in self.original:
            self.next_id += 1
        ident = self.next_id
        self.next_id += 1
        part.set("instanceId",str(ident))
        self.ship.insert(list(self.ship).index(self.ship.find("partGroups")),part)
        self.parts[ident] = part
        self.assign(ident,group)
        self.roles[role].append(ident)
        return ident

    def replace(self, ident, part, role=""):
        old = self.parts[ident]
        idx = list(self.ship).index(old)
        self.ship.remove(old)
        part.set("instanceId", str(ident))
        self.ship.insert(idx,part)
        self.parts[ident] = part
        self.roles[role].append(ident)
        return ident

    def hex(self, corners, group="0", role="", template=None, iid=None,
            color=None, armor=None, physics=None):
        """Store a closed 701 with its ABCD normal and centroid toward +Z."""
        v = np.asarray(corners,float)
        direction,advance = forward_score(v)
        if direction <= 1e-8 or advance <= 1e-8 or ng.volume(v,ng.F) <= 1e-10:
            v = v[orient(v)]
        base = self.template(iid if template is None and iid is not None else template)
        color_meta = {} if base is None else base.find("color").attrib.copy()
        armor_meta = {} if base is None else base.find("armor").attrib.copy()
        body_color = color or color_meta.get("hex","6B777B")
        body_armor = float(armor if armor is not None else armor_meta.get("value",0))
        if physics is None:
            physics = base is None or base.get("ignorePhysics") != "true"
        part = ng.make_vertex_hull(iid or 0,v,color=body_color,armor=body_armor,
                                   physics=physics,decimals=5)
        part.find("color").attrib = {**color_meta, "hex":body_color}
        part.find("armor").attrib = {**armor_meta, "value":ng.fmt(body_armor)}
        if body_color == "786A5D" and not physics:
            part.find("color").set("deckType","Wooden")
        if iid is None:
            return self.add(part,group,role)
        return self.replace(iid,part,role)

    def slab(self, shape, y0, y1, group="0", role="", template=None,
             color=None, armor=None, physics=None):
        if y1 <= y0:
            raise ValueError(f"Invalid deck levels {y0}, {y1}")
        ids = []
        for a,b,d,c in deck_quads(shape):
            v = tier_corners(a,b,c,d,y0,y1)
            ids.append(self.hex(v,group,role,template,color=color,armor=armor,physics=physics))
        return ids

    def finish(self,path=OUTPUT):
        self.ship.set("description","Schlieffen V28")
        for name,g in self.groups.items():
            ids = self.group_ids[name]
            if not ids or len(ids)!=len(set(ids)) or not set(ids)<=self.parts.keys():
                raise ValueError(f"Invalid group {name}")
            if int(g.get("primary")) not in ids:
                g.set("primary",str(ids[0]))
            g.set("ids",",".join(map(str,ids)))
        self.record.update(input_sha256=INPUT_SHA, obj_sha256=OBJ_SHA,
                           obj_scale=15.0, source_path=str(OBJ), axes="X starboard, Y up, Z bow",
                           start_parts=len(self.original), total_parts=len(self.parts),
                           removed=sorted(self.removed), by_role=dict(self.roles))
        ET.indent(self.tree,space="  ")
        path.write_bytes(ET.tostring(self.tree.getroot(),encoding="utf-8",
                                     xml_declaration=True).replace(b"\n",b"\r\n"))
        self.record.update(output_sha256=digest(path))
        (HERE/"build.json").write_text(json.dumps(self.record,indent=2,ensure_ascii=False),"utf-8")
