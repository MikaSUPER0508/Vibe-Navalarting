from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import csv
import json
import sys
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
V38=D.parent/'alaska_v38'
sys.path.insert(0,str(V38))
from survey_v38 import SAVES, ROOT, Finish, basis, groups, ids, load, meshes, native, np, points, world, xml_xyz, signature
from build_v34 import CATALOG
from build_v35 import DECK, UPPER
from layout import normals, unit

LIVE=SAVES/'USS CGN-42 Alaska.na'
INPUT=D/'input.na'
MODEL=D/'USS CGN-42 Alaska V4.0.na'
STOCK=D/'stock.npz'


def extract_stock():
    import stock_v35
    stock_v35.V34=V38;stock_v35.D=D
    stock_v35.EXTRA=(84,175,217,218,405,801,820,1159,1161,1504,1549)
    stock_v35.extract()


class Ship(Finish):
    def __init__(self):
        self.tree,self.old=load(INPUT);self.ship=self.tree.find('ship');self.groups=groups(self.ship)
        self.stock=np.load(STOCK);self.mesh=meshes(self.old,self.stock)
        self.local={int(k):points(t) for k,t in self.stock.items()}
        self.lo={k:t.min(0) for k,t in self.local.items()};self.hi={k:t.max(0) for k,t in self.local.items()}
        with CATALOG.open(encoding='utf-8-sig',newline='') as f:
            self.catalog={int(r['原版ID']):r for r in csv.DictReader(f)}
        self.next=max(self.old)+1
        self.added={};self.parts={};self.changed={};self.reason={};self.removed={};self.evidence={};self.details=defaultdict(list)

    def elements(self):
        return {i:self.changed.get(i,p) for i,p in self.old.items()} | self.parts

    def save(self):
        for i,p in self.old.items():
            if i in self.changed:
                j=list(self.ship).index(p);self.ship.remove(p);self.ship.insert(j,self.changed[i])
        for name,g in self.groups.items():
            extra=[i for i,r in self.added.items() if r['group']==name]
            if extra:
                g.set('ids',','.join(map(str,ids(g)+extra)))
        for j,p in enumerate(self.parts.values(),start=len(self.old)):
            self.ship.insert(j,p)
        self.ship.set('description','USS CGN-42 Alaska | 68.81x OBJ | V4.0 trim, bow markings and platform railings')
        count=len(self.ship.findall('part'));assert count<=3500
        ET.indent(self.tree);self.tree.write(MODEL,encoding='utf-8',xml_declaration=True)
        data=dict(input_sha256=sha256(INPUT.read_bytes()).hexdigest(),model_sha256=sha256(MODEL.read_bytes()).hexdigest(),
                  input_parts=len(self.old),parts=count,added=self.added,changed=self.reason,details=self.details,evidence=self.evidence)
        (D/'Build.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        print(count,'parts',len(self.added),'added',len(self.changed),'changed')


if __name__=='__main__':
    extract_stock()
