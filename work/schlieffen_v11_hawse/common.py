from collections import defaultdict
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
V10 = PROJECT / "work/schlieffen_v10_fair_hull"
sys.path.insert(0, str(V10))
from edit import Edit, GAME, LIMIT, ng, sha
from inspect_inputs import HAWSE, load

V10_NAME = "施里芬_船体阶段1_V10_艏艉曲线与锚洞.na"
LIVE = GAME / V10_NAME
INPUT = HERE / "V10_Input.na"
NAME = "施里芬_船体阶段1_V11_水下中段与锚洞内构.na"
CANDIDATE = HERE / NAME
OUT = PROJECT / "outputs/Schlieffen_V11_Hawse"
RING_GEOMETRY = PROJECT / "work/grozovoi_v12/native.npz"


def v10_plan():
    return json.loads((V10 / "build.json").read_bytes())


def save_input():
    if not INPUT.exists():
        with INPUT.open("xb") as f:
            f.write(LIVE.read_bytes())
    if sha(INPUT) != v10_plan()["final"]:
        raise ValueError("The V10 anchor guide no longer identifies the specified game save")


class Revision(Edit):
    def __init__(self):
        save_input()
        self.root, self.parts, self.groups, self.meshes = load(INPUT)
        self.ship = self.root.find("ship")
        self.group_xml = self.ship.find("partGroups")
        self.owners = defaultdict(list)
        for name, ids in self.groups.items():
            for i in ids:
                self.owners[i].append(name)
        self.deleted, self.modified, self.new, self.intended = {}, {}, {}, {}
        self.plan = {}
        self.next_id = max(self.parts) + 1

    def pipe(self, center, frame, scale, color, role):
        r = frame
        angles = np.degrees([np.arcsin(np.clip(-r[1, 2], -1, 1)), np.arctan2(r[0, 2], r[2, 2]),
                             np.arctan2(r[1, 0], r[1, 1])])
        if not np.allclose(r[:, 2], ng.rotation(ET.Element("rotation", **dict(zip("xyz", map(str, angles)))))[:, 2],
                           atol=1.e-6):
            raise ValueError("Pipe frame conversion failed")
        item = ET.Element("part", id="1148", instanceId=str(self.next_id), ignorePhysics="true")
        for tag, v in (("position", center), ("rotation", angles), ("scale", scale)):
            ET.SubElement(item, tag, **{k: ng.fmt(x, 7) for k, x in zip("xyz", v)})
        ET.SubElement(item, "color", hex=color, gloss="0")
        ET.SubElement(item, "armor", value="20")
        self.new[self.next_id] = (HAWSE, role, item)
        self.next_id += 1
        return self.next_id-1

    def write(self):
        ids = {k: [i for i in original if i not in self.deleted] for k, original in self.groups.items()}
        for i, p in self.parts.items():
            if i in self.deleted:
                self.ship.remove(p)
            elif i in self.modified:
                cursor = list(self.ship).index(p)
                self.ship.remove(p)
                self.ship.insert(cursor, self.modified[i])
        cursor = list(self.ship).index(self.group_xml)
        for i, (group, role, p) in self.new.items():
            self.ship.insert(cursor, p)
            ids[group].append(i)
            cursor += 1
        for g in self.group_xml.findall("group"):
            members = ids[g.get("name")]
            g.set("ids", ",".join(map(str, members)))
            if int(g.get("primary")) not in members:
                g.set("primary", str(members[0]))
        self.ship.set("description", "施里芬 船体阶段1 V11 · 水下中段与锚洞内构")
        count = len(self.ship.findall("part"))
        assert count <= LIMIT
        ET.indent(self.root, space="  ")
        ET.ElementTree(self.root).write(CANDIDATE, encoding="utf-8", xml_declaration=True)
        record = {"baseline": sha(INPUT), "final": sha(CANDIDATE), "parts": count,
                  "removed": self.deleted, "modified": list(self.modified), "intended_vertices": self.intended,
                  "new": {i: [g, r] for i, (g, r, e) in self.new.items()}, **self.plan}
        (HERE / "build.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        print("V11", count, "parts", len(self.deleted), "removed", len(self.new), "added")


def read_full(path):
    root, parts, groups, mesh = load(path)
    with np.load(RING_GEOMETRY) as cached:
        stock = cached["v1148"], cached["f1148"]
    for i, e in parts.items():
        if e.get("id") != "1148":
            continue
        def read(tag):
            return np.array([float(e.find(tag).get(k)) for k in "xyz"])
        mesh[i] = (stock[0]*read("scale")) @ ng.rotation(e.find("rotation")).T + read("position"), stock[1]
    return root, parts, groups, mesh