from collections import Counter, defaultdict
from copy import deepcopy
import csv
from hashlib import sha256
import json
import warnings
import xml.etree.ElementTree as ET

from survey_v36 import D, INPUT, MODEL, STOCK, geometry, groups, ids, load, meshes, native, np, xml_xyz
from build_v35 import Ship, CATALOG, DECK, UPPER, STEEL
from scipy.spatial.transform import Rotation

LIMIT=2600


class Revision(Ship):
    def __init__(self):
        self.tree,self.old=load(INPUT)
        self.ship=self.tree.find('ship');self.groups=groups(self.ship)
        self.stock=np.load(STOCK)
        self.mesh=meshes(self.old,self.stock)
        self.local={int(k):v.reshape(-1,3) for k,v in self.stock.items()}
        self.lo={i:v.min(0) for i,v in self.local.items()}
        self.hi={i:v.max(0) for i,v in self.local.items()}
        with CATALOG.open(encoding='utf-8-sig',newline='') as f:
            self.catalog={int(r['原版ID']):r for r in csv.DictReader(f)}
        self.objects,self.source,self.tris,_=geometry()
        self.opaque={i:self.objects[i].components() for i in (2,5,7)}
        self.next=max(self.old)+1
        self.added={};self.parts={};self.removed={};self.changed={}
        self.reason={};self.evidence={};self.details=defaultdict(list)

    def touch(self,i,reason):
        if i not in self.changed:
            self.changed[i]=deepcopy(self.old[i])
        self.reason[i]=reason
        return self.changed[i]

    def recolor(self,i,value,reason):
        self.touch(i,reason).find('color').set('hex',value)

    def world_hull(self,i,v,reason):
        p=self.touch(i,reason)
        origin=xml_xyz(p.find('position'));scale=xml_xyz(p.find('scale'))
        raw=(v-origin)@native.rotation(p.find('rotation'))/scale
        vd=p.find('vertexData')
        for key,local in zip(native.PRE,raw):
            for ax,value in zip('xyz',local):
                vd.set(key+ax,native.fmt(value,7))
        q,f=native.mesh(p)
        self.mesh[i]=q[f]

    def transform(self,i,loc,frame,scale,reason,color=None):
        p=self.touch(i,reason)
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore',message='Gimbal lock detected.*',category=UserWarning)
            angle=Rotation.from_matrix(frame).as_euler('YXZ',degrees=True)[[1,0,2]]
        for tag,values in (('position',loc),('rotation',angle),('scale',scale)):
            for axis,v in zip('xyz',values):
                p.find(tag).set(axis,native.fmt(v,7))
        if color is not None:
            p.find('color').set('hex',color)
        self.mesh[i]=meshes({i:p},self.stock)[i]

    def refit(self,i,center,sizes,frame,reason,color=None,key=None):
        p=self.touch(i,reason)
        if key is not None:
            p.set('id',str(key))
        code=int(p.get('id'))
        factor=np.asarray(sizes)/(self.hi[code]-self.lo[code])
        bias=(self.lo[code]+self.hi[code])*.5
        self.transform(i,np.asarray(center)-frame@(bias*factor),frame,factor,reason,color)

    def export(self):
        for i,p in self.old.items():
            if i in self.removed:
                self.ship.remove(p)
            elif i in self.changed:
                j=list(self.ship).index(p)
                self.ship.remove(p);self.ship.insert(j,self.changed[i])
        grouped=defaultdict(list)
        for i,info in self.added.items():
            grouped[info['group']].append(i)
        for name,g in self.groups.items():
            m=[i for i in ids(g) if i not in self.removed]+grouped[name]
            g.set('ids',','.join(map(str,m)))
            if int(g.get('primary','-1')) in self.removed:
                g.set('primary',str(m[0]))
        for index,p in enumerate(self.parts.values(),start=len(self.old)-len(self.removed)):
            self.ship.insert(index,p)
        count=len(self.ship.findall('part'))
        assert count<=LIMIT
        self.ship.set('description','Alaska | 68.81x OBJ | V3.6 stock fittings and edge alignment')
        ET.indent(self.tree)
        self.tree.write(MODEL,encoding='utf-8',xml_declaration=True)
        d=dict(input_sha256=sha256(INPUT.read_bytes()).hexdigest(),model_sha256=sha256(MODEL.read_bytes()).hexdigest(),
               parts=count,input_parts=len(self.old),limit=LIMIT,changed=self.reason,removed=self.removed,
               new=self.added,evidence=self.evidence,details=self.details,source=self.source,
               source_objects={i:self.objects[i].name for i in (2,5,7)},
               added_categories=dict(Counter(r['label'] for r in self.added.values())))
        (D/'Build.json').write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
        print(count,'parts',len(self.changed),'modified',len(self.removed),'removed',len(self.parts),'added')


def hangar(b):
    datum=[(float(z),float(abs(x))) for x,_,z in (
        native.mesh(b.old[1337])[0][0],native.mesh(b.old[1344])[0][4])]
    for i in (1338,1340,1342):
        v=native.mesh(b.old[i])[0]
        for j in (0,1,4,5):
            v[j,0]=np.sign(v[j,0])*np.interp(v[j,2],[q[0] for q in datum],[q[1] for q in datum])
        b.world_hull(i,v,'Align supporting hull with straight hangar outer side')
        b.changed[i].find('color').set('hex',STEEL)
    for i in (1464,1465,1466,1467,1468,1469):
        v=native.mesh(b.old[i])[0]
        for j in (2,3,6,7):
            if v[j,2]<=-9.792+1e-5:
                v[j,1]=9.193
            if v[j,2]<=datum[-1][0]+1e-5 and abs(v[j,0])>9:
                v[j,0]=np.sign(v[j,0])*np.interp(v[j,2],[q[0] for q in datum],[q[1] for q in datum])
            if abs(v[j,2]+9.792)<1e-5 and abs(v[j,0])>9:
                v[j,0]=np.sign(v[j,0])*11.53925
        b.world_hull(i,v,'Snap hangar lower outside corners to hull and neighboring wall')
    b.evidence['hangar']=dict(red_ids=[1338,1340,1342],walls=[1464,1465,1466,1467,1468,1469],
                             stations=datum,y_m=9.193)


def build():
    from radar_v36 import radar
    from edges_v36 import railings, landing_net
    from anchor_v36 import anchor
    b=Revision()
    hangar(b)
    radar(b)
    railings(b)
    landing_net(b)
    anchor(b)
    b.export()


if __name__=='__main__':
    build()
