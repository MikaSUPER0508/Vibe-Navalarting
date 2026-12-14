from collections import Counter, defaultdict
from copy import deepcopy
import csv
from hashlib import sha256
import json
import xml.etree.ElementTree as ET

from survey_v35 import D, INPUT, MODEL, geometry, groups, ids, load, meshes, native, np, xml_xyz
from build_v34 import Build, CATALOG, UPPER, basis
from sculpt import Decks

LIMIT=2500
STEEL='777C7A'
DARK='4B5557'
LIGHT='868E8B'
EDGE='596467'
DECK='Main deck'
MARKER='FF0000'
FRONT=(0,1,4,5)
BOTTOM=(2,3,6,7)


def yaw(degrees):
    a=np.radians(degrees); s,c=np.sin(a),np.cos(a)
    return np.array([[c,0,s],[0,1,0],[-s,0,c]])


def compass(vector):
    x,_,z=vector
    return yaw(np.degrees(np.arctan2(x,z)))


class Ship(Build):
    def __init__(self):
        self.tree,self.old=load(INPUT)
        self.ship=self.tree.find('ship')
        self.groups=groups(self.ship)
        self.stock=np.load(D/'stock.npz')
        self.mesh=meshes(self.old,self.stock)
        self.local={int(k):self.stock[k].reshape(-1,3) for k in self.stock.files}
        self.lo={k:v.min(0) for k,v in self.local.items()}
        self.hi={k:v.max(0) for k,v in self.local.items()}
        with CATALOG.open(encoding='utf-8-sig',newline='') as f:
            self.catalog={int(r['原版ID']):r for r in csv.DictReader(f)}
        self.objects,self.source,self.tris,_=geometry()
        self.opaque={i:self.objects[i].components() for i in (2,6,7,50,53)}
        self.next=max(self.old)+1
        self.added={};self.parts={};self.removed={};self.evidence={}
        self.changed={};self.details=defaultdict(list)

    def cloud(self,obj,component):
        o=self.objects[obj]
        return np.unique(o.vertices[o.faces[self.opaque[obj][component]]].reshape(-1,3),axis=0)

    def dimensions(self,obj,component):
        v=self.cloud(obj,component)
        lower,upper=v.min(0),v.max(0)
        return (lower+upper)*.5,upper-lower

    def foot(self,key,label,point,size,frame=None,group=DECK,color=STEEL,source=None,inset=.012):
        x,y,z=point; size=np.asarray(size)
        i=self.fit(key,label,[x,y+.5*size[1]-inset,z],size,frame,color=color,source=source,group=group)
        self.details['feet'].append(dict(id=i,point=[float(x),float(y),float(z)],inset=inset,source=source))
        return i

    def pack(self, optional):
        need=LIMIT-(len(self.old)-len(self.removed)+len(self.parts))
        assert need>=0,(need,Counter(x['label'] for x in self.added.values()))
        choices={0:()}
        for i,(n,build) in enumerate(optional):
            for size,seq in sorted(list(choices.items()),reverse=True):
                if size+n<=need and size+n not in choices:
                    choices[size+n]=(*seq,i)
        assert need in choices,(need,sorted(choices)[-18:],Counter(x['label'] for x in self.added.values()))
        for i in choices[need]:
            n,build=optional[i]
            before=len(self.parts)
            build()
            assert len(self.parts)-before==n

    def export(self):
        for i,p in self.old.items():
            if i in self.removed:
                self.ship.remove(p)
            elif i in self.changed:
                j=list(self.ship).index(p)
                self.ship.remove(p);self.ship.insert(j,self.changed[i])
        added_to=defaultdict(list)
        for i,info in self.added.items():
            added_to[info['group']].append(i)
        for name,g in self.groups.items():
            member=[i for i in ids(g) if i not in self.removed]+added_to[name]
            g.set('ids',','.join(map(str,member)))
            if int(g.get('primary','-1')) in self.removed:
                g.set('primary',str(member[0]))
        for j,p in enumerate(self.parts.values(),start=len(self.old)-len(self.removed)):
            self.ship.insert(j,p)
        self.ship.set('description','Alaska | 68.81x OBJ | V3.5 closed supporting structure and deck details')
        count=len(self.ship.findall('part'))
        assert count==LIMIT
        ET.indent(self.tree)
        self.tree.write(MODEL,encoding='utf-8',xml_declaration=True)
        codes=sorted({row['code'] for row in self.added.values()})
        d=dict(input_sha256=sha256(INPUT.read_bytes()).hexdigest(),model_sha256=sha256(MODEL.read_bytes()).hexdigest(),
               input_parts=len(self.old),parts=count,source=self.source,
               source_objects={k:self.objects[k].name for k in (2,5,6,7,10,11,23,50,51,53)},
               catalog_sha256=sha256(CATALOG.read_bytes()).hexdigest(),
               stock_codes={k:self.catalog[k]['中文名称'] for k in codes},
               categories=dict(Counter(r['label'] for r in self.added.values())),changed=list(self.changed),
               removed=self.removed,added=self.added,evidence=self.evidence,details=self.details)
        (D/'Build.json').write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
        print(count,len(self.parts),len(self.removed),len(self.changed),d['categories'])


def deck_fix(b):
    marks=[i for i,p in b.old.items() if p.find('color').get('hex')==MARKER]
    assert set(marks)=={1339,1341,1343,1345}
    record=[]
    for i in sorted(marks):
        deck,_=native.mesh(b.old[i]); structure=deepcopy(b.old[i-1])
        v,f=native.mesh(structure)
        assert np.linalg.norm(deck[list(BOTTOM)]-v[list(FRONT)],axis=1).max()<.001
        assert np.max(np.abs((deck[list(FRONT)]-deck[list(BOTTOM)])-[0,.05,0]))<.001
        v[list(FRONT)]=deck[list(FRONT)]
        pos=xml_xyz(structure.find('position'));scale=xml_xyz(structure.find('scale'))
        local=((v-pos)@native.rotation(structure.find('rotation')))/scale
        vd=structure.find('vertexData')
        for k in FRONT:
            for ax,value in zip('xyz',local[k]):
                vd.set(native.PRE[k]+ax,native.fmt(value,7))
        b.changed[i-1]=structure
        b.remove([i],'Remove the covered duplicate 0.05 m hangar deck')
        b.mesh[i-1]=v[f]
        record.append(dict(deck=i,support=i-1,target=deck[list(FRONT)].tolist()))
    b.evidence['deck_repair']=record


def decks(b):
    t=[]
    part_ids=[]
    for name in ('Main deck','Raised deck','Flight deck'):
        for i in ids(b.groups[name]):
            if i in b.removed or b.old[i].get('id')!='701' or b.old[i].get('ignorePhysics')=='true':
                continue
            t.extend(native.mesh(b.old[i])[0][native.F[8:10]])
            part_ids.append(i)
    for i,p in b.changed.items():
        t.extend(native.mesh(p)[0][native.F[8:10]])
        part_ids.append(i)
    b.deck=Decks(t)
    b.evidence['deck_surface_ids']=part_ids
    return b.deck


def build():
    from fittings_v35 import flight_deck, mooring, boats, deck_fittings, topside_fittings, rails, extras
    from mast_v35 import mast
    b=Ship()
    deck_fix(b)
    decks(b)
    mast(b)
    flight_deck(b)
    mooring(b)
    boats(b)
    deck_fittings(b)
    topside_fittings(b)
    rails(b)
    b.pack(extras(b))
    b.export()


if __name__=='__main__':
    build()
