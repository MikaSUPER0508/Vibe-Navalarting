from pathlib import Path
from collections import Counter
import hashlib
import sys
import zipfile
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'petro_v19_windows'))
from study import connected, T, names, ref, M
from probe import clip, read_parts, ng, vec, ROOT, OBJ
from preview import render
from PIL import Image, ImageDraw

SRC = Path('E:/海军素材/模型/彼得罗巴甫洛夫斯克')
BASE = ROOT/'outputs/V19_AA_Bulwarks_and_Bridge_Windows_Type0.na'

def mtl():
    z=zipfile.ZipFile(SRC.with_suffix('.zip'))
    entries=[i for i in z.infolist() if i.filename.endswith(('.obj','.mtl'))]
    print([(i.filename,i.file_size) for i in entries])
    obj=next(i for i in entries if i.filename.endswith('.obj'))
    print('obj hashes',hashlib.sha256(z.read(obj)).hexdigest(),hashlib.sha256(OBJ.read_bytes()).hexdigest())
    s=z.read(next(i for i in entries if i.filename.endswith('.mtl'))).decode('utf-8-sig',errors='replace')
    print('mtl header',s[:800])
    d = {}
    for l in s.splitlines():
        p=l.split()
        if not p:continue
        if p[0]=='newmtl':
            key=p[1];d[key]={}
        elif d:
            d[key][p[0]]=p[1:]
    return d

if __name__=='__main__':
    d=mtl()
    materials=ref['materials'][ref['labels'][:,1]]
    for a in np.unique(names):
        sub=T[names==a]
        if a.startswith('HP'):
            print(a, len(sub),sub.min((0,1)).round(3).tolist(),sub.max((0,1)).round(3).tolist())
            for m,n in Counter(materials[names==a]).most_common():
                print('  ',m,n, d.get(m))
    print('NATIVE current dark parts')
    _,_,by,_=read_parts(BASE)
    for p in by.values():
        b=vec(p)
        if abs(b[0])<7 and 8<b[1]<24 and -1<b[2]<28 and p.find('color').get('hex') in ('000000','101010','111111','030303'):
            print(p.get('instanceId'),p.get('id'),b.round(4))

