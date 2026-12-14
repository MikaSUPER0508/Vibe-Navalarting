from copy import deepcopy
from pathlib import Path
import sys

D = Path(__file__).resolve().parent
LOWER = D.parent/'alaska_cgn42_armor_lower'
UPPER = D.parent/'alaska_cgn42_armor'
sys.path.insert(0,str(LOWER))
from extend_box import model, STOCK, ET, native, np, load, ids, json, digest, part_at
from armor_box import FRONT, REAR, RIGHT, LEFT, HIGH, LOW, shrink, rows, as_report, mass_table
from upgrade import LIMIT, xml_xyz
import trim

LIVE = model.SAVES/'USS CGN-42 Alaska - Lower Armor.na'
INPUT = D/'input.na'
MODEL = D/'USS CGN-42 Alaska - 20000t.na'
SIDE_DEPTH = .040
END_DEPTH = .040
DECK_DEPTH = .040
LAP = .019
UP_LAP = .028


class Ship(model.Ship):
    def elements(self):
        return {i:p for i,p in super().elements().items() if i not in self.removed}


def refit(b,i,v,kind,armor=None):
    p = b.old[i]
    q = part_at(p,i,v,int(p.find('armor').get('value')) if armor is None else armor,
                kind,dict(p.find('color').attrib))
    b.changed[i] = q
    b.reason[i] = 'Reduce the physical thickness of the existing armour box'


def outer(b,side):
    v = np.empty((8,3))
    port,stbd = [native.mesh(b.old[i])[0] for i in side]
    v[LEFT],v[RIGHT] = port[LEFT],stbd[RIGHT]
    return v


def side_pair(b,i,v,lap=False):
    for k,out,in_,s in zip(i,(LEFT,RIGHT),(RIGHT,LEFT),(-1,1)):
        q = v.copy()
        q[in_] = q[out]-[s*SIDE_DEPTH,0.,0.]
        if lap:
            h = HIGH[np.isin(HIGH,in_)]
            q[h,1] += UP_LAP
        refit(b,k,q,'side')


def deck(b,i,v,top):
    x,y = (HIGH,LOW) if top else (LOW,HIGH)
    a,c = v[x],v[y]
    u = DECK_DEPTH/abs(c[:,1]-a[:,1])
    q = v.copy()
    q[x] = shrink(a,SIDE_DEPTH)
    q[y] = shrink(a+(c-a)*u[:,None],SIDE_DEPTH-LAP)
    refit(b,i,q,'roof' if top else 'floor',76)


def end(b,i,v,fore):
    x,y = (FRONT,REAR) if fore else (REAR,FRONT)
    a,c = v[x],v[y]
    u = END_DEPTH/abs(c[:,2]-a[:,2])
    q = v.copy()
    q[x] = shrink(a,SIDE_DEPTH)
    q[y] = shrink(a+(c-a)*u[:,None],SIDE_DEPTH-LAP)
    refit(b,i,q,'bulkhead')


def create():
    model.INPUT,model.STOCK = INPUT,STOCK
    trim.D = D
    if not INPUT.exists():
        INPUT.write_bytes(LIVE.read_bytes())
    assert digest(INPUT)==digest(LIVE)
    b = Ship()
    old = json.loads((LOWER/'Build.json').read_text('utf-8'))
    upper = json.loads((UPPER/'Build.json').read_text('utf-8'))
    recorded = json.loads((LOWER/'Verification.json').read_text('utf-8'))
    print('Current snapshot',len(b.old),digest(INPUT),'previous output',recorded['sha256'])
    for j,u in enumerate(upper['bands']):
        full = {tier:outer(b,u['sides'][tier]) for tier in ('upper','lower')}
        for tier in full:
            side_pair(b,u['sides'][tier],full[tier])
        deck(b,u['roof'],full['upper'],True)
        deck(b,u['floor'],full['lower'],False)
        for i in u['bulkheads']:
            meta = upper['added'][str(i)]
            end(b,i,full[meta['tier']],meta['fore'])
        lower = old['extension'][j]
        for k,u1 in enumerate(lower['added']):
            v = outer(b,u1['side'])
            side_pair(b,u1['side'],v,lap=k==0)
            for i in u1['bulkheads']:
                end(b,i,v,old['added'][str(i)]['fore'])
            if u1['floor'] is not None:
                deck(b,u1['floor'],v,False)
    for i in old['evidence']['funnel']['box']:
        q = b.old[i]
        assert q.get('id')=='701' and q.find('armor').get('value')=='152'
        b.removed[i] = 'Remove the armour around the two internal funnel modules'
    return b,upper,old


def save(b):
    for i,p in b.old.items():
        if i in b.removed:
            b.ship.remove(p)
        elif i in b.changed:
            j = list(b.ship).index(p)
            b.ship.remove(p)
            b.ship.insert(j,b.changed[i])
    for g in b.groups.values():
        if set(ids(g))&b.removed.keys():
            g.set('ids',','.join(map(str,[i for i in ids(g) if i not in b.removed])))
            if int(g.get('primary','-1')) in b.removed:
                g.set('primary',str(ids(g)[0]))
    b.ship.set('description','USS CGN-42 Alaska | Thin armour box and 20000 t trim')
    ET.indent(b.tree)
    b.tree.write(MODEL,encoding='utf-8',xml_declaration=True)


def base_hydro(b,last):
    armor = {i:p for i,p in b.elements().items() if i not in
             set(last['evidence']['trim']['tanks']+last['evidence']['trim']['ballast'])}
    spec = mass_table(armor)
    print('Armour without trim',as_report(rows(armor,spec,[])))
    print('Armour with old trim',as_report(rows(b.elements(),spec,[])))


if __name__=='__main__':
    ship,prev,last = create()
    base_hydro(ship,last)
