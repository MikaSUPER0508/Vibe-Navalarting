from collections import defaultdict
from pathlib import Path
import copy
import json
import sys
import xml.etree.ElementTree as ET

import numpy as np
from shapely.geometry import Polygon, LineString
from shapely.ops import triangulate

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/"schlieffen_v14_rectified"))
from stage import GAME, HULL, RIM, WOOD, FLOOR, WATER, HAWSE, ng, read_full, sha, rvec
from edit import Edit, order_cell, unit

BASE_NAME="施里芬_船体阶段1_V16_装锚与黄色接缝修整.na"
LIVE=GAME/BASE_NAME
INPUT=HERE/"Input_V16.na"
NAME="施里芬_船体阶段1_V17_上层建筑与舰装.na"
FILE=HERE/NAME
OUT=PROJECT/"outputs/Schlieffen_V17_Upper"
CAP=3200
GRAY="303D43"
METAL="404B50"
WOOD_COLOR="847153"
DARK="262E32"
FIXTURE="艏尖导缆及挡浪板"
BODY="上层建筑与平台"
STACK="完整烟囱"
RAIL="平台与舷侧栏杆"
ARM="舰炮与原版武备"
STOCK_PATH=HERE/"stock.npz"


def field(e,name,value):
    x=e.find(name)
    if x is None:
        x=ET.SubElement(e,name)
    for k,v in zip("xyz",value):
        x.set(k,ng.fmt(v,7))


def good_quad(c):
    if len(c)!=4:
        return False
    v=np.roll(c,-1,axis=0)-c
    v0=np.roll(v,-1,axis=0)
    cross=v[:,0]*v0[:,1]-v[:,1]*v0[:,0]
    magnitude=np.linalg.norm(v,axis=1)*np.linalg.norm(v0,axis=1)
    return (np.min(abs(cross))>1.e-5 and np.min(abs(cross)/np.maximum(magnitude,1.e-9))>.045
            and (np.min(cross)>0. or np.max(cross)<0.))


def triangulation(q):
    coords=np.asarray(q.exterior.coords)[:-1]
    if good_quad(coords) and not q.interiors:
        return [coords]
    if len(coords)==3 and not q.interiors:
        center=coords.mean(0)
        mp=(coords+np.roll(coords,-1,axis=0))*.5
        return [np.array([coords[i],mp[i],center,mp[i-1]]) for i in range(3)]
    if not q.interiors and q.convex_hull.area-q.area<1.e-6:
        # Cut a convex platform into consecutive quadrilaterals instead
        # of triangulating every curved edge into three small solid cells.
        c=np.asarray(q.exterior.coords)[:-1]
        if len(c)%2:
            edge=np.linalg.norm(np.roll(c,-1,axis=0)-c,axis=1)
            i=int(np.argmax(edge))
            c=np.insert(c,i+1,(c[i]+c[(i+1)%len(c)])*.5,axis=0)
        for off in range(len(c)):
            d=np.roll(c,off,axis=0)
            attempt=[d[[0,j,j+1,j+2]] for j in range(1,len(d)-1,2)]
            if all(good_quad(a) for a in attempt):
                return attempt
    parts=[t for t in triangulate(q) if q.covers(t) and t.area>1e-7]
    if np.abs(sum(x.area for x in parts)-q.area)>.0004:
        from shapely import constrained_delaunay_triangles
        parts=list(constrained_delaunay_triangles(q).geoms)
    ret=[]
    while parts:
        a=parts.pop()
        j_good=None
        for j,b in enumerate(parts):
            if a.intersection(b).length<.002:
                continue
            c=a.union(b)
            if c.geom_type=="Polygon" and not c.interiors and good_quad(np.array(c.exterior.coords)[:-1]):
                j_good=j
                break
        if j_good is not None:
            ret.append(np.asarray(a.union(parts.pop(j_good)).exterior.coords)[:-1])
        else:
            ret.extend(triangulation(a))
    return ret


class Model(Edit):
    def __init__(self):
        observed="74b0c02f32a0c8567e8c0dee51428c09a5baa6269c64a84e088bff601aa01fee"
        if not INPUT.exists():
            raise FileNotFoundError(INPUT)
        self.root,self.parts,self.groups,self.meshes=read_full(INPUT)
        self.ship=self.root.find("ship")
        self.group_xml=self.ship.find("partGroups")
        self.owners=defaultdict(list)
        for k,ids in self.groups.items():
            for i in ids:
                self.owners[i].append(k)
        self.modified,self.new,self.deleted,self.intended={},{},{},{}
        self.next_id=max(self.parts)+1
        self.stock=dict(np.load(STOCK_PATH))
        self.views={}
        self.plan={"platforms":[],"rails":[],"fittings":[],"weapons":[],"funnels":[]}
        self.assert_input=(len(self.parts),sha(INPUT))
        assert self.assert_input==(2363,observed),self.assert_input

    def count(self):
        return len(self.parts)+len(self.new)-len(self.deleted)

    def block(self,name,poly,low,high,role,color=GRAY,armor=5,wood=False):
        top=lambda p: np.c_[p[:,0],np.broadcast_to(high(p) if callable(high) else high,len(p)),p[:,1]]
        bottom=lambda p: np.c_[p[:,0],np.broadcast_to(low(p) if callable(low) else low,len(p)),p[:,1]]
        p=poly if isinstance(poly,Polygon) else Polygon(poly)
        return [self.slab(name,bottom(q),top(q),color,role=role,armor=armor,wooden=wood) for q in triangulation(p)]

    def rect(self,name,x,z,width,length,low,high,role,color=GRAY,armor=5):
        points=np.array([[x-width*.5,z-length*.5],[x+width*.5,z-length*.5],
                         [x+width*.5,z+length*.5],[x-width*.5,z+length*.5]])
        return self.block(name,points,low,high,role,color,armor)

    def beam(self,name,a,b,width,depth,role,color=GRAY,armor=5):
        a,b=np.asarray(a),np.asarray(b)
        heading=unit(b-a)
        away=np.array([0.,1.,0.]) if abs(heading[1])<.94 else np.array([0.,0.,1.])
        u=unit(np.cross(heading,away))*width*.5
        v=unit(np.cross(heading,u))*depth*.5
        ring=np.array([-u-v,u-v,u+v,-u+v])
        i=self.slab(name,a+ring,b+ring,color,role=role,armor=armor)
        if role.endswith(("斜承托","翼台支柱")):
            self.plan.setdefault("brace_anchors",[]).append(
                dict(id=i,a=a.tolist(),b=b.tolist(),width=width,depth=depth))
        return i

    def stock_part(self,group,role,code,position,rotation=(0.,0.,0.),scale=(1.,1.,1.),color=GRAY,template=None,
                   physics=True):
        if template is None:
            p=ET.Element("part",id=str(code))
            if not physics:
                p.set("ignorePhysics","true")
            ET.SubElement(p,"color",hex=color,gloss="0")
            ET.SubElement(p,"armor", value="5")
        else:
            p=copy.deepcopy(template)
            assert p.get("id")==str(code)
        p.set("instanceId",str(self.next_id))
        for tag,coords in (("position",position),("rotation",rotation),("scale",scale)):
            field(p,tag,coords)
        self.new[self.next_id]=(group,role,p)
        self.next_id+=1
        return self.next_id-1

    def entry(self,i):
        return self.new[i][2] if i in self.new else self.modified.get(i,self.parts[i])

    def tris(self,i):
        p=self.new[i][2] if i in self.new else self.modified.get(i,self.parts.get(i))
        kind=p.get("id")
        if kind in self.stock:
            return (self.stock[kind]*rvec(p,"scale"))@ng.rotation(p.find("rotation")).T+rvec(p,"position")
        result=ng.mesh(p)
        return result[0][result[1]] if result else None

    def change(self,i,vertices):
        self.modified[i]=self.replace_701(self.parts[i],order_cell(vertices))

    def mesh_members(self,names):
        given={i for k in names for i in self.groups.get(k,[]) if i not in self.deleted}
        given.update(i for i,(g,r,p) in self.new.items() if g in names)
        return given

    def paint(self):
        for i,p in self.parts.items():
            if i in self.deleted:
                continue
            col=p.find("color")
            tags=set(self.owners[i])
            x=col.get("hex")
            upper={HULL,RIM,FLOOR,HAWSE}
            tree=None
            if (x in {"AA9575","5A5A5A"} and tags&{FLOOR,WOOD,RIM}) or col.get("deckType")=="Wooden":
                tree=copy.deepcopy(self.modified.get(i,p))
                tree.find("color").set("hex",WOOD_COLOR)
                tree.find("color").set("deckType","Wooden")
            elif tags&upper and x in {"6F7275","626C70","6A7071","636A6C","FF0000","00FF00"}:
                tree=copy.deepcopy(self.modified.get(i,p))
                tree.find("color").set("hex",GRAY if x!="636A6C" else METAL)
            elif tags&{WOOD} and x=="6F7275":
                tree=copy.deepcopy(self.modified.get(i,p))
                tree.find("color").set("hex",METAL)
            if tree is not None:
                self.modified[i]=tree

    def write(self):
        assert self.count()<=CAP,self.count()
        ids={g:[i for i in old if i not in self.deleted] for g,old in self.groups.items()}
        for p in list(self.ship.findall("part")):
            i=int(p.get("instanceId"))
            if i in self.deleted:
                self.ship.remove(p)
            elif i in self.modified:
                where=list(self.ship).index(p)
                self.ship.remove(p)
                self.ship.insert(where,self.modified[i])
        start=list(self.ship).index(self.group_xml)
        for i,(g,role,part) in self.new.items():
            self.ship.insert(start,part)
            ids.setdefault(g,[]).append(i)
            start+=1
        gnames=set()
        for n in self.group_xml:
            g=n.get("name")
            if g not in ids:
                continue
            n.set("ids",",".join(map(str,ids[g])))
            if int(n.get("primary","0")) not in ids[g] and ids[g]:
                n.set("primary",str(ids[g][0]))
            gnames.add(g)
        for g in sorted(ids.keys()-gnames):
            if ids[g]:
                ET.SubElement(self.group_xml,"group",name=g,hotkey="0",primary=str(ids[g][0]),
                              ids=",".join(map(str,ids[g])))
        self.ship.set("description","施里芬 V17 · 艏段共边、平台烟囱、舰炮与栏杆")
        ET.indent(self.root,space="  ")
        ET.ElementTree(self.root).write(FILE,encoding="utf-8",xml_declaration=True)
        self.plan.update(base_sha=sha(INPUT),sha=sha(FILE),count=self.count(),removed=self.deleted,
                         modified=list(self.modified),intended_vertices=self.intended,
                         new={i:[g,r] for i,(g,r,_) in self.new.items()})
        (HERE/"build.json").write_text(json.dumps(self.plan,ensure_ascii=False,indent=2),encoding="utf8")

