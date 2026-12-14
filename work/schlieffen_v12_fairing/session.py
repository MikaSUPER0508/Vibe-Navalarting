from collections import defaultdict
import copy
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
V11_WORK = PROJECT / "work/schlieffen_v11_hawse"
sys.path.insert(0, str(V11_WORK))
from common import Revision, GAME, NAME as V11_NAME, V10, read_full, sha

LIVE = GAME / V11_NAME
INPUT = HERE / "Input_Current_V11.na"
LIMIT = 2500
NAME = "施里芬_船体阶段1_V12_艏艉光顺与轴架接合.na"
CANDIDATE = HERE / NAME
OUT = PROJECT / "outputs/Schlieffen_V12_Fairing"
V11_OUT = PROJECT / "outputs/Schlieffen_V11_Hawse"
V10_BUILD = json.loads((V10 / "build.json").read_bytes())
V11_BUILD = json.loads((V11_WORK / "build.json").read_bytes())
MARKS = json.loads((HERE / "markers.json").read_bytes())


class Fairing(Revision):
    def __init__(self):
        self.root, self.parts, self.groups, self.meshes = read_full(INPUT)
        self.ship = self.root.find("ship")
        self.group_xml = self.ship.find("partGroups")
        self.owners = defaultdict(list)
        for name, ids in self.groups.items():
            for i in ids:
                self.owners[i].append(name)
        self.deleted, self.modified, self.new, self.intended = {}, {}, {}, {}
        self.plan = {}
        self.next_id = max(self.parts) + 1
        self.tones = {int(i): c for entries in MARKS.values() for i, _, c, _ in entries}

    def tint(self, i, part):
        if i in self.tones:
            part.find("color").set("hex", self.tones[i])
        return part

    def change(self, i, v):
        self.modified[i] = self.tint(i, self.replace_701(self.parts[i], v))

    def split(self, i, v, role):
        part = self.tint(i, self.replace_701(self.parts[i], v))
        self.intended[self.next_id] = self.intended.pop(i)
        part.set("instanceId", str(self.next_id))
        group, = self.owners[i]
        self.new[self.next_id] = (group, role, part)
        self.next_id += 1

    def remove(self, collection, reason):
        for i in collection:
            self.deleted[i] = reason

    def write(self):
        for i in self.tones:
            if i not in self.deleted and i not in self.modified:
                self.modified[i] = self.tint(i, copy.deepcopy(self.parts[i]))
        group_ids = {g:[i for i in ids if i not in self.deleted] for g,ids in self.groups.items()}
        for i, part in self.parts.items():
            if i in self.deleted:
                self.ship.remove(part)
            elif i in self.modified:
                j = list(self.ship).index(part)
                self.ship.remove(part)
                self.ship.insert(j,self.modified[i])
        j = list(self.ship).index(self.group_xml)
        for i,(g,role,part) in self.new.items():
            self.ship.insert(j,part)
            group_ids[g].append(i)
            j+=1
        for group in self.group_xml.findall("group"):
            members=group_ids[group.get("name")]
            group.set("ids",",".join(map(str,members)))
            if int(group.get("primary")) not in members:
                group.set("primary",str(members[0]))
        self.ship.set("description","施里芬 船体阶段1 V12 · 艏艉光顺与推进轴支架接合")
        count=len(self.ship.findall("part"))
        if count>LIMIT:
            raise ValueError(("2,500 part limit",count))
        ET.indent(self.root,space="  ")
        ET.ElementTree(self.root).write(CANDIDATE,encoding="utf-8",xml_declaration=True)
        plan={"source":sha(INPUT),"final":sha(CANDIDATE),"limit":LIMIT,"parts":count,
              "removed":self.deleted,"modified":list(self.modified),"intended_vertices":self.intended,
              "new":{i:[g,r] for i,(g,r,p) in self.new.items()},**self.plan}
        (HERE/"build.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf-8")