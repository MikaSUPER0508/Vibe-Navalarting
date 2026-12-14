from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
import xml.etree.ElementTree as ET

from survey_v37 import D, INPUT, MODEL, geometry, groups, ids, load, meshes, native, np, points, world, xml_xyz
from build_v36 import Revision
from build_v35 import CATALOG, DECK, UPPER, STEEL, basis, yaw
from layout import unit, normals

LIMIT=3000
STOCK=D/'stock.npz'


class Finish(Revision):
    def __init__(self):
        self.tree,self.old=load(INPUT)
        self.ship=self.tree.find('ship');self.groups=groups(self.ship)
        self.stock=np.load(STOCK);self.mesh=meshes(self.old,self.stock)
        self.local={int(k):v.reshape(-1,3) for k,v in self.stock.items()}
        self.lo={k:v.min(0) for k,v in self.local.items()}
        self.hi={k:v.max(0) for k,v in self.local.items()}
        with CATALOG.open(encoding='utf-8-sig',newline='') as f:
            self.catalog={int(r['原版ID']):r for r in csv.DictReader(f)}
        self.objects,self.source,self.tris,_=geometry()
        self.opaque={i:self.objects[i].components() for i in (2,5,7,53)}
        self.next=max(self.old)+1
        self.added={};self.parts={};self.removed={};self.changed={}
        self.reason={};self.evidence={};self.details=defaultdict(list)

    def add_fit(self,code,label,center,size,frame=None,source=None,color=STEEL,group=UPPER,physics=False):
        return self.fit(code,label,center,size,frame,source=source,color=color,group=group,physics=physics)

    def complete_count(self,options):
        need=LIMIT-len(self.old)+len(self.removed)-len(self.parts)
        choices={0:()}
        for j,(count,_) in enumerate(options):
            for used,selected in sorted(choices.items(),reverse=True):
                if used+count<=need and used+count not in choices:
                    choices[used+count]=(*selected,j)
        assert need in choices,(need,max(choices))
        for j in choices[need]:
            count,apply=options[j]
            before=len(self.parts);apply()
            assert len(self.parts)-before==count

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
            members=[i for i in ids(g) if i not in self.removed]+grouped[name]
            g.set('ids',','.join(map(str,members)))
            if int(g.get('primary','-1')) in self.removed:
                g.set('primary',str(members[0]))
        for j,p in enumerate(self.parts.values(),start=len(self.old)-len(self.removed)):
            self.ship.insert(j,p)
        count=len(self.ship.findall('part'));assert count==LIMIT
        self.ship.set('description','Alaska | 68.81x OBJ | V3.7 edge rails and deckhouse fittings')
        ET.indent(self.tree)
        self.tree.write(MODEL,encoding='utf-8',xml_declaration=True)
        d=dict(input_sha256=sha256(INPUT.read_bytes()).hexdigest(),model_sha256=sha256(MODEL.read_bytes()).hexdigest(),
               input_parts=len(self.old),parts=count,limit=LIMIT,changed=self.reason,removed=self.removed,
               added=self.added,evidence=self.evidence,details=self.details,source=self.source,
               source_objects={i:self.objects[i].name for i in (2,5,7,53)},
               categories=dict(Counter(x['label'] for x in self.added.values())))
        (D/'Build.json').write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
        print(f'{count} parts / {len(self.parts)} added / {len(self.removed)} removed / {len(self.changed)} adjusted')
        print(d['categories'])


def fit_radar(b):
    i=1486
    p,_=native.mesh(b.old[i]);v=p.copy()
    fore=float(np.mean(abs(p[:4,0])))
    v[:4,0]=np.sign(v[:4,0])*fore
    b.world_hull(i,v,'Make each forward radar shoulder a planar vertical chamfer')
    face_data=[]
    for rid,side,select in ((2147,1,slice(6,8)),(1798,-1,slice(4,6))):
        shell=b.mesh[i][select];n=unit(normals(shell).sum(0));frame=basis(n)
        assert abs(n[1])<.00001
        old=b.old[rid];scale=xml_xyz(old.find('scale'));origin=xml_xyz(old.find('position'))
        point=origin+n*((shell[0,0]-origin)@n)
        # Flush the native flange. The integral face and weather seal remain visible.
        loc=point+n*(-.027*scale[2])
        b.transform(rid,loc,frame,scale,'Set original SPY-1 normal against the new planar shoulder')
        face_data.append(dict(id=rid,side=side,face_indices=[select.start,select.stop],normal=n.tolist()))
    b.evidence['radar']=dict(support=i,new_half_width_m=fore,faces=face_data)


def build():
    from rails_v37 import rail_completion, incline_net
    from walls_v37 import doors, bridge, flight_step, hangar_details
    from equipment_v37 import ladders, aerials, lockers, deck_fittings, optional_details
    from hydro_v37 import tune
    b=Finish()
    fit_radar(b)
    rail_completion(b)
    incline_net(b)
    doors(b)
    bridge(b)
    flight_step(b)
    hangar_details(b)
    lockers(b)
    ladders(b)
    aerials(b)
    deck_fittings(b)
    print('Primary features',len(b.parts),len(b.removed),len(b.old)-len(b.removed)+len(b.parts))
    b.complete_count(optional_details(b))
    tune(b)
    b.export()


if __name__=='__main__':
    build()
