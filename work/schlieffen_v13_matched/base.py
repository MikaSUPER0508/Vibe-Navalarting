from collections import defaultdict
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK12 = PROJECT / "work/schlieffen_v12_fairing"
sys.path.insert(0, str(WORK12))
from session import Fairing, GAME, NAME as NAME12, V10_BUILD, V11_BUILD, read_full, sha
from edit import ng, REFLECT, SHELL
from inspect_inputs import HAWSE, HULL, FLOOR, RIM, WATER, WOOD

INPUT = HERE / "Input_Marked_V12.na"
NAME = "施里芬_船体阶段1_V13_共斜截面与锚窝.na"
CANDIDATE = HERE / NAME
OUT = PROJECT / "outputs/Schlieffen_V13_Matched"
V12 = json.loads((WORK12 / "build.json").read_bytes())
PLANS = (V10_BUILD, V11_BUILD, V12)
MARKED = {811, 1402, 6038, 6045, 6052, 6067, 6068, *range(6330, 6335)}


def roles(edit, predicate):
    return [int(i) for plan in PLANS for i, (g,r) in plan["new"].items()
            if int(i) in edit.parts and predicate(g,r)]


def rvec(e, field):
    return np.array([float(e.find(field).get(k)) for k in "xyz"])


def slab_shell(edit, a, b, c, d, group, color, role, side=None):
    if side is None:
        q = np.array([a, a*REFLECT, d*REFLECT, d])
        r = np.array([b, b*REFLECT, c*REFLECT, c])
        return edit.slab(group, q, r, color, role=role)
    mirror = np.array([side, 1., 1.])
    q = np.array([a, b, c, d]) * mirror
    back = q.copy()
    back[:, 0] -= side*np.minimum(.13,.20*abs(q[:, 0]))
    return edit.slab(group, q, back, color, role=role)


class Revision13(Fairing):
    def __init__(self):
        self.root, self.parts, self.groups, self.meshes = read_full(INPUT)
        self.ship = self.root.find("ship")
        self.group_xml = self.ship.find("partGroups")
        self.owners = defaultdict(list)
        for group, ids in self.groups.items():
            for i in ids:
                self.owners[i].append(group)
        self.deleted, self.modified, self.new, self.intended = {}, {}, {}, {}
        self.plan = {}
        self.next_id = max(self.parts) + 1
        _, clean, _, _ = read_full(WORK12 / NAME12)
        self.tones = {i: clean[i].find("color").get("hex") for i in MARKED}
        assert all(self.parts[i].find("color").get("hex") == "FF0000" for i in MARKED)

    def count(self):
        return len(self.parts) - len(self.deleted) + len(self.new)

    def write(self):
        assert MARKED <= self.deleted.keys() | self.modified.keys()
        assert self.count() == 2500, self.count()
        members = {g:[i for i in ids if i not in self.deleted] for g,ids in self.groups.items()}
        for element in list(self.ship):
            if element.tag != "part":
                continue
            i = int(element.get("instanceId"))
            if i in self.deleted:
                self.ship.remove(element)
            elif i in self.modified:
                slot = list(self.ship).index(element)
                self.ship.remove(element)
                self.ship.insert(slot, self.modified[i])
        slot = list(self.ship).index(self.group_xml)
        for i,(g,role,part) in self.new.items():
            self.ship.insert(slot, part)
            members.setdefault(g,[]).append(i)
            slot += 1
        group_names={node.get("name") for node in self.group_xml.findall("group")}
        for label in members.keys()-group_names:
            ET.SubElement(self.group_xml,"group",name=label,hotkey="0",primary=str(members[label][0]))
        for node in self.group_xml.findall("group"):
            ids = members[node.get("name")]
            node.set("ids", ",".join(map(str,ids)))
            if int(node.get("primary")) not in ids:
                node.set("primary", str(ids[0]))
        self.ship.set("description", "施里芬 船体阶段1 V13 · 共斜截面、艉环顺接与 OBJ 锚窝")
        ET.indent(self.root, space="  ")
        ET.ElementTree(self.root).write(CANDIDATE, encoding="utf-8", xml_declaration=True)
        result = dict(source=sha(INPUT), final=sha(CANDIDATE), parts=self.count(),
                      removed=self.deleted, modified=list(self.modified), intended_vertices=self.intended,
                      new={i:[g,r] for i,(g,r,part) in self.new.items()}, **self.plan)
        (HERE / "build.json").write_text(json.dumps(result,ensure_ascii=False,indent=2), encoding="utf-8")

