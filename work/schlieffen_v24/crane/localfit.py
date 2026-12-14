from pathlib import Path
import sys
import numpy as np
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
WORK=HERE.parent.parent
sys.path[:0]=[str(WORK/'schlieffen_v4'),str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts')]
from sections import components
from native_geometry import mesh,rotation

ORIGIN=np.array([7.50,-13.92])
DIR=np.array([-.357,.934]);DIR=DIR/np.linalg.norm(DIR)
SIDE=np.array([DIR[1],-DIR[0]])

def loc(v):
    t=v[...,[0,2]]-ORIGIN
    return np.stack([t@SIDE,v[...,1],t@DIR],axis=-1)

def candidates():
    z=np.load(WORK/'schlieffen_v17_upper/reference.npz')
    for key in z.files:
        if 'midback' not in key:continue
        for j,a in enumerate(components(z[key])):
            u=loc(a.reshape(-1,3));lo=u.min(0);hi=u.max(0)
            if lo[0]<-2.7 or hi[0]>2.7 or lo[1]<7.70 or hi[1]>22 or lo[2]<-3.8 or hi[2]>25:continue
            yield int(key.split('__')[-1]),j,a,u,lo,hi

def check_src():
    for m,j,a,u,lo,hi in candidates():
        if hi[2]-lo[2]>4.5 or (hi[2]<7 and len(a)>40) or (hi[2]>12 and len(a)>10):
            print('OBJ',m,j,len(a),'lo',lo.round(2),'hi',hi.round(2),'xyz',a.min((0,1)).round(2),a.max((0,1)).round(2))

def check_base(save):
    s=ET.parse(save).find('ship'); ps={int(p.attrib['instanceId']):p for p in s.findall('part')}
    groups={g.get('hotkey'):set(map(int,g.get('ids').split(','))) for g in s.findall('partGroups/group')}
    print([(g.get('hotkey'),g.get('name'),len(groups[g.get('hotkey')])) for g in s.findall('partGroups/group')]); print('original maxId', max(ps))
    for i,p in ps.items():
        a=mesh(p)
        if a is None:continue
        u=loc(a[0]);lo=u.min(0);hi=u.max(0)
        if lo[0]<-3 or hi[0]>3 or lo[1]<7.0 or hi[1]>22 or lo[2]<-5 or hi[2]>24:continue
        if hi[2]>2 and hi[1]<12.33:continue
        print('V23',i,p.get('id'),p.find('color').attrib, list(k for k,w in groups.items() if i in w), 'lo',lo.round(2),'hi',hi.round(2),'xyz',a[0].min(0).round(2),a[0].max(0).round(2))

if __name__=='__main__':
    if 'source' in sys.argv:check_src()
    if 'base' in sys.argv:check_base(HERE.parent/'input_V23.na')
