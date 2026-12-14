from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

from inventory import D, INPUT, LIVE
sys.path.insert(0,str(D.parent/'alaska_cgn42_rails'))
from upgrade import STOCK, LIMIT, model, native, np, ids, load, mass_table, rows, as_report
from scipy.spatial.transform import Rotation
import trim

MODEL = D/'USS CGN-42 Alaska - Armor Box.na'
BASE_PAINT = D.parent/'alaska_cgn42_skin'/'USS CGN-42 Alaska V4.3.na'
MARKER = 'D2CDC0'
THICKNESS = .200
LAP = .035
LAUNCH = (18.407,35.)
HIGH = np.array([0,1,4,5])
LOW = np.array([2,3,6,7])
RIGHT = np.array([0,2,4,6])
LEFT = np.array([1,3,5,7])
FRONT = np.array([0,1,2,3])
REAR = np.array([4,5,6,7])


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def finish_frame(v,kind):
    if kind=='side':
        # X tracks the thin direction locally, including the existing taper.
        face = v[[0,2,4,6]]
        azimuth = face[:2].mean(0)-face[2:].mean(0)
        up = (face[0]+face[2]-face[1]-face[3])*.5
        z = azimuth/np.linalg.norm(azimuth)
        x = np.cross(up,z)
        x /= np.linalg.norm(x)
        return np.column_stack((x,np.cross(z,x),z))
    if kind in ('roof','floor'):
        z = v[FRONT].mean(0)-v[REAR].mean(0)
        z /= np.linalg.norm(z)
        x = np.array([1.,0.,0.])-z[0]*z
        x /= np.linalg.norm(x)
        return np.column_stack((x,np.cross(z,x),z))
    return np.eye(3)


def part_at(template,i,v,armor,kind,color):
    p = deepcopy(template)
    p.set('instanceId',str(i))
    center = v.mean(0)
    R = finish_frame(v,kind)
    angles = Rotation.from_matrix(R).as_euler('YXZ',degrees=True)[[1,0,2]]
    for tag, values in [('position',center),('rotation',angles),('scale',(1.,1.,1.))]:
        for k,value in zip('xyz',values):
            p.find(tag).set(k,native.fmt(value,8))
    node = p.find('vertexData')
    node.set('sym','None')
    for key,loc in zip(native.PRE,(v-center)@R):
        for k,value in zip('xyz',loc):
            node.set(key+k,native.fmt(value,8))
    p.find('color').attrib.clear()
    p.find('color').attrib.update(color)
    p.find('armor').set('value',str(armor))
    assert p.get('ignorePhysics') is None
    decoded,f = native.mesh(p)
    assert np.max(abs(decoded-v))<1e-6
    assert native.volume(decoded,f)>1e-4
    return p


def shrink(q,x):
    v = q.copy()
    v[:,0] -= np.sign(v[:,0])*x
    return v


def lateral(v,side):
    outside,inside = (RIGHT,LEFT) if side>0 else (LEFT,RIGHT)
    q = v.copy()
    q[inside] = v[outside]-[side*THICKNESS,0.,0.]
    return q


def decks(v,roof):
    edge,opp = (HIGH,LOW) if roof else (LOW,HIGH)
    a,c = v[edge],v[opp]
    f = THICKNESS/abs(c[:,1]-a[:,1])
    assert np.all((0<f)&(f<1))
    q = v.copy()
    q[edge] = shrink(a,THICKNESS)
    q[opp] = shrink(a+(c-a)*f[:,None],THICKNESS-LAP)
    return q


def bulkhead(v,fore):
    end,inner = (FRONT,REAR) if fore else (REAR,FRONT)
    a,c = v[end],v[inner]
    f = THICKNESS/abs(c[:,2]-a[:,2])
    assert np.all((0<f)&(f<1))
    q = v.copy()
    q[end] = shrink(a,THICKNESS)
    q[inner] = shrink(a+(c-a)*f[:,None],THICKNESS-LAP)
    return q


def matching_panels(b):
    key = [i for i in ids(b.groups['Topsides']) if b.old[i].get('id')=='701'
           and b.old[i].find('color').get('hex')==MARKER]
    assert len(key)==64
    for k,col in enumerate(sorted(key)[::2]):
        assert col+1 in key
        lo,hi = (native.mesh(b.old[i])[0] for i in (col,col+1))
        assert np.max(np.linalg.norm(lo[HIGH]-hi[LOW],axis=1))<.001
        yield k,col,lo,hi


def grade(z):
    if LAUNCH[0]<z<LAUNCH[1]:
        return 200
    if -44.011<z<53.665:
        return 175
    return 152


def set_box(b,ref):
    bands = list(matching_panels(b))

    def put(i,v,arm,kind,meta,reuse=False):
        if kind=='side':
            old = ref[i]
            assert old.get('id')=='701' and old.find('color').get('hex')=='777C7A'
            paint = dict(old.find('color').attrib)
        else:
            paint = {'hex':'646C70','gloss':'0'}
        idx = i if reuse else b.next
        q = part_at(b.old[i],idx,v,arm,kind,paint)
        if reuse:
            b.changed[i] = q
            b.reason[i] = 'Replace marked hull slab with its armoured starboard skin'
        else:
            b.parts[idx] = q
            b.added[idx] = dict(group='Topsides',kind=kind,parent=i,armor=arm,**meta)
            b.next += 1
        return idx

    for k,i,lo,hi in bands:
        z = (lo[FRONT,2].mean()+lo[REAR,2].mean())*.5
        a = grade(z)
        x = dict(z_lo=float(lo[REAR,2].mean()),z_hi=float(lo[FRONT,2].mean()),armor=a,lower=i,upper=i+1)
        sides = {}
        for name,idx,v in [('lower',i,lo),('upper',i+1,hi)]:
            sides[name] = [put(idx,lateral(v,s),a,'side',dict(side=s,band=k,tier=name),s>0)
                           for s in (-1,1)]
        roof = put(i+1,decks(hi,True),a,'roof',dict(band=k))
        floor = put(i,decks(lo,False),a,'floor',dict(band=k))
        endings = []
        for fore,sign in ((False,-1),(True,1)):
            outside_end = k==(len(bands)-1 if fore else 0)
            launcher_end = a==200 and (k+sign<0 or k+sign>=len(bands)
                           or grade(bands[k+sign][2][:,2].mean())!=200)
            if not (outside_end or launcher_end):
                continue
            name = 'box' if outside_end else 'launcher cell'
            for idx,v in ((i,lo),(i+1,hi)):
                endings.append(put(idx,bulkhead(v,fore),a,'bulkhead',
                                   dict(band=k,end=name,fore=fore,tier='lower' if idx==i else 'upper')))
        b.details['bands'].append(dict(**x,sides=sides,roof=roof,floor=floor,bulkheads=endings))


def write_model(b):
    for i,p in b.old.items():
        if i in b.changed:
            j = list(b.ship).index(p)
            b.ship.remove(p)
            b.ship.insert(j,b.changed[i])
    for j,p in enumerate(b.parts.values(),len(b.old)):
        b.ship.insert(j,p)
    hull = b.groups['Topsides']
    hull.set('ids',','.join(map(str,ids(hull)+list(b.parts))))
    b.ship.set('description','USS CGN-42 Alaska | Hull armour box 152 - 200 mm')
    import xml.etree.ElementTree as ET
    ET.indent(b.tree)
    b.tree.write(MODEL,encoding='utf-8',xml_declaration=True)


def build():
    model.INPUT,model.STOCK = INPUT,STOCK
    trim.D = D
    b = model.Ship()
    _,ref = load(BASE_PAINT)
    set_box(b,ref)
    parts = b.elements()
    spec = mass_table(parts)
    hydro = dict(before=as_report(rows(b.old,spec,[])),after=as_report(rows(parts,spec,[])))
    assert len(parts)<=LIMIT
    write_model(b)
    info = dict(input_sha256=digest(INPUT),sha256=digest(MODEL),source=str(LIVE),
                input_parts=len(b.old),parts=len(parts),changed=b.reason,added=b.added,
                bands=b.details['bands'],hydro=hydro)
    (D/'Build.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
    print(info['parts'],'parts',len(b.parts),'new',len(b.changed),'replaced')
    print(json.dumps(hydro))


if __name__=='__main__':
    build()
