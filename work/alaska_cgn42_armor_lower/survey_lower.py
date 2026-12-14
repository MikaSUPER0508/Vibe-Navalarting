from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

D = Path(__file__).resolve().parent
PREVIOUS = D.parent/'alaska_cgn42_armor'
SAVES = Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
LIVE = SAVES/'USS CGN-42 Alaska - Armor Box.na'
INPUT = D/'input.na'
ARCHIVE = PREVIOUS/LIVE.name


def parts(path):
    return {int(p.get('instanceId')):p for p in ET.parse(path).findall('ship/part')}


def main():
    old = parts(ARCHIVE)
    for path in [LIVE,SAVES/'USS CGN-42 Alaska.na',SAVES/'USS CGN-42 Alaska A.na']:
        p = parts(path)
        print(path.name,len(p),sha256(path.read_bytes()).hexdigest(),path.stat().st_mtime)
        print('added',sorted(p.keys()-old.keys())[:125],'removed',sorted(old.keys()-p.keys())[:110])
        color = lambda q:q.find('color').get('hex').upper()
        print('changed colors',Counter((color(old[i]),color(q),q.get('id')) for i,q in p.items()
                                      if i in old and color(old[i])!=color(q)))
        count = Counter(color(q) for q in p.values())
        for i,q in p.items():
            if color(q).startswith('FFFF00') or q.get('id') in ('427','428','426','425'):
                print(i,q.get('id'),color(q),q.find('position').attrib,q.find('armor').attrib)
        print('marker and smoke colors',[(rgb,n) for rgb,n in count.items() if rgb in (
            'FFFF00','0000FF','FF0000','00FF00','FFFFFF','FFD700','FFDC00')])


if __name__=='__main__':
    main()
