from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import numpy as np

HERE = Path(__file__).resolve().parent
WORK = HERE.parent.parent
sys.path.insert(0, str(WORK/'schlieffen_v4'))
sys.path.insert(0, str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
from sections import components
from native_geometry import mesh


def trace_source():
    src = np.load(WORK/'schlieffen_v17_upper/reference.npz')
    for key in src:
        if 'midback' not in key:
            continue
        for j,tri in enumerate(components(src[key])):
            v=tri.reshape(-1,3)
            lo,hi=v.min(0),v.max(0)
            if 6.9<lo[0]<9.8 and -19<lo[2]<-12 and hi[1]>7.8 and lo[1]<13:
                print('base', key.split('__')[-1], j,len(tri),lo.round(3),hi.round(3))
            if key.endswith('__28') and j in [959,979,981,1006,1011,1013,1016,1018]:
                print('arm',j, np.unique(v.round(3),axis=0).tolist())


def trace_save():
    ship = ET.parse(HERE.parent/'input_V23.na').find('ship')
    groups={g.get('hotkey'):set(map(int,g.get('ids').split(','))) for g in ship.findall('partGroups/group')}
    for p in ship.findall('part'):
        i=int(p.get('instanceId'))
        if i not in groups['0']:
            continue
        xyz=np.array([float(p.find('position').get(s)) for s in 'xyz'])
        x,y,z=xyz
        model=mesh(p)
        if not model:
            continue
        v,_=model
        lo,hi=v.min(0),v.max(0)
        if (hi[0]>6.8 and lo[0]<9.4 and hi[2]>-18 and lo[2]<-13.5 and lo[1]<20 and hi[1]>8) or (hi[0]>3 and lo[0]>1.2 and lo[2]<-10 and hi[2]>-5 and hi[1]>12 and lo[1]<19):
            print('existing',i,p.get('id'),p.find('color').get('hex'),lo.round(3),hi.round(3))


if __name__=='__main__':
    trace_source()
    trace_save()
