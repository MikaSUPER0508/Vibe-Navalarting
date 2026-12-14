from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from hashlib import sha256
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'petro_wind_study'))
from fit_cap import ROOT,read_parts,ng

BASE=ROOT/'outputs/Petropavlovsk_V21_Wind_Deflector.na'
LIVE=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V21_Wind_Deflector.na'
s=lambda p:[(k.tag,sorted(k.attrib.items()),(k.text or '').strip()) for k in p.iter()]

if __name__=='__main__':
    b=LIVE.read_bytes()
    (D/'user_v21_snapshot.na').write_bytes(b)
    _,old,a,og=read_parts(BASE)
    _,new,n,gg=read_parts(LIVE)
    print('SHA',sha256(b).hexdigest(),len(a),len(n),'missing',set(a)-set(n),'added',set(n)-set(a),'groupschanged',[k for k in gg if gg[k]!=og.get(k)])
    diff=[i for i in a.keys()&n.keys() if s(a[i])!=s(n[i])]
    print('diff',len(diff),diff[:300])
    for i in diff[:80]:
        print('diff',i,a[i].get('id'),n[i].get('id'),a[i].find('color').attrib,n[i].find('color').attrib)
        if i>17580 and i<17980 and all(p.get('id') in ('701','0') for p in (a[i],n[i])):
            print([(v.min(0).round(4).tolist(),v.max(0).round(4).tolist()) for p in (a[i],n[i]) for v in [ng.mesh(p)[0]]])
    for i,p in n.items():
        if p.get('id') in ('701','0'):
            col=p.find('color').get('hex')
            if col[:6].upper() in ('FFFF00','00FF00','FF0000','ED1C24','FFF200','22B14C'):
                position=[float(p.find('position').get(k)) for k in 'xyz']
                if position[1]>10:print('marked',i,p.get('id'),col,position)

