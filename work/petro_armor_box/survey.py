from pathlib import Path
import sys
import json
import hashlib
from collections import Counter,defaultdict
from copy import deepcopy
import xml.etree.ElementTree as E
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import native_geometry as ng
def parse(path):
    ship=E.parse(path).getroot().find('ship')
    return ship,{int(p.get('instanceId')):p for p in ship.findall('part')}
def col(p):return p.find('color').get('hex','').upper()
def vec(p,tag='position'):
    d=p.find(tag)
    return np.array([float(d.get(k)) for k in 'xyz'])
def hf(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def attrs(p):
    return [(e.tag,dict(e.attrib)) for e in p]
if __name__=='__main__':
    for filename in ('input.na','example.na','../petro_armor_extract/input.na','../../outputs/Petropavlovsk_ARMORTEST_Red_Green_Hull.na'):
        path=D/filename
        ship,pp=parse(path)
        print('FILE',filename,len(pp),hf(path),Counter(col(p) for p in pp.values()).most_common(15))
        print('ROOT',[(k,len(v)) for k,v in ship.attrib.items()])
        if filename.startswith('..'):continue
        for g in ship.findall('./partGroups/group'):
            print('group',g.get('hotkey'),g.get('name').encode('unicode_escape'),g.get('primary'),len(g.get('ids').split(',')))
        for c in sorted(set(col(p) for p in pp.values())):
            sel={i:p for i,p in pp.items() if col(p)==c}
            print('c',c,len(sel),'armor',Counter(p.find('armor').get('value') for p in sel.values()),'type',Counter(p.get('id') for p in sel.values()))
            for i,p in list(sel.items())[:(30 if c not in ('FF0000','00FF00') else 4)]:
                va,_=ng.mesh(p)
                print(i,c,vec(p).round(5),va.min(0).round(5),va.max(0).round(5),ng.volume(va,ng.F))
                if c not in ('FF0000','00FF00') and len(sel)<16:
                    print(p.attrib,attrs(p),va.round(6).tolist())
    u,p=parse(D/'input.na');v,o=parse(D/'../../outputs/Petropavlovsk_ARMORTEST_Red_Green_Hull.na')
    print('INPUT DIFF','missing',Counter(col(o[i]) for i in o.keys()-p.keys()),'added',Counter(col(p[i]) for i in p.keys()-o.keys()))
    print('color changed',Counter((col(o[i]),col(p[i])) for i in p.keys()&o.keys() if col(o[i])!=col(p[i])))
