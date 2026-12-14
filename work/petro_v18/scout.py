from pathlib import Path
import collections as c, itertools as it, xml.etree.ElementTree as E
import numpy as np
D=Path('work/petro_v18')
B=D.parent
saves=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
inp=saves/'V17_Bridge_and_Marked_Decks.na'
root=E.parse(inp)
ship=root.find('ship')
by={int(p.get('instanceId')):p for p in ship.findall('part')}
def vec(p,tag='position'):
    return np.array([float(p.find(tag).get(a)) for a in 'xyz'])
def col(p):return p.find('color').get('hex')
if __name__=='__main__':
    for group in ship.findall('./partGroups/group'):
        ids=[int(i) for i in group.get('ids','').split(',') if i]
        print('GROUP',group.get('name'),group.get('hotkey'),len(ids),c.Counter(by[i].get('id') for i in ids if i in by).most_common(12))
    print('TYPES',c.Counter(p.get('id') for p in by.values()))
    for key,parts in it.groupby(sorted(by.values(),key=lambda p:int(p.get('id'))),lambda p:int(p.get('id'))):
        if key in [0,701] or 800<=key<=815: continue
        parts=list(parts)
        if len(parts)<90:
            print(key,len(parts),[(p.get('instanceId'),vec(p).round(3).tolist()) for p in parts])
