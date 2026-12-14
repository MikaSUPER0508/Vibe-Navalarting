import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy, scipy, PIL
root = Path.home()
with zipfile.ZipFile(root / 'Downloads' / '夏威夷.zip', metadata_encoding='gbk') as z:
    o = next(e for e in z.namelist() if e.lower().endswith('.obj'))
    print(ascii(o), z.getinfo(o).file_size)
    with z.open(o) as f:
        lines = list(f)
    print(lines[:7], Counter(l.split(maxsplit=1)[0] for l in lines if l.strip()))
    for l in lines:
        if l.startswith((b'o ', b'g ')):
            print(l.strip().decode('utf-8', errors='replace'))
            if b'_12' in l: break
for p in (root / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves').glob('*cruiser hull*.na'):
    e = ET.parse(p).getroot()
    ship = e.find('ship')
    print(p.name, len(ship.findall('part')), Counter(i.get('id') for i in ship.findall('part')).most_common(22), [i.tag for i in e], [i.tag for i in ship if i.tag != 'part'][:50])
    for g in e.findall('.//partGroups/group'):
        print({k: (len(v.split(',')) if k=='ids' else v) for k,v in g.attrib.items()})
