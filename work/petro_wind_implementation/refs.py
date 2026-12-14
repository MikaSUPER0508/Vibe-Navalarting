import xml.etree.ElementTree as ET
import json
from pathlib import Path
from collections import Counter
from hashlib import sha256

D=Path(__file__).resolve().parent
ss=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'

def store(path):
    ship=ET.parse(path).find('ship')
    parts={int(p.get('instanceId')):p for p in ship.findall('part')}
    print(path.name,len(parts),sha256(path.read_bytes()).hexdigest(),Counter(p.get('id') for p in parts.values()).most_common(9))
    return parts

p=store(D/'inputs_exact'/'Project.24 Vasily Mikhailovich Altfater.na')
q=store(ss/'HMS Invincible.na')
def vec(el):return tuple(round(float(el.get(a)),4) for a in 'xyz')

for n,e in p.items():
    if e.get('id')=='1669':
        d=json.loads(e.findtext('./advancedHullDesign/payload'))
        shape=d['shape']
        rings=shape['rings']; cols=shape['columns']
        corner=[(sum(v['circumferentialCorner'] for v in r['points']),sum(v['longitudinalCorner'] for v in r['points'])) for r in rings]
        print('1669',n,'P',vec(e.find('position')),'R',vec(e.find('rotation')),'axis',shape['axisScale'],'Rings',len(rings),'Cols',len(cols),'corners',Counter(corner),'cols',Counter(k['semantic'] for k in cols))
for k in [2538,2539,2562,2563,2564,2609,2610,2627,2816]:
    e=q[k]
    print('0',k,vec(e.find('position')),vec(e.find('rotation')),vec(e.find('scale')),e.find('data').attrib)

