from pathlib import Path
import sys

D = Path(__file__).resolve().parent
PREVIOUS = D.parent/'alaska_cgn42_rails'
sys.path.insert(0,str(PREVIOUS))

from upgrade import (
    ET, FAMILY, LIMIT, RAIL_COLOR, UP, digest, groups, ids, json, load, mass_table,
    meshes, model, native, np, restore_trim, unit, xml_xyz,
)
from rails import LineString, Polygon, unary_union
from decals import apply
import trim

INPUT = D/'input.na'
LIVE = model.SAVES/'USS CGN-42 Alaska V4.2.na'
MODEL = D/'USS CGN-42 Alaska V4.3.na'
STOCK = PREVIOUS/'stock.npz'
BLUE = (1363,1365,1367,1369)
TERM = {-1:3322,1:3329}
INSET = .070


class Ship(model.Ship):
    def elements(self):
        return {i:p for i,p in super().elements().items() if i not in self.removed}


def blue_surface(b):
    faces = []
    for i in BLUE:
        t = b.mesh[i]
        n = np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        keep = n[:,1]>(np.linalg.norm(n,axis=1)*.995)
        assert keep.sum()==2
        faces.extend(t[keep])
    t = np.asarray(faces)
    outline = unary_union([Polygon(q[:,[0,2]].round(5)) for q in t])
    assert outline.geom_type=='Polygon' and not outline.interiors
    roof = t.reshape(-1,3)
    z = roof[:,2].round(5)
    station = np.unique(z)
    high = np.asarray([roof[z==s,1].mean() for s in station])
    return outline,station,high


def terminal(b,side):
    p = b.old[TERM[side]]
    f = native.rotation(p.find('rotation'))
    d = np.array([0.,0.,b.hi[int(p.get('id'))][2]-.025])
    a = xml_xyz(p.find('position'))+f@(d*xml_xyz(p.find('scale')))
    return a


def add_rails(b,previous):
    marked = tuple(sorted(i for i,p in b.old.items() if p.find('color').get('hex')=='0000FF'
                          and p.get('id')=='701'))
    assert marked==BLUE
    for i in BLUE:
        assert previous[i].find('color').get('hex')=='50565A'
        b.recolor(i,previous[i].find('color').get('hex'),'Restore the marked deck paint')
    border,station,high = blue_surface(b)
    guide = border.buffer(-INSET,join_style='mitre')
    tips = {}
    for side in (-1,1):
        a = terminal(b,side)
        xz = np.array(guide.exterior.coords)[:-1]
        coords = sorted({tuple(x) for x in xz if x[0]*side>0 and x[1]>a[2]+.05},key=lambda q:q[1])
        ends = np.array([a,*[(x,np.interp(z,station,high)-.023,z) for x,z in coords]])
        assert len(ends)>=3 and np.all(np.diff(ends[:,2])>0)
        tips[side] = ends[-1]
        for x,y in zip(ends,ends[1:]):
            add_run(b,x,y,'deck edge')
    add_run(b,tips[-1],tips[1],'forward edge')
    b.evidence['blue_deck_ids'] = list(BLUE)


def add_run(b,a,c,label):
    length = np.linalg.norm(c-a)
    if length<.04:
        return
    spans = max(1,round(length))
    if .25<length<.33:
        raise ValueError('Unexpected extra perimeter vertex')
    nodes = np.linspace(a,c,spans+1)
    k = 0
    while k<spans:
        left = spans-k
        n = max(i for i in FAMILY if i<=left)
        x,y = nodes[k],nodes[k+n]
        z = unit(y-x)
        h = unit(np.cross(UP,z))
        frame = np.column_stack([h,np.cross(z,h),z])
        scale = [1.,.94,float(np.linalg.norm(y-x))/(n-.05)]
        i = b.stock_part(FAMILY[n],'Modern railing on the blue-marked deck',
                         (x+y)*.5,scale,frame,color=RAIL_COLOR,group='Main deck',
                         source=['actual deck perimeter',label])
        b.details['rails'].append(dict(id=i,ends=[x.tolist(),y.tolist()],spans=n,label=label))
        k += n


def save(b):
    for i,p in b.old.items():
        if i in b.removed:
            b.ship.remove(p)
        elif i in b.changed:
            j = list(b.ship).index(p)
            b.ship.remove(p)
            b.ship.insert(j,b.changed[i])
    for j,p in enumerate(b.parts.values(),len(b.old)-len(b.removed)):
        b.ship.insert(j,p)
    for label,g in b.groups.items():
        exist = ids(g)
        new = [i for i,r in b.added.items() if r['group']==label]
        if new or any(i in b.removed for i in exist):
            g.set('ids',','.join(map(str,[i for i in exist if i not in b.removed]+new)))
        if int(g.get('primary','-1')) in b.removed:
            g.set('primary',str(ids(g)[0]))
    ET.indent(b.tree)
    b.ship.set('description','USS CGN-42 Alaska | V4.3 flush bow paint and forward deck rails')
    b.tree.write(MODEL,encoding='utf-8',xml_declaration=True)


def build():
    model.INPUT,model.STOCK = INPUT,STOCK
    trim.D = D
    b = Ship()
    _,ref = load(PREVIOUS/'input.na')
    _,old = load(PREVIOUS/'USS CGN-42 Alaska V4.2.na')
    last = json.loads((PREVIOUS/'Build.json').read_text('utf-8'))
    add_rails(b,old)
    apply(b,ref,last)
    mass_table(dict(enumerate([*b.old.values(),*b.elements().values()])))
    restore_trim(b)
    assert len(b.elements())<=LIMIT
    save(b)
    data = dict(input_sha256=digest(INPUT),model_sha256=digest(MODEL),
                input_parts=len(b.old),parts=len(b.elements()),added=b.added,changed=b.reason,
                removed=b.removed,details=b.details,evidence=b.evidence)
    (D/'Build.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print(data['parts'],'parts',len(b.details['rails']),'rails',
          [len(r['parts']) for r in b.details['digits']])


if __name__=='__main__':
    build()
