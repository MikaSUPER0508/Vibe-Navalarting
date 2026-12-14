from pathlib import Path
from collections import Counter,defaultdict
import xml.etree.ElementTree as E
import hashlib
D=Path(__file__).resolve().parent
root=E.parse(D/'input.na').getroot()
ship=root.find('ship')
def color(p):
    c=p.find('color')
    return '' if c is None else c.get('hex','').upper()
def pos(p):
    e=p.find('position')
    return tuple(round(float(e.get(a,'0')),4) for a in 'xyz')
print('META',root.attrib,{k:v for k,v in ship.attrib.items() if 'thumbnail' not in k.lower()},Counter(p.tag for p in ship))
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
print('PAINTS',Counter(map(color,parts.values())).most_common(100))
groups={g.get('hotkey'):set(map(int,filter(None,g.get('ids','').split(',')))) for g in ship.findall('partGroups/group')}
print('GROUPS',[(g.get('hotkey'),g.get('name'),g.get('primary'),len(groups[g.get('hotkey')])) for g in ship.findall('partGroups/group')])
for h in ('FF0000','00FF00','0000FF'):
    found={i:p for i,p in parts.items() if color(p).rstrip('!')==h}
    print('COLOR',h,len(found),Counter((p.get('id'),p.find('armor').get('value') if p.find('armor') is not None else '-') for p in found.values()))
    if not found:continue
    for a in range(3):
        print(min(pos(p)[a] for p in found.values()),max(pos(p)[a] for p in found.values()))
    print('groups',[(k,len(set(found)&s)) for k,s in groups.items()])
    for i,p in list(found.items())[:25]:
        print(i,p.get('id'),color(p),pos(p),[k for k,s in groups.items() if i in s])
print('SHA',hashlib.sha256((D/'input.na').read_bytes()).hexdigest())
