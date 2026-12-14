from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import json
import sys

D=Path(__file__).resolve().parent
V35=D.parent/'alaska_v35'
sys.path.insert(0,str(V35))
from survey_v35 import geometry, groups, ids, load, meshes, native, np, xml_xyz, Image, ImageDraw, ROOT
from survey_v34 import bytes_color, render_view
from check_v34 import signature, points, world
from layout import normals, unit

INPUT=D/'input.na'
MODEL=D/'Alaska_Hull_V3.6.na'
STOCK=V35/'stock.npz'


def headings(p):
    return [p.get('id'),p.find('color').get('hex'),xml_xyz(p.find('position')),xml_xyz(p.find('rotation')),xml_xyz(p.find('scale'))]


def scan():
    inp,parts=load(INPUT)
    _,baseline=load(V35/'Alaska_Hull_V3.5.na')
    stock=np.load(STOCK)
    ms=meshes(parts,stock)
    group=groups(inp.find('ship'))
    digest=sha256(INPUT.read_bytes()).hexdigest()
    print('input',len(parts),digest,'meshes',len(ms))
    with (D/'Survey.txt').open('w',encoding='utf-8') as out:
        def log(*a): print(*a,file=out)
        log('input',len(parts),digest)
        for k,g in group.items(): log(k,len(ids(g)))
        for i in [1337,1338,1340,1342,1344,1346,1464,1465,1466,1467,1468,1469,1470,1471,1472,1485,1486,2147,2148,2149,2150]:
            p=parts[i];u=points(ms[i]);log(i,headings(p),'bounds',u.min(0),u.max(0));
            if p.get('id')=='701':
                log(native.mesh(p)[0]);log('prior diff',np.linalg.norm(native.mesh(p)[0]-native.mesh(baseline[i])[0],axis=1))
        for i,p in parts.items():
            code=int(p.get('id')); col=p.find('color').get('hex');
            if code in {*range(800,816),*range(1285,1293)} or i in range(2548,2586) or col in ('0000FF','0094FF','0000FFFF'):
                u=points(ms[i])
                if code in range(1285,1293):
                    local=stock[str(code)].reshape(-1,3);ends=np.array([[0,0,local[:,2].min()],[0,0,local[:,2].max()]])
                    log('rail',i,headings(p),world(p,ends).round(5).tolist())
                else:
                    log('other',i,headings(p),'bounds',u.min(0).round(5),u.max(0).round(5))
        o,s,t,_=geometry()
        for i in (12,13,14,15,68,70,166,167,251,252,253,254,306,307,342,343,411,412):
            k=o[7];v=points(k.vertices[k.faces[k.components()[i]]]);log('source',i,len(v),v.min(0).round(5),v.max(0).round(5))
            if i in (68,70):
                centers=[]
                for z in np.arange(v[:,2].min(),v[:,2].max()+.3,.65):
                    q=v[abs(v[:,2]-z)<.32]
                    if len(q): centers.append(((q.min(0)+q.max(0))*.5).round(4).tolist())
                log('chain',centers)
    cloud=np.concatenate(list(ms.values()));colors=np.concatenate([np.tile(bytes_color(parts[i]),(len(t),1)) for i,t in ms.items()])
    for name,eye,center,half,scale in [
        ('anchor_input',[.35,.70,.55],[0,10.8,95],[15,8.5],28),
        ('hangar_input',[1,.25,-.5],[0,11,-27],[22,9],23),
        ('radar_input',[.82,.26,.78],[0,20,19],[10,5.5],37),
    ]:
        render_view(cloud,colors,np.array(eye),np.array(center),half,scale).save(D/f'{name}.png')


if __name__=='__main__':
    scan()
