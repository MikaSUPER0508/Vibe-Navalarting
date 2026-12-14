from pathlib import Path
import sys
D=Path(__file__).resolve().parent
ROOT=D.parents[1]
sys.path.insert(0,str(D.parent/'petro_v24_masts'))
from inspect_v24 import *
D=Path(__file__).resolve().parent
CUR=LIVE.with_name('Petropavlovsk_V24.1_Masts_and_Railings.na')
OUT=ROOT/'outputs/Petropavlovsk_V25_Mast_Details_and_708_Rails.na'
BASE=D/'v24_1.na'
if __name__=='__main__':
    if not BASE.exists():
        with BASE.open('xb') as f:f.write(CUR.read_bytes())
    assert fp(BASE)==fp(CUR)
    o=read_parts(ROOT/'outputs/Petropavlovsk_V24_Masts_and_Railings.na')[2]
    _,_,b,g=read_parts(BASE)
    print('BASE',len(b),fp(BASE))
    print('DEL',sorted(o.keys()-b.keys()))
    for i in b:
        if i not in o or signature(b[i])!=signature(o[i]):
            p=b[i]
            print('IN',i,p.get('id'),col(p),vec(p).round(6),vec(p,'rotation').round(4),vec(p,'scale').round(4))
    for i,p in b.items():
        ids={708,826,827,*range(355,364),*range(1090,1095)}
        if int(p.get('id')) in ids:print('STOCK',i,p.get('id'),col(p),vec(p).round(5),vec(p,'rotation').round(4),vec(p,'scale').round(4))
    for i in (i for i,p in b.items() if p.get('id')=='708'):
        pos=vec(b[i]);print('RAILS NEAR',i)
        for j,p in b.items():
            if not 795<=int(p.get('id'))<=830:continue
            pt=vec(p)
            if np.linalg.norm(pt-pos)<4.1:
                print(j,p.get('id'),col(p),pt.round(5),vec(p,'rotation').round(4),vec(p,'scale').round(5))

