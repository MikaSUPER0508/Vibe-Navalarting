from pathlib import Path
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'alaska_cgn42_bow'))

from revise import (
    ET, LIMIT, digest, geometry, groups, ids, json, load, mass_table, meshes, model,
    native, np, restore_trim, rows, as_report, signature, unit, xml_xyz,
)
from revise import component, ConvexHull
from rails import STRAIGHT
from fit_marks import mount, verify_numbers
from anchor_shape import shank_vertices
from scipy.optimize import linear_sum_assignment
import trim

INPUT = D/'input.na'
STOCK = D/'stock.npz'
LIVE = model.SAVES/'USS CGN-42 Alaska V4.1.na'
MODEL = D/'USS CGN-42 Alaska V4.2.na'
UP = np.array([0.,1.,0.])
DECK_START = -9.700
CORNER = 18.326
NARROW_EDGE = 7.155
BETWEEN_MOUNTS = 6.977
DECK_END = 47.729
RAIL_COLOR = '7B8585'
FAMILY = {1:1285,2:1286,3:1287,5:1288}


def top_deck(b):
    s = np.array([1347,1349,1351,1353,1355,1357,1359,1361,1363])
    v = np.concatenate([b.mesh[i].reshape(-1,3) for i in s])
    station = v[:,2].round(5)
    z = np.unique(station)
    height = np.array([v[station==q,1].max() for q in z])
    width = np.array([abs(v[station==q,0]).max() for q in z])
    # The transverse shoulder spans the last station of the wide deck.
    return z,height,width


def rail_paths(b, side):
    stations, level, half_width = top_deck(b)
    z = np.linspace(DECK_START,CORNER,29)
    x = np.interp(z,stations,half_width)-.087
    cross = np.linspace(x[-1],NARROW_EDGE,5)

    def points(x,z):
        z = np.asarray(z)
        y = np.interp(z,stations,level)-.023
        return np.column_stack([np.asarray(x)*side,y,z])

    yield points(x,z), (5,5,5,5,5,3), 'outer shoulder'
    yield points(cross,np.full(len(cross),CORNER)), (2,2), 'shoulder return'
    span = [
        (CORNER,25.69,NARROW_EDGE,NARROW_EDGE,(5,2),'forward deck edge'),
        (25.69,26.62,NARROW_EDGE,BETWEEN_MOUNTS,(1,),'inset before the mounts'),
        (26.62,32.29,BETWEEN_MOUNTS,BETWEEN_MOUNTS,(3,3),'launcher frontage'),
        (32.29,33.30,BETWEEN_MOUNTS,NARROW_EDGE,(1,),'return ahead of the mounts'),
        (33.30,DECK_END,NARROW_EDGE,NARROW_EDGE,(5,5,2,2),'forward deck edge'),
    ]
    for start,end,x0,x1,n,label in span:
        yield points(np.linspace(x0,x1,sum(n)+1),np.linspace(start,end,sum(n)+1)), n, label


def railings(b):
    marked = {i for i,p in b.old.items() if int(p.get('id')) in STRAIGHT
              and p.find('color').get('hex').upper()=='FF0000'}
    assert len(marked)==22
    for side in (-1,1):
        runs = []
        for path,counts,label in rail_paths(b,side):
            start = 0
            for n in counts:
                a,c = path[start],path[start+n]
                start += n
                runs.append((a,c,n,label))
        victims = sorted(i for i in marked if side*xml_xyz(b.old[i].find('position'))[0]>0)
        pos = np.array([xml_xyz(b.old[i].find('position')) for i in victims])
        mid = np.array([(a+c)*.5 for a,c,_,_ in runs])
        rr,cc = linear_sum_assignment(np.linalg.norm(pos[:,None]-mid[None,:],axis=2))
        reuse = {j:victims[i] for i,j in zip(rr,cc)}
        for index,(a,c,n,label) in enumerate(runs):
            z = unit(c-a)
            x = unit(np.cross(UP,z))
            frame = np.column_stack([x,np.cross(z,x),z])
            scale = [1.,.94,float(np.linalg.norm(c-a))/(n-.05)]
            template = b.stock_part(FAMILY[n],'Modern railing',mid[index],scale,frame,
                                    color=RAIL_COLOR,group='Main deck',source=label)
            i = reuse.get(index,template)
            if i!=template:
                part = b.parts.pop(template)
                b.added.pop(template)
                b.next -= 1
                part.set('instanceId',str(i))
                b.changed[i] = part
                b.reason[i] = 'Reset the player-marked FF0000 railing'
            b.details['rails'].append(dict(id=i,side=side,span_count=n,group=label,
                                           ends=[a.tolist(),c.tolist()]))
    b.evidence['red_marker_ids'] = sorted(marked)


def native_shanks(b):
    obj = geometry()[0][7]
    for site,seat,head,ref in (('port',3310,3312,342),('stem',3313,3315,343)):
        p = b.old[head]
        frame = native.rotation(p.find('rotation'))
        old = shank_vertices(component(obj,ref))
        _,aft = (old[:4].mean(0),old[4:].mean(0))
        seat_center = xml_xyz(b.old[seat].find('position'))
        origin = xml_xyz(p.find('position'))-frame[:,1]*.035
        target = aft+(seat_center-aft)*.26
        y = unit(target-origin)
        x = unit(frame[:,0]-y*(frame[:,0]@y))
        orientation = np.column_stack([x,y,np.cross(x,y)])
        scale = [.88*xml_xyz(p.find('scale'))[0],np.linalg.norm(target-origin)/2.55,.52]
        i = b.stock_part(1510,'Stock Anchor VIII shank',origin,scale,orientation,
                         color='6E685B',group='Topsides',source=[7,ref],physics=True,
                         armor=5)
        b.details['shanks'].append(dict(id=i,head=head,seat=seat,site=site))


def write_save(b):
    for i,p in b.old.items():
        if i in b.changed:
            j = list(b.ship).index(p)
            b.ship.remove(p)
            b.ship.insert(j,b.changed[i])
    for j,p in enumerate(b.parts.values(),len(b.old)):
        b.ship.insert(j,p)
    for name,g in b.groups.items():
        entries = ids(g)
        if name=='Main deck':
            new = [r['id'] for r in b.details['rails'] if r['id'] not in entries]
        else:
            new = [i for i,r in b.added.items() if r['group']==name]
        if new:
            g.set('ids',','.join(map(str,entries+new)))
    b.ship.set('description','USS CGN-42 Alaska | V4.2 deck rails, native shanks and hull numbers')
    ET.indent(b.tree)
    b.tree.write(MODEL,encoding='utf-8',xml_declaration=True)


def build():
    model.INPUT,model.STOCK = INPUT,STOCK
    trim.D = D
    b = model.Ship()
    railings(b)
    native_shanks(b)
    mount(b)
    mass_table(dict(enumerate([*b.old.values(),*b.elements().values()])))
    restore_trim(b)
    assert len(b.elements())<=LIMIT
    write_save(b)
    data = dict(input_sha256=digest(INPUT),model_sha256=digest(MODEL),input_parts=len(b.old),
                parts=len(b.elements()),added=b.added,changed=b.reason,details=b.details,
                evidence=b.evidence)
    (D/'Build.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print(data['parts'],'parts',len(data['details']['rails']),'rails',data['details']['shanks'],
          data['evidence']['hydro']['after'])


if __name__=='__main__':
    build()
