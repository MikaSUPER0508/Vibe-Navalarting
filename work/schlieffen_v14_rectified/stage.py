from collections import defaultdict
import json
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

HERE=Path(__file__).resolve().parent
WORK13=HERE.parent/"schlieffen_v13_matched"
sys.path.insert(0,str(WORK13))
from base import (GAME,PROJECT,OUT as OUT13,NAME as NAME13,HULL,HAWSE,WATER,RIM,FLOOR,WOOD,
                  REFLECT,SHELL,V11_BUILD,V12,rvec,ng,sha,read_full)
from session import Fairing

INPUT=HERE/"Input_Marked_V13.na"
NAME="施里芬_船体阶段1_V14_锚窝直分与艏导缆.na"
CANDIDATE=HERE/NAME
OUT=PROJECT/"outputs/Schlieffen_V14_Rectified"
V13=json.loads((WORK13/"build.json").read_bytes())
MARKS=("FF0000","FFFF00")


class Revision14(Fairing):
    def __init__(self):
        self.root,self.parts,self.groups,self.meshes=read_full(INPUT)
        self.ship=self.root.find("ship")
        self.group_xml=self.ship.find("partGroups")
        self.owners=defaultdict(list)
        for g,ids in self.groups.items():
            for i in ids:
                self.owners[i].append(g)
        self.deleted,self.modified,self.new,self.intended={},{},{},{}
        self.plan={}
        self.next_id=max(self.parts)+1
        _,archived,_,_=read_full(OUT13/NAME13)
        self.tones={i:archived[i].find("color").get("hex")
                    for i,p in self.parts.items() if p.find("color").get("hex") in MARKS
                    and p.find("color").get("hex")!=archived[i].find("color").get("hex")}
        self.plan["marked_input"]={i:p.find("color").get("hex") for i,p in self.parts.items() if i in self.tones}

    def count(self):
        return len(self.parts)-len(self.deleted)+len(self.new)

    def write(self):
        assert self.tones.keys()<=self.deleted.keys()|self.modified.keys(),(self.tones.keys()-self.deleted.keys()-self.modified.keys())
        assert self.count()==2600,self.count()
        groups={k:[i for i in ids if i not in self.deleted] for k,ids in self.groups.items()}
        for p in list(self.ship.findall("part")):
            i=int(p.get("instanceId"))
            if i in self.deleted:
                self.ship.remove(p)
            elif i in self.modified:
                n=list(self.ship).index(p)
                self.ship.remove(p)
                self.ship.insert(n,self.modified[i])
        slot=list(self.ship).index(self.group_xml)
        for i,(g,role,p) in self.new.items():
            self.ship.insert(slot,p)
            groups.setdefault(g,[]).append(i)
            slot+=1
        names={n.get("name") for n in self.group_xml.findall("group")}
        for key in groups.keys()-names:
            ET.SubElement(self.group_xml,"group",name=key,hotkey="0",primary=str(groups[key][0]))
        for n in list(self.group_xml.findall("group")):
            ids=groups[n.get("name")]
            if not ids:
                self.group_xml.remove(n)
                continue
            n.set("ids",",".join(map(str,ids)))
            if int(n.get("primary")) not in ids:
                n.set("primary",str(ids[0]))
        self.ship.set("description","施里芬 船体阶段1 V14 · 横竖锚窝、艉管净空、艏端导缆")
        ET.indent(self.root,space="  ")
        ET.ElementTree(self.root).write(CANDIDATE,encoding="utf-8",xml_declaration=True)
        record=dict(source=sha(INPUT),final=sha(CANDIDATE),parts=self.count(),
                    removed=self.deleted,modified=list(self.modified),intended_vertices=self.intended,
                    new={i:[g,r] for i,(g,r,_) in self.new.items()},**self.plan)
        (HERE/"build.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")

