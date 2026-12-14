from pathlib import Path
import sys

from survey_lower import D, PREVIOUS, INPUT, LIVE, ARCHIVE
sys.path.insert(0,str(PREVIOUS))
from armor_box import (
    FRONT, HIGH, LEFT, LOW, REAR, RIGHT, STOCK, bulkhead, decks, digest, ids,
    json, lateral, load, model, native, np, part_at, rows, as_report, mass_table,
)
from upgrade import ET
import trim

MODEL = D/'USS CGN-42 Alaska - Lower Armor.na'
YELLOW = {874,895,916,937}
GRADE = {1:None,2:140,3:140,4:100}
STATIONS = ('Waterline','Waterline lower','Underwater hull','Underwater hull')
SMOKE_T = .152
SMOKE_CLEARANCE = .100
SMOKE_ID = 651
UPPER_LAP = .045


def add_part(b,v,grade,template,kind,group,paint,info,reuse=False):
    i = template if reuse else b.next
    p = part_at(b.old[template],i,v,grade,kind,paint)
    if reuse:
        b.changed[i] = p
        b.reason[i] = 'Split the original hull strip into an inboard armour belt'
    else:
        b.parts[i] = p
        b.added[i] = dict(grade=grade,kind=kind,group=group,parent=template,**info)
        b.next += 1
    return i


def lower_belt(b,base,previous):
    bands = previous['bands']
    targets = {i for i,q in b.old.items() if q.find('color').get('hex')=='FFFF00'}
    assert targets==YELLOW and YELLOW<=set(r['lower']-4 for r in bands)
    for j,r in enumerate(bands):
        next_higher = native.mesh(b.old[r['lower']])[0]
        lower = r['lower']
        arm = r['armor']
        created = []
        for level,container in enumerate(STATIONS,1):
            i = lower-level
            assert i in ids(b.groups[container]) and b.old[i].get('id')=='701'
            v = native.mesh(b.old[i])[0]
            a = GRADE[level] or arm
            # The outer face ties into the upper tier at its edge.
            assert np.linalg.norm(next_higher[LOW][[0,2]]-v[HIGH][[0,2]],axis=1).max()<.001
            paint = dict(base[i].find('color').attrib)
            side = []
            for s,inside in ((-1,RIGHT),(1,LEFT)):
                wall = lateral(v,s)
                if level==1:
                    # Join the old bottom deck inside the new belt while retaining
                    # the exact outer vertices of the original waterline strip.
                    wall[HIGH[np.isin(HIGH,inside)],1] += UPPER_LAP
                side.append(add_part(b,wall,a,i,'side',container,paint,
                                     dict(side=s,band=j,level=level),s>0))
            caps = []
            for older in r['bulkheads']:
                tab = previous['added'][str(older)]
                if tab['tier']=='upper':
                    continue
                front = tab['fore']
                caps.append(add_part(b,bulkhead(v,front),a,i,'bulkhead',container,
                            {'hex':'646C70','gloss':'0'},dict(band=j,level=level,fore=front,end=tab['end'])))
            floor = (add_part(b,decks(v,False),a,i,'floor',container,
                              {'hex':'646C70','gloss':'0'},dict(band=j,level=level)) if level==4 else None)
            created.append(dict(original=i,armor=a,side=side,bulkheads=caps,floor=floor))
            next_higher = v
        b.details['extension'].append(dict(band=j,existing_lower=r['sides']['lower'],
                                           previous_floor=r['floor'],added=created))


def box_vertices(x0,x1,y0,y1,z0,z1):
    return np.array([[x1,y1,z1],[x0,y1,z1],[x1,y0,z1],[x0,y0,z1],
                     [x1,y1,z0],[x0,y1,z0],[x1,y0,z0],[x0,y0,z0]])


def smoke_enclosure(b):
    target = b.old[SMOKE_ID]
    looks_like = lambda q:(q.get('id')==target.get('id')
                           and all(q.find(k).attrib==target.find(k).attrib for k in ('position','rotation','scale')))
    fittings = [i for i,q in b.old.items() if looks_like(q)]
    assert target.get('id')=='281' and len(fittings)==2
    span = np.concatenate([b.mesh[i].reshape(-1,3) for i in fittings])
    lo,hi = span.min(0),span.max(0)
    margin = SMOKE_T+SMOKE_CLEARANCE
    x = max(-lo[0],hi[0])+margin
    y0,y1 = lo[1]-margin,hi[1]+margin
    z0,z1 = lo[2]-margin,hi[2]+margin
    cuts = [z0,-24.290,z1]
    assert z0<cuts[1]<z1
    template = 605
    paint = {'hex':'646C70','gloss':'0'}
    t = SMOKE_T
    parts = []
    for a,c in zip(cuts,cuts[1:]):
        walls = (
            ('port',(-x,-x+t,y0,y1,a,c)),
            ('starboard',(x-t,x,y0,y1,a,c)),
            ('roof',(-x+t,x-t,y1-t,y1,a,c)),
            ('floor',(-x+t,x-t,y0,y0+t,a,c)),
        )
        for key,q in walls:
            parts.append(add_part(b,box_vertices(*q),152,template,'funnel '+key,
                                  'Underwater hull',paint,dict(surface=key)))
    for key,a,c in (('aft',z0,z0+t),('fore',z1-t,z1)):
        q = box_vertices(-x+t,x-t,y0+t,y1-t,a,c)
        parts.append(add_part(b,q,152,template,'funnel '+key,'Underwater hull',paint,dict(surface=key)))
    b.evidence['funnel'] = dict(components=fittings,box=parts,min=[-x,y0,z0],max=[x,y1,z1],
                                stock_min=lo.tolist(),stock_max=hi.tolist(),station_split=cuts[1])


def make_save(b):
    for i,p in b.old.items():
        if i in b.changed:
            pos = list(b.ship).index(p)
            b.ship.remove(p)
            b.ship.insert(pos,b.changed[i])
    for index,p in enumerate(b.parts.values(),len(b.old)):
        b.ship.insert(index,p)
    for name,g in b.groups.items():
        new_ids = [i for i,r in b.added.items() if r['group']==name]
        if new_ids:
            g.set('ids',','.join(map(str,ids(g)+new_ids)))
    b.ship.set('description','USS CGN-42 Alaska | Lower armour belt, funnel box and trim')
    ET.indent(b.tree)
    b.tree.write(MODEL,encoding='utf-8',xml_declaration=True)


def compose():
    model.INPUT,model.STOCK = INPUT,STOCK
    trim.D = D
    b = model.Ship()
    _,base = load(ARCHIVE)
    previous = json.loads((PREVIOUS/'Build.json').read_text('utf-8'))
    lower_belt(b,base,previous)
    smoke_enclosure(b)
    return b,previous


if __name__=='__main__':
    b,prior = compose()
    spec = mass_table(b.elements())
    print(len(b.elements()),len(b.parts),len(b.changed))
    print(as_report(rows(b.elements(),spec,[])))
