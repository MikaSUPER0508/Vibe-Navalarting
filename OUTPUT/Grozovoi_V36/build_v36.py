from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import os
import sys
import xml.etree.ElementTree as ET

D = Path(__file__).resolve().parent
P = D.parent
if not (P / 'Grozovoi_V35' / 'build_v35.py').is_file():
    P = P.parent / 'outputs'
sys.path[:0] = [str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts'), str(P / 'Grozovoi_V32')]
sys.path.append(str(D.parents[1] / 'work/archerfish_20261116/_deps'))
import numpy as np
import shapely as sh
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points, substring
import native_geometry as N
from hydro_v32 import SPEC, report
from scipy.optimize import linprog, minimize

SOURCE = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Grozovoi_V35.na'
SNAPSHOT = D / 'input_live_V35.na'
MODEL = D / 'Grozovoi_V36.na'
TITLE = 'Grozovoi V36 | Railings at the deck edge'
EMBED = .023
RAIL_MARGIN = .008
NOMINAL = (1, 2, 3, 5, 3, 6, 9, 15)
SPEC['35913'] = {'box': [4.599999904632568, 4., 4.599999904632568], 'proxy': {'density': .5}}
SPEC['35418'] = {'box': [2., 2.0999999046325684, 2.], 'proxy': {'density': .5}}
with np.load(P / 'Grozovoi_V29' / 'Native_Meshes.npz') as stock:
    PREFABS = {k[1:]: (stock[k], stock['f' + k[1:]]) for k in stock.files if k.startswith('v')}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def read(path):
    root = ET.parse(path).getroot()
    ship = root.find('ship')
    parts = {int(p.get('instanceId')): p for p in ship.findall('part')}
    return root, ship, parts


def triangles(parts, ids):
    return np.concatenate([v[f] for i in ids if i in parts and parts[i].get('id') in ('0','701')
                           for v,f in [N.mesh(parts[i])]])


def exterior(pts, tri, side):
    # Same barycentric ray projection as the approved V8 deck checker.
    o = tri[:, 0, 1:]
    a, b = tri[:, 1, 1:] - o, tri[:, 2, 1:] - o
    det = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    good = np.abs(det) > 1e-10
    o, a, b, det = o[good], a[good], b[good], det[good]
    depth = tri[good, :, 0] * side
    dx, dy = (pts[:, None] - o).transpose(2, 0, 1)
    u = (dx * b[:, 1] - dy * b[:, 0]) / det
    v = (a[:, 0] * dy - a[:, 1] * dx) / det
    hit = (u >= -1e-8) & (v >= -1e-8) & (u+v <= 1.+1e-8)
    return np.where(hit, depth[:,0] + u*(depth[:,1]-depth[:,0]) + v*(depth[:,2]-depth[:,0]), -np.inf).max(1)


def xyz(part, tag):
    return np.array([float(part.find(tag).get(c)) for c in 'xyz'])


def set_xyz(part, tag, v):
    for c, value in zip('xyz', v):
        part.find(tag).set(c, N.fmt(value, 8))


def nominal(part):
    return NOMINAL[(int(part.get('id')) - 800) % 8]


def world(part, local):
    return (np.asarray(local) * xyz(part, 'scale')) @ N.rotation(part.find('rotation')).T + xyz(part, 'position')


def end_profiles(part, sign):
    y = (0, .3, .65, .7) if int(part.get('id')) >= 808 else (0, .3, .65, 1, 1.05)
    return world(part, [[0, level, sign * nominal(part) / 2] for level in y])


def profiles(run, parts):
    ends = np.array([[end_profiles(parts[i], s)[0] for s in (-1, 1)] for i in run['ids']])
    assert not len(ends) > 1 or np.linalg.norm(ends[1:, 0] - ends[:-1, 1], axis=1).max() < .001
    return np.vstack([ends[0, 0], ends[:, 1]])


def decks(parts, groups):
    older = json.loads((P / 'Grozovoi_V30' / 'Build.json').read_text('utf-8'))['rails']
    upper = json.loads((P / 'Grozovoi_V32' / 'Geometry.json').read_text('utf-8'))
    v26 = json.loads((P / 'Grozovoi_V26' / 'Build.json').read_text('utf-8'))
    floors = {'Deck Edges': groups['Deck'], 'Upper Screens': v26['aft']['floor']}
    rim = [i for i in groups['Deck Edges'] if parts[i].get('id') == '701' and
           parts[i].find('color').get('hex') == '535F67']
    for r in older:
        name = r['support']
        label = 'Main deck' if name == 'Deck Edges' else 'Aft cabin platform'
        yield r | {'label': f'{label}, side {r["side"]:+d}', 'floor': floors[name],
                   'bearing': floors[name]+(rim if name == 'Deck Edges' else [])}
    for r in upper['platform_rails']:
        plate = next(p for p in upper['platforms'] if p['source'] == r['platform'])
        yield r | {'label': plate['role'], 'floor': plate['ids'], 'bearing': plate['ids']}


def outline(t):
    p = t[:, :, [0, 2]]
    p = p[np.abs(np.linalg.det(p[:, 1:] - p[:, :1])) > 1e-8]
    polygon = sh.union_all(sh.polygons(p), grid_size=.00001)
    polygon = polygon.buffer(.00025).buffer(-.00025)
    assert not polygon.is_empty and polygon.geom_type in ('Polygon', 'MultiPolygon')
    return polygon


def points_on_segments(nodes, spacing):
    for a, b in zip(nodes, nodes[1:]):
        yield np.linspace(a, b, max(2, int(np.ceil(np.linalg.norm(b-a)/spacing))+1))


def rail_radius(part):
    local = PREFABS[part.get('id')][0]
    return float(np.max(np.abs(local[:, 0])) * abs(xyz(part, 'scale')[0]))


def corridor(polygon, path, margin):
    lines = sh.linestrings(np.stack([path[:-1], path[1:]], axis=1))
    return sh.covers(polygon, sh.buffer(lines, margin, quad_segs=4))


def longitudinal_route(polygon, before, side, radius):
    n = len(before)
    # Fit long straight native spans against a corridor inset from the real rim.
    # The stations of end posts also locate the existing gaps.
    bounds = before[:, 0] * side
    zs = before[:, 1]
    rim = sh.get_coordinates(polygon.boundary)[:, 1]
    rows, limits = [], []
    for i, (a, b) in enumerate(zip(zs, zs[1:])):
        samples = np.linspace(a, b, max(7, int(np.ceil((b-a)/.065))+1))
        rim_near = rim[(a < rim) & (rim < b)]
        samples = np.unique(np.clip(np.r_[samples, rim_near-.0005, rim_near+.0005], a, b))
        t = (samples-a)/(b-a)
        coeff = np.zeros((len(samples), n))
        coeff[:, i], coeff[:, i+1] = 1-t, t
        rows.append((samples, coeff))
    for margin in (radius + .013, radius + .008, radius + .004):
        safe = polygon.buffer(-margin, quad_segs=8)
        limits.clear()
        for samples, coeff in rows:
            search = sh.linestrings(np.stack([np.c_[np.full(len(samples), -20.), samples],
                                               np.c_[np.full(len(samples), 20.), samples]], axis=1))
            extent = sh.bounds(sh.intersection(safe, search))
            limit = extent[:, 2] if side > 0 else -extent[:, 0]
            limits.append(limit)
        rhs = np.concatenate(limits)
        if not np.isfinite(rhs).all():
            continue
        eq = np.concatenate([row for _, row in rows])
        solution = linprog(-np.maximum(np.r_[np.diff(zs), 0] + np.r_[0, np.diff(zs)], .15),
                           A_ub=eq, b_ub=rhs-1e-6,
                           bounds=np.c_[bounds-.001, bounds+.22], method='highs')
        if solution.success:
            xz = np.c_[solution.x * side, zs]
            if np.all(corridor(polygon, xz, radius+.002)):
                return xz
    raise ValueError(('Cannot fit longitudinal rail below rim envelope', side, zs[[0,-1]]))


def foot_profile(part, a, b):
    local = PREFABS[part.get('id')][0]
    feet = np.unique(local[np.abs(local[:, 1]) < 1e-5][:, [0, 2]].round(7), axis=0)
    delta = b-a
    transverse = delta[::-1] * [1,-1] / np.linalg.norm(delta)
    t = feet[:, 1]/nominal(part)+.5
    xy = a + t[:,None]*delta + feet[:,0,None]*xyz(part,'scale')[0]*transverse
    return t, xy


def platform_route(polygon, before, radius, deck, rail_parts):
    inset = radius + RAIL_MARGIN
    rim = polygon.buffer(-inset, quad_segs=8).boundary
    target = before.copy()
    for i, xy in enumerate(before):
        p = Point(xy)
        if p.distance(polygon.boundary) > inset or not polygon.covers(p):
            target[i] = nearest_points(p, rim)[1].coords[0]
    closed = np.linalg.norm(before[0] - before[-1]) < .001
    if closed:
        target[-1] = target[0]
    for _ in range(18):
        lengths = np.linalg.norm(np.diff(target, axis=0), axis=1)
        seated = [np.isfinite(exterior(foot_profile(part,a,b)[1],deck,1.)).all()
                  for part,a,b in zip(rail_parts,target,target[1:])]
        good = corridor(polygon, target, radius+.001) & (lengths >= .035) & seated
        if good.all():
            return target
        bad = np.unique(np.r_[np.flatnonzero(~good), np.flatnonzero(~good)+1])
        if closed and (0 in bad or len(before)-1 in bad):
            bad = np.union1d(bad, [0,len(before)-1])
        target[bad] = .5*(target[bad] + before[bad])
    raise ValueError('Cannot keep the platform rails inside supported plate margins')


def seat(t, run, xy, before, parts):
    heights = exterior(xy, t, 1.) - EMBED
    assert np.isfinite(heights).all()
    matrix, observed = [], []
    for j, i in enumerate(run['ids']):
        f, positions = foot_profile(parts[i],xy[j],xy[j+1])
        values = exterior(positions, t, 1.)
        assert np.isfinite(values).all(), (run['label'], i)
        row = np.zeros((len(f),len(xy)))
        row[:,j], row[:,j+1] = 1-f, f
        matrix.extend(row)
        observed.extend(values)
    matrix, observed = np.asarray(matrix), np.asarray(observed)
    top_change = heights - before[:,1]
    # Retain the established easing of the pitch breaks and fit all shoe corners.
    original_z_x = before[:,[0,2]]
    preferred = before[:,1] + exterior(xy,t,1.) - exterior(original_z_x,t,1.)
    preferred = np.where(np.isfinite(preferred),preferred,heights)
    if np.linalg.norm(xy[0]-xy[-1]) < .001:
        preferred[-1] = preferred[0]
    spans = np.linalg.norm(np.diff(xy,axis=0),axis=1)
    grade = np.diff(np.eye(len(xy)),axis=0)/spans[:,None]
    curvature = np.diff(grade,axis=0)
    # Adjacent posts should keep overlapping at the top across pitch breaks.
    maximum_grade_change = .027
    if np.all(((observed-matrix@preferred)>.006)&((observed-matrix@preferred)<.052)) and np.all(
            np.abs(curvature@preferred)<=maximum_grade_change):
        return preferred
    for min_embed, max_embed in ((.008,.050), (.005,.058)):
        coefficients = np.concatenate([matrix, -matrix, curvature, -curvature])
        limits = np.r_[observed-max_embed, min_embed-observed,
                       np.full(2*len(curvature),-maximum_grade_change)]
        candidate = minimize(lambda y: np.sum((y-preferred)**2), preferred,
                             jac=lambda y: 2*(y-preferred), method='SLSQP',
                             constraints={'type':'ineq','fun':lambda y:coefficients@y-limits,
                                          'jac':lambda y:coefficients},
                             options={'ftol':1e-11,'maxiter':150})
        if candidate.success:
            return candidate.x
    raise ValueError(('Cannot fit the full set of post feet on the deck', run['label'],top_change.tolist()))


def place(part, a, b):
    delta = b-a
    dx, dy, dz = delta
    angles = [-np.degrees(np.arctan2(dy, np.hypot(dx,dz))), np.degrees(np.arctan2(dx,dz)),0]
    scale = xyz(part,'scale')
    scale[2] = np.linalg.norm(delta)/nominal(part)
    set_xyz(part,'position',(a+b)/2)
    set_xyz(part,'rotation',angles)
    set_xyz(part,'scale',scale)


def fit_rangefinder_extension(run, xy, before, parts, polygon, floor, ship, next_id):
    # The round platform has a small fore projection. Move the straight cut
    # at its base around the exposed perimeter while retaining the aft opening.
    first, mid, last = np.flatnonzero(before[:,2] > 18.90)
    assert mid == first+1 and last == mid+1
    source_ids = run['ids'][first:last]
    template = parts[source_ids[0]]
    radius = rail_radius(template)
    for inset in (.027,.033,.039):
        centerline = LineString(polygon.buffer(-inset, quad_segs=8).exterior.coords)
        start, end = (centerline.project(Point(p)) for p in xy[[first,last]])
        section = substring(centerline, start, end)
        assert section.length < centerline.length/2
        for tolerance in (.055,.035,.023,.013):
            ext = np.array(section.simplify(tolerance).coords)
            ext[[0,-1]] = xy[[first,last]]
            if np.linalg.norm(np.diff(ext,axis=0),axis=1).min() < .048:
                continue
            rail_pieces = [template] * (len(ext)-2) + [parts[source_ids[1]]]
            if np.all(corridor(polygon, ext, radius+.002)) and all(
                    np.isfinite(exterior(foot_profile(p,a,b)[1], floor, 1.)).all()
                    for p,a,b in zip(rail_pieces,ext,ext[1:])):
                break
        else:
            continue
        break
    else:
        raise ValueError('Cannot place rails along fore rangefinder platform projection')

    added = list(range(next_id,next_id+len(ext)-3))
    group = next(g for g in ship.findall('partGroups/group') if g.get('name') == 'Upper Screens')
    group.set('ids', group.get('ids')+','+','.join(map(str,added)))
    for i in added:
        p = deepcopy(template)
        p.set('instanceId',str(i))
        parts[i] = p
        ship.insert(list(ship).index(template)+1,p)
    run['ids'] = run['ids'][:first]+[source_ids[0],*added,source_ids[1]]+run['ids'][last:]
    reference = np.c_[ext[:,0],np.linspace(before[first,1],before[last,1],len(ext)),ext[:,1]]
    return (np.vstack([xy[:first],ext,xy[last+1:]]),
            np.vstack([before[:first],reference,before[last+1:]]), added)


def route(run, parts, floor, bearing, ship, next_id):
    polygon = outline(floor)
    before = profiles(run, parts)
    old = before[:, [0,2]]
    radius = max(rail_radius(parts[i]) for i in run['ids'])
    ref = before
    added = []
    if 'side' in run:
        if run['span'][0] == -66.5:
            # Move the stock joints to the turn and the deck width step.
            old = old.copy()
            old[1:4,1] = [-66.315,-52.70,-51.95]
            old[:,0] = np.interp(old[:,1],before[:,2],before[:,0])
        xy = longitudinal_route(polygon, old, run['side'], radius)
    else:
        xy = platform_route(polygon, old, radius, floor[:, :, [1,0,2]], [parts[i] for i in run['ids']])
        if run['platform'] == 'midfront2':
            xy, ref, added = fit_rangefinder_extension(run,xy,before,parts,polygon,floor[:, :, [1,0,2]],ship,next_id)
    heights = seat(bearing[:, :, [1,0,2]], run, xy, ref, parts)
    return np.c_[xy[:,0], heights, xy[:,1]], polygon, before, added


def edge_gaps(polygon, nodes):
    return sh.distance(sh.points(np.concatenate(list(points_on_segments(nodes[:,[0,2]], .055)))), polygon.boundary)


def segment_hits(faces, others):
    # Each row is an AABB-overlapping triangle pair. Test each edge against the other face.
    origin = others[:,0]
    u, v = others[:,1]-origin, others[:,2]-origin
    hits = []
    for j in range(3):
        p = faces[:,j]
        segment = faces[:,(j+1)%3] - p
        q = np.cross(segment,v)
        det = np.einsum('ij,ij->i',u,q)
        w = p-origin
        x = np.cross(w,u)
        safe = np.abs(det)>1e-12
        denom = np.where(safe,det,1.)
        bary_u = np.einsum('ij,ij->i',w,q)/denom
        bary_v = np.einsum('ij,ij->i',segment,x)/denom
        t = np.einsum('ij,ij->i',v,x)/denom
        hit = safe & (bary_u>=-1e-8) & (bary_v>=-1e-8) & (bary_u+bary_v<=1+1e-8) & (t>=0) & (t<=1)
        hits.extend(p[hit]+t[hit,None]*segment[hit])
    return hits


def nearby_visible_hits(mesh, deck, obstacles, exclude):
    v, f = mesh
    rail = v[f]
    lo, hi = v.min(0), v.max(0)
    affected = []
    for i, ol, oh, t in obstacles:
        if i in exclude or not np.all((ol <= hi) & (oh >= lo)):
            continue
        a, b = np.nonzero(np.all((rail.min(1)[:,None] <= t.max(1)) &
                                (rail.max(1)[:,None] >= t.min(1)),axis=-1))
        if not len(a):
            continue
        hp = segment_hits(rail[a],t[b]) + segment_hits(t[b],rail[a])
        if not hp:
            continue
        q = np.array(hp)
        above = q[:,1]-exterior(q[:,[0,2]],deck,1.)
        if np.any(above>.024):
            affected.append((i, float(above.max())))
    return affected


def world_mesh(part, stock):
    if part.get('id') in ('0','701'):
        return N.mesh(part)
    v, f = stock[part.get('id')]
    return world(part, v), f


def verify(runs, edits):
    root, base_ship, base = read(SNAPSHOT)
    final_root, ship, parts = read(MODEL)
    finished_ids = {i for run in runs for i in run['ids']}
    additional = {i for e in edits for i in e['added']}
    assert base.keys() <= parts.keys() and parts.keys()-base.keys() == additional
    assert root.attrib == final_root.attrib
    assert all(ET.tostring(a)==ET.tostring(b) for a,b in zip((p for p in root if p.tag!='ship'),
                                                           (p for p in final_root if p.tag!='ship'),strict=True))
    assert {k:v for k,v in ship.attrib.items() if k!='description'} == {
            k:v for k,v in base_ship.attrib.items() if k!='description'}
    for a,b in zip((p for p in base_ship if p.tag not in ('part','partGroups')),
                   (p for p in ship if p.tag not in ('part','partGroups')),strict=True):
        assert ET.tostring(a)==ET.tostring(b)
    for a,b in zip(base_ship.findall('partGroups/group'),ship.findall('partGroups/group'),strict=True):
        minus_added = [i for i in map(int,b.get('ids').split(',')) if i not in additional]
        assert minus_added==list(map(int,a.get('ids').split(',')))
        assert {k:v for k,v in a.attrib.items() if k!='ids'}=={k:v for k,v in b.attrib.items() if k!='ids'}
        if b.get('name')=='Upper Screens':
            assert set(map(int,b.get('ids').split(',')))>=additional
    for i in base:
        if i in finished_ids:
            assert base[i].attrib == parts[i].attrib and parts[i].get('ignorePhysics')=='true'
            for a,b in zip(base[i],parts[i],strict=True):
                if a.tag not in ('position','rotation','scale'):
                    assert ET.tostring(a)==ET.tostring(b)
        else:
            assert ET.tostring(base[i])==ET.tostring(parts[i]),i

    shell = [N.mesh(p)[0] for p in parts.values() if p.get('id')=='701']
    assert all(v[:4,2].mean() > v[4:,2].mean() and
               np.cross(v[N.F[:2,1]]-v[N.F[:2,0]],v[N.F[:2,2]]-v[N.F[:2,0]])[:,2].sum()>0 for v in shell)

    with np.load(P / 'Grozovoi_V32' / 'Native_Meshes.npz') as raw:
        stock = {k[1:]:(raw[k],raw['f'+k[1:]]) for k in raw.files if k.startswith('v')}
    obstacles = []
    for i,p in parts.items():
        if i not in finished_ids and (p.get('id') in ('0','701') or p.get('id') in stock):
            v,f = world_mesh(p,stock)
            obstacles.append((i,v.min(0),v.max(0),v[f]))

    for run, checks in zip(runs,edits,strict=True):
        floor = triangles(parts,run['floor'])
        t = triangles(parts,run['bearing'])[:,:, [1,0,2]]
        polygon = outline(floor)
        nodes = profiles(run, parts)
        shoe_depths, vertical_joints, intersections = [], [], []
        for i in run['ids']:
            p = parts[i]
            v, f = world_mesh(p, PREFABS)
            foot = v[np.abs(PREFABS[p.get('id')][0][:,1])<1e-5]
            depths = exterior(foot[:,[0,2]],t,1.) - foot[:,1]
            assert np.isfinite(depths).all() and .004 <= depths.min() <= depths.max() <= .06, (i,depths.min(),depths.max())
            shoe_depths.extend(depths)
            joints = nearby_visible_hits((v,f),t,obstacles,set(run['bearing']))
            intersections.extend((i,*j) for j in joints)
        connects = list(zip(run['ids'],run['ids'][1:]))
        if np.linalg.norm(nodes[0]-nodes[-1])<.001:
            connects.append((run['ids'][-1],run['ids'][0]))
        for a,b in connects:
            da = np.linalg.norm(end_profiles(parts[a],1)-end_profiles(parts[b],-1),axis=1)
            assert da[0]<1e-6
            vertical_joints.append(da[-1])
        gaps = edge_gaps(polygon,nodes)
        assert np.quantile(gaps,.95) <= .08 and all(polygon.covers(Point(x)) for x in nodes[:,[0,2]])
        assert max(vertical_joints,default=0.) < .034 and not intersections,(run['label'],vertical_joints,intersections)
        checks.update(foot_samples=len(shoe_depths), shoe_seat_range_m=[min(shoe_depths),max(shoe_depths)],
                      maximum_connected_top_distance_m=max(vertical_joints,default=0.),
                      visible_intersections=intersections)
        print('verification',run['label'],'foot',round(min(shoe_depths),4),round(max(shoe_depths),4),
              'joints',round(checks['maximum_connected_top_distance_m'],5),'visible intersections',intersections,flush=True)

    prior, final = report(base), report(parts)
    assert prior == final
    audit = {'input_sha256':digest(SNAPSHOT),'sha256':digest(MODEL),'part_count':len(parts),
             'repositioned_stock_rails':len(finished_ids-additional),'added_stock_rails':sorted(additional),
             'verified_701_forward':len(shell),'physics':final,'runs':edits,'in_game_checked':False}
    write_json(D/'Verification.json',audit)
    return audit


def build():
    assert digest(SOURCE) == digest(SNAPSHOT)
    root, ship, parts = read(SNAPSHOT)
    groups = {g.get('name'): [int(i) for i in g.get('ids').split(',')] for g in ship.findall('partGroups/group')}
    runs = list(decks(parts, groups))
    ids = [i for run in runs for i in run['ids']]
    assert len(ids) == len(set(ids))
    assert set(ids) == {i for i,p in parts.items() if 800 <= int(p.get('id')) <= 815}
    edits = []
    for run in runs:
        floor = triangles(parts, run['floor'])
        bearing = triangles(parts, run['bearing'])
        old_ids = list(run['ids'])
        nodes, polygon, before, added = route(run, parts, floor, bearing, ship, max(parts)+1)
        old, new = (edge_gaps(polygon,p) for p in (before,nodes))
        print(run['label'],len(run['ids']),
              'edge gaps old and new',*(np.round(np.quantile(g,(0,.5,.95,1)),4).tolist() for g in (old,new)),
              'added', len(added),flush=True)
        edits.append({'name':run['label'],'previous_ids':old_ids,'ids':run['ids'],'added':added,
                      'min_median_p95_max_before_m':np.quantile(old,(0,.5,.95,1)).tolist(),
                      'min_median_p95_max_after_m':np.quantile(new,(0,.5,.95,1)).tolist()})
        for j, i in enumerate(run['ids']):
            place(parts[i], *nodes[j:j+2])
    if ship.get('description') == 'Grozovoi V35 | 3600 t hull rebalance':
        ship.set('description', TITLE)
    ET.ElementTree(root).write(MODEL, encoding='utf-8', xml_declaration=True)
    return runs, edits


if __name__ == '__main__':
    verify(*build())
