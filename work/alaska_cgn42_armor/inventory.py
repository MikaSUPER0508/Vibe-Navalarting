from pathlib import Path
from hashlib import sha256
from collections import Counter
from xml.etree import ElementTree as ET

D = Path(__file__).resolve().parent
SAVES = Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
LIVE = SAVES/'USS CGN-42 Alaska.na'
INPUT = D/'input.na'


def main():
    data = LIVE.read_bytes()
    if not INPUT.exists():
        INPUT.write_bytes(data)
    assert INPUT.read_bytes()==data
    base = D.parent/'alaska_cgn42_skin'/'USS CGN-42 Alaska V4.3.na'
    i0 = {int(q.get('instanceId')):q for q in ET.parse(base).findall('ship/part')}
    for path in (INPUT,SAVES/'USS CGN-42 Alaska A.na',SAVES/'USS CGN-42 Alaska 1985.na'):
        doc = ET.parse(path)
        parts = {int(q.get('instanceId')):q for q in doc.findall('ship/part')}
        links = {}
        for g in doc.findall('ship/partGroups/group'):
            for i in (g.get('ids') or '').split(','):
                if i:
                    links.setdefault(int(i),[]).append(g.get('name'))
        white = 0
        print(path.name,len(parts),sha256(path.read_bytes()).hexdigest(),flush=True)
        print([(g.get('name'),len((g.get('ids') or '').split(','))) for g in doc.findall('ship/partGroups/group')])
        for i,q in parts.items():
            color = q.find('color').get('hex')
            if color.upper().replace('!','') in ('FFFFFF','FFFFFFFF') or q.get('id')=='249':
                white += color.startswith('FFFFFF')
                print(i,q.get('id'),color,q.find('armor').get('value'),q.find('position').attrib,links.get(i),
                      i0[i].find('color').get('hex') if i in i0 else '-')
        print('white count',white,'extra IDs',len(parts.keys()-i0.keys()),'missing',len(i0.keys()-parts.keys()))
        structures = {i:q for i,q in parts.items() if q.get('id') in ('0','5','701')}
        print('structure palette',Counter((q.find('color').get('hex'),q.find('armor').get('value'))
                                          for q in structures.values()))
        print('shell changes',[(i,q.find('color').get('hex'),i0[i].find('color').get('hex'))
                              for i,q in structures.items() if i in i0 and q.find('color').get('hex')!=i0[i].find('color').get('hex')][:110])
        print('children',[(e.tag,len(e)) for e in doc.getroot()],Counter(e.tag for q in parts.values() for e in q))


if __name__=='__main__':
    main()
