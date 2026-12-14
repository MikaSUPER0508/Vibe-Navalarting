import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'955A_v10'),str(HERE.parent/'955A_v8')]
from build_v10 import CANDIDATE as V10
from build_v8 import Ship,digest,read,triangles_for
from build_v4 import MANAGED,Source
from core import world
from details import Surface
from sail_curve import evaluate,mesh_read
from physics import advanced

BASE=HERE/'Input_VMF.na'
REF=Path(json.loads((HERE.parent/'955A_v5/Build.json').read_text('utf-8'))['reference'])


def grouped(path):
    new,live=read(BASE)
    old,groups=read(V10)
    assert all(new[i].get('id')==p.get('id') for i,p in old.items())
    assert all(set(ids)==set(groups[label]) for label,ids in live.items())
    additions=sorted(set(new)-set(old))
    groups['Player additions'].extend(additions)
    tree=ET.parse(BASE)
    ship=tree.find('ship')
    ship.remove(ship.find('partGroups'))
    panel=ET.SubElement(ship,'partGroups')
    for name,ids in groups.items():
        ET.SubElement(panel,'group',name=name,primary=str(ids[0]),hotkey='-1',ids=','.join(map(str,ids)))
    tree.write(path,encoding='utf-8',xml_declaration=True)
    return Ship(path,excluded=set(),description='955A V11 | aft sail / propulsion and ballast')


def half_widths(tri,z,y):
    surface=Surface(tri,0,1)
    return np.array([[surface.outward(col,row,default=0.) for col in z] for row in y])


def run():
    s=grouped(HERE/'Grouped_VMF.na')
    p,_=read(BASE)
    src=Source(REF)
    source=src.components('Sail_Submerged')[0]
    evaluate(BASE,HERE/'BeforeSail.txt',MANAGED)
    i,v,f,n=mesh_read(HERE/'BeforeSail.txt')
    old=world(p[i],v[f])
    hull=triangles_for(s,'Main hull','Round hull')
    deck=Surface(hull)
    z=np.r_[np.linspace(23.9,28,83),np.linspace(28.1,34.2,62)]
    y=np.arange(7.85,11.82,.023)
    measured=half_widths(old,z,y)
    target=half_widths(source,z,y)
    e=measured-target
    valid=(y[:,None]>np.array([deck.outward(col,0) for col in z])[None,:]) & (measured+target>.005)
    chosen=np.column_stack(np.where(valid))
    greatest=sorted([(float(e[k,j]),float(z[j]),float(y[k]),float(measured[k,j]),float(target[k,j]))
                     for k,j in chosen],reverse=True)
    print('Bounds source:',source.min((0,1)),source.max((0,1)))
    print('Bounds baseline:',old.min((0,1)),old.max((0,1)))
    print('outward errors p95/max:',np.percentile(e[valid],95),e[valid].max())
    for a in greatest[:12]:
        print('outside, Z, Y, save, OBJ:',a)
    for yi in np.linspace(8.2,11.7,15):
        a1=source[(source[:,:,1].min(1)<yi)&(source[:,:,1].max(1)>=yi)]
        a2=old[(old[:,:,1].min(1)<yi)&(old[:,:,1].max(1)>=yi)]
        if len(a1) and len(a2):
            from core import section
            print('trailing edge',round(float(yi),3),*[round(float(section(t,1,yi,[2,0])[:,:,0].min()),4) for t in (a1,a2)])
    print('advanced volume and mass',advanced(BASE))
    np.savez_compressed(HERE/'Survey.npz',z=z,y=y,target=target,baseline=measured,valid=valid)


if __name__=='__main__':
    run()
