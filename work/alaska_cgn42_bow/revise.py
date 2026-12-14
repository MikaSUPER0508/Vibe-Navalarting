from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent/'alaska_cgn42'))

import model
from model import ET, basis, groups, ids, load, meshes, native, np, signature, unit, xml_xyz
from bow import outer_face, skin, tangent
from build_v37 import geometry
from hydro_v37 import as_report, density, rows
from trim import mass_table
from scipy.optimize import least_squares
from scipy.spatial import ConvexHull, cKDTree
from scipy.spatial.transform import Rotation
from survey_v38 import Image, ImageDraw, bytes_color, render_view
from anchor_shape import shank_vertices

LIVE = model.SAVES/'USS CGN-42 Alaska V4.0.na'
INPUT = D/'input.na'
MODEL = D/'USS CGN-42 Alaska V4.1.na'
STOCK = D/'stock.npz'
LIMIT = 3500
MARKS = {
    1: ((1614,1657),(3174,3175)),
    -1: ((3176,3177),(3178,3179)),
}
ANCHORS = {
    'port': (50,(251,252,306),342,'595E5E'),
    'stem': (51,(253,254,307),343,'424646'),
}
CANDIDATES = {894:0, 1070:2, 1195:0, 1198:0, 1511:0, 1663:2}


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def component(obj,i):
    return obj.vertices[obj.faces[obj.components()[i]]]


def hull_marks(b):
    t = skin(b)
    z_mid = 90.50
    y = 7.67
    for side, digits in MARKS.items():
        _, n = tangent(t,side,y+1.25,z_mid,.9,1.25)
        frame = basis(n)
        # A Unity camera looks along its local +Z. Its right direction
        # from the outside of the hull is therefore -frame[:,0].
        right = -frame[:,0]
        for column,(black,white) in enumerate(digits):
            p = b.old[black]
            code = p.get('id')
            assert code==('1161','1159')[column]
            z = z_mid+(column-.5)*2.26*np.sign(right[2])
            loc = outer_face(t,side,y,z)
            scale = xml_xyz(p.find('scale'))
            v = b.local[int(code)]
            rear = v[v[:,2]<v[:,2].min()+.001]
            plotted = (rear*scale)@frame.T+loc
            at = np.array([outer_face(t,side,q[1],q[2]) for q in plotted])
            offset = (plotted-at)@n
            loc += n*(.001-np.quantile(offset,.05))
            for instance, point in ((black,loc),(white,loc+frame@[-.05,.05,.041])):
                b.transform(instance,point,frame,scale,'Read 42 from the exterior Unity camera')
                assert b.changed[instance].get('ignorePhysics')=='true'


def samples(tri, rng, count=1100):
    a,b,c = np.moveaxis(tri,1,0)
    area = np.linalg.norm(np.cross(b-a,c-a),axis=1)
    i = rng.choice(len(tri),count,p=area/area.sum())
    u = rng.random((count,2))
    u[u.sum(1)>1] = 1-u[u.sum(1)>1]
    return a[i]+u[:,0,None]*(b-a)[i]+u[:,1,None]*(c-a)[i]


def fit_crown(b, faces):
    a,c,base = faces
    across = unit(c.reshape(-1,3).mean(0)-a.reshape(-1,3).mean(0))
    center = base.reshape(-1,3).mean(0)
    blade_points = np.concatenate((a,c)).reshape(-1,3)
    tip = []
    for face in (a,c):
        v = np.unique(face.reshape(-1,3),axis=0)
        offset = v-center
        score = np.linalg.norm(offset-np.outer(offset@across,across),axis=1)
        tip.append(v[np.argmax(score)])
    rise = np.mean(tip,axis=0)-center
    rise = unit(rise-across*(rise@across))
    center = (blade_points.mean(0)+center)*.5
    rng = np.random.default_rng(42)
    target = samples(np.concatenate(faces),rng)
    matcher = cKDTree(target)
    results = []
    for code, width_axis in CANDIDATES.items():
        cloud = samples(b.stock[str(code)],rng)
        pivot = (cloud.max(0)+cloud.min(0))*.5
        cloud -= pivot
        for sign in (-1,1):
            width = across*sign
            frame = (np.column_stack([width,rise,np.cross(width,rise)]) if width_axis==0
                     else np.column_stack([np.cross(rise,width),rise,width]))
            ref = (target-center)@frame
            mid = (ref.max(0)+ref.min(0))*.5
            lr = np.log(np.ptp(ref,axis=0)/np.ptp(cloud,axis=0))

            def transform(p):
                f = frame@Rotation.from_rotvec(p[3:6]).as_matrix()
                s = np.exp(p[6:])
                xyz = center+frame@p[:3]
                return xyz, f, s

            def residual(p):
                xyz,f,s = transform(p)
                actual = (cloud*s)@f.T+xyz
                near = matcher.query(actual)[1]
                other = cKDTree(actual).query(target)[1]
                return np.r_[(actual-target[near]).ravel(),(target-actual[other]).ravel()]

            start = np.r_[mid,np.zeros(3),lr]
            margin = np.r_[.4,.4,.4,.48,.48,.48,.58,.58,.58]
            fit = least_squares(residual,start,bounds=(start-margin,start+margin),
                                max_nfev=31,diff_step=1e-4,ftol=1e-5)
            xyz,f,s = transform(fit.x)
            results.append((float(np.linalg.norm(fit.fun)/np.sqrt(2*len(cloud))),
                            code,xyz-f@(pivot*s),f,s))
    return sorted(results,key=lambda r:r[0])


def add(b, part, name, obj, source):
    i = int(part.get('instanceId'))
    assert i==b.next
    b.parts[i] = part
    b.added[i] = dict(code=int(part.get('id')),label=name,group='Topsides',source=[obj,source])
    b.next += 1
    return i


def add_seat(b, source, code, color):
    v, idx = np.unique(source.reshape(-1,3),axis=0,return_inverse=True)
    edges = Counter(tuple(sorted((a,c))) for f in idx.reshape(-1,3)
                    for a,c in zip(f,np.roll(f,-1)))
    ring = sorted({i for e,n in edges.items() if n==1 for i in e})
    other = sorted(set(range(len(v)))-set(ring))
    a,c = v[ring],v[other]
    ca,cc = a.mean(0),c.mean(0)
    ra,rc = [np.mean(np.linalg.norm(x-x.mean(0),axis=1)) for x in (a,c)]
    if code==50:
        cc += unit(cc-ca)*.060
    part = native.make_round_hull(b.next,ca,ra,cc,rc,color=color,armor=5,physics=True,decimals=7)
    return add(b,part,'Bow anchor seating',2,code)


def seat_crown(mesh,position,frame,scale,shank):
    cloud = (samples(mesh,np.random.default_rng(1511),6500)*scale)@frame.T+position
    planes = ConvexHull(shank).equations
    offsets = cloud@planes[:,:3].T+planes[:,3]
    lead = cloud[np.argmin(offsets.max(1))]
    toward = unit(shank.mean(0)-lead)
    change = toward@planes[:,:3].T
    for step in np.arange(0,.160,.010):
        inside = (offsets+step*change).max(1)<-.004
        if inside.mean()>.009:
            return position+step*toward
    raise ValueError('The native crown does not meet the anchor shank')


def build_anchors(b, objects):
    for site,(seat,crown,shank,color) in ANCHORS.items():
        t = component(objects[2],seat)
        seat_id = add_seat(b,t,seat,color)
        shank_tri = component(objects[7],shank)
        fit = shank_vertices(shank_tri)
        shank_id = add(b,native.make_vertex_hull(b.next,fit,color='6E685B',
                       armor=5,physics=True,decimals=7),'Anchor shank',7,shank)
        faces = [component(objects[7],i) for i in crown]
        r = fit_crown(b,faces)
        err,code,position,frame,scale = r[0]
        mounted = seat_crown(b.stock[str(code)],position,frame,scale,fit)
        crown_id = b.stock_part(code,'Native anchor crown',mounted,scale,frame,
                               color='7D7467',group='Topsides',source=[7,list(crown)],
                               physics=True,armor=5)
        b.details['anchors'].append(dict(site=site,seat=seat_id,crown=crown_id,shank=shank_id,
                                        stock=code,unseated_rms_m=err,
                                        seating_adjustment_m=float(np.linalg.norm(mounted-position)),
                                        comparison={k:round(min(a[0] for a in r if a[1]==k),4)
                                                    for k in CANDIDATES}))


def restore_trim(b):
    spec = mass_table(b.elements())
    before = as_report(rows(b.old,spec,[]))
    initial = as_report(rows(b.elements(),spec,[]))
    # Exchange volume between the two existing ballast blocks on each end.
    # Total submerged volume stays fixed, and both changes cancel the Z moment.
    cells = (3306,3307,3309,3308)
    data = [b.old[i].find('data') for i in cells]
    armor = [int(b.old[i].find('armor').get('value')) for i in cells]
    z = np.array([xml_xyz(b.old[i].find('position'))[2] for i in cells])
    rho = np.array([density(a) for a in armor],float)
    area = np.array([float(p.get('height'))*float(p.get('frontWidth')) for p in data])
    length = np.array([float(p.get('length')) for p in data])
    _,pos,m,v = rows(b.elements(),spec,[])
    z_moment = float(m.astype(float)@pos[:,2])
    wanted_z = float(np.average(pos[:,2],weights=v.astype(float)))
    fz_left, fz_right = (rho*z)[::2]-(rho*z)[1::2]
    left,right = rho[::2]-rho[1::2]
    matrix = np.array([[left,right],[fz_left,fz_right]])
    target = initial['volume_at_target_m3']+.001
    correction = np.linalg.solve(matrix,[target-initial['mass_t'],
                                         12000*wanted_z-z_moment])
    for _ in range(3):
        total = np.array([correction[0],-correction[0],correction[1],-correction[1]])
        for i,x in zip(cells,length+total/area):
            p = b.touch(i,'Keep the existing waterline and longitudinal trim after anchor fitting')
            p.find('data').set('length',native.fmt(x,9))
        after = as_report(rows(b.elements(),spec,[]))
        if abs(after['static_waterline_y_m'])<.002:
            break
        correction += np.linalg.solve(matrix,[target-after['mass_t'],0])
    assert abs(after['mass_t']-12000)<.04 and abs(after['static_waterline_y_m'])<.003, after
    assert max(abs(x) for x in np.array(after['mass_minus_buoyancy_m'])[[0,2]])<.01,after
    b.evidence['hydro'] = dict(before=before,without_correction=initial,after=after)


def save(b):
    for i,p in b.old.items():
        if i in b.changed:
            index = list(b.ship).index(p)
            b.ship.remove(p)
            b.ship.insert(index,b.changed[i])
    for i,p in enumerate(b.parts.values(),len(b.old)):
        b.ship.insert(i,p)
    g = b.groups['Topsides']
    g.set('ids',','.join(map(str,ids(g)+list(b.parts))))
    b.ship.set('description','USS CGN-42 Alaska | 68.81x OBJ | V4.1 bow anchors and hull numbers')
    ET.indent(b.tree)
    b.tree.write(MODEL,encoding='utf-8',xml_declaration=True)
    return dict(input_sha256=digest(INPUT),model_sha256=digest(MODEL),
                input_parts=len(b.old),parts=len(b.elements()),added=b.added,
                changed=b.reason,details=b.details,evidence=b.evidence)


def build():
    model.INPUT, model.STOCK = INPUT, STOCK
    b = model.Ship()
    objects,src,*_ = geometry()
    b.evidence['source'] = src
    assert len(b.old)+6<=LIMIT
    hull_marks(b)
    build_anchors(b,objects)
    restore_trim(b)
    doc = save(b)
    (D/'Build.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(doc['details'],ensure_ascii=False),flush=True)
    print(json.dumps(doc['evidence']['hydro'],ensure_ascii=False),flush=True)


if __name__=='__main__':
    build()
