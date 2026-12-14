from collections import Counter
from math import atan2, degrees
from pathlib import Path
import json
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / 'Grozovoi_V44'))
from build_v44 import B, ET, N, OBJ, check_forward, digest, group_ids, np, read, same_xml, write_json
from build_v39 import box, height, obj, stock
from check_v39 import intersections
from render_v39 import meshes
from shapely.geometry import MultiPoint

PREVIOUS = D.parent / 'Grozovoi_V44'
LIVE = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Grozovoi_V44.na'
BASE = D / 'input_live_V44.na'
MODEL = D / 'Grozovoi_V45.na'
ASSETS = D / 'Native_Deck_Prefabs.npz'
DESCRIPTION = 'Grozovoi V45 | Native deck fittings'
FITTINGS = 'Hull Fittings'
DECK_GROUPS = ('Deck', 'Deck Edges', 'Upper Screens')
REUSE_REELS = {'rm291_reel_340': (420, 421, 422), 'rm291_reel_341': (423, 424, 425)}
PAINT = {'hatch': '657580', 'seat': '788994', 'vent': '657580',
         'mooring': '374048', 'reel': '64717A', 'cable': '635838', 'hydrant': '536572'}


def prefabs():
    with np.load(ASSETS) as data:
        return meshes() | {k[1:]: (data[k], data['f'+k[1:]]) for k in data.files if k.startswith('v')}


def rect_direction(vertices):
    rectangle = MultiPoint(vertices[:, [0, 2]]).minimum_rotated_rectangle
    ring = np.array(rectangle.exterior.coords)[:4]
    edges = np.roll(ring, -1, axis=0) - ring
    best = edges[np.argmax(np.linalg.norm(edges, axis=1))]
    return (degrees(atan2(*best)) + 90) % 180 - 90


def rotation(yaw):
    p = ET.Element('rotation', x='0', y=str(yaw), z='0')
    return N.rotation(p)


def frame(vertices, yaw):
    matrix = rotation(yaw)
    local = vertices @ matrix
    lo, hi = local.min(0), local.max(0)
    mid = (lo + hi) * .5
    mid[1] = lo[1]
    return mid @ matrix.T, hi - lo


def native(code, meshes, center, size, yaw, color):
    v = meshes[str(code)][0]
    lo, hi = v.min(0), v.max(0)
    scale = size / (hi - lo)
    midpoint = (lo + hi) / 2
    midpoint[1] = lo[1]
    position = center - (midpoint * scale) @ rotation(yaw).T
    return stock(code, position, [0, yaw, 0], scale, PAINT[color], armor=8)


def cylinder(a, b, r0, r1, color):
    return N.make_round_hull(0, a, r0, b, r1, color=PAINT[color], armor=8, physics=False, decimals=8)


def hatch_foot(vertices, base_y):
    q = vertices[abs(vertices[:, 1] - base_y) < .008]
    lo, hi = q.min(0), q.max(0)
    return np.array([(lo[0]+hi[0])/2, base_y, (lo[2]+hi[2])/2]), hi-lo


def assemble(key, vertices, assets):
    kind = key.split('_', 1)[0]
    lo, hi = vertices.min(0), vertices.max(0)
    center, size = frame(vertices, 0)
    y = np.array([0., 1., 0.])
    if kind == 'rm060':
        center, foot = hatch_foot(vertices, lo[1])
        rad = np.mean(foot[[0, 2]]) / 2
        # Keep the established forward hatch's flush cover and adapt the total height.
        return [cylinder(center, center+y*(size[1]-.065), rad, rad, 'seat'),
                cylinder(center+y*(size[1]-.065), center+y*size[1], rad, rad*.934, 'hatch')]
    if kind == 'rm286':
        yaw = 90. if size[0] > size[2] else 0.
        center, size = frame(vertices, yaw)
        _, foot = frame(vertices[abs(vertices[:, 1] - lo[1]) < .008], yaw)
        step = size[1]*.60
        # The lid begins at the original raised seat; its internal lip hides the joint.
        base = box(center+y*step/2, [foot[0]*.983, step, foot[2]*.983], PAINT['seat'], yaw)
        lid = native(1075, assets, center+y*(step-.009),
                     [size[0],size[1]-step+.009,size[2]], yaw, 'hatch')
        return [base, lid]
    if kind in ('rm221', 'rm295'):
        code = 1252 if kind == 'rm221' else 1074
        return [native(code, assets, center, size, 0, 'vent')]
    if kind in ('rm281', 'rm282'):
        yaw = rect_direction(vertices)
        center, size = frame(vertices, yaw)
        code = 172 if kind == 'rm281' else 1099
        return [native(code, assets, center, size, yaw, 'mooring')]
    if kind in ('rm290', 'rm291'):
        # The projected maximum diameter locates the centre of the actual drum.
        # Use the centre about the native spool axis, not the object's bottom datum.
        drum = vertices[vertices[:, 1] > lo[1]+size[1]*.31]
        yaw = rect_direction(drum)
        center, size = frame(vertices, yaw)
        coil = native(176, assets, center, size, yaw, 'reel')
        pivot = B.xyz(coil, 'position')
        across = rotation(yaw)[:, 0]
        axial = size[0] * .46
        radius = min(size[2] * .475, .55 * B.xyz(coil, 'scale')[1])
        a, b = pivot-across*axial/2, pivot+across*axial/2
        return [coil, cylinder(a,b,radius,radius,'cable')]
    if kind == 'cm011':
        yaw = rect_direction(vertices)
        source_base = vertices[abs(vertices[:, 1]-lo[1]) < .008].mean(0)
        upper = vertices[vertices[:,1] > lo[1]+size[1]*.55]
        outward = (upper.max(0)+upper.min(0))/2-source_base
        if outward @ rotation(yaw)[:,2] < 0:
            yaw += 180
        return [native(166, assets, center, size, yaw, 'hydrant')]
    raise ValueError(key)


def world(pieces, assets):
    return [B.world_mesh(p, assets) for p in pieces]


def bearing_data(pieces, assets, floor, source_y):
    verts = np.concatenate([v for v, _ in world(pieces, assets)])
    base_y = verts[:,1].min()
    foot = verts[verts[:,1] <= base_y + .008]
    hull = MultiPoint(foot[:,[0,2]]).convex_hull
    ring = np.array(hull.exterior.coords)[:-1]
    # Probe just inside the footprint to avoid a numerical seam on the deck.
    mid = np.array(hull.centroid.coords[0])
    ring = mid + .995*(ring-mid)
    sample = np.r_[ring, (ring+np.roll(ring,-1,axis=0))/2,mid[None,:]]
    nearby = np.all((floor[:,:,[0,2]].min(1) <= sample.max(0)+.01) &
                    (floor[:,:,[0,2]].max(1) >= sample.min(0)-.01), axis=1)
    level = (floor[:,:,1].max(1) >= source_y-.16) & (floor[:,:,1].min(1) <= source_y+.17)
    return height(floor[nearby & level], sample), base_y


def move(part, vector):
    B.set_xyz(part, 'position', B.xyz(part, 'position') + np.array(vector))


def floor_surface(parts, groups):
    t = B.triangles(parts, [i for group in DECK_GROUPS for i in groups[group]])
    n = np.cross(t[:,1]-t[:,0], t[:,2]-t[:,0])
    return t[(n[:,1]>.8*np.linalg.norm(n,axis=1)) & (t[:,:,1].max(1)>2.5)]


def fitting_positions():
    budget = json.loads((PREVIOUS/'Detail_Budget.json').read_text('utf-8'))
    assert budget['sha256'] == digest(BASE)
    return [(r['category'], key) for r in budget['result'] for key, _, _ in r['candidates']]


def site_geometry(parts, sites, assets):
    result = {}
    for site in sites:
        geom = world([parts[i] for i in site['mesh_parts']], assets)
        result[site['obj']] = np.concatenate([v[f] for v,f in geom])
    return result


def build():
    root, ship, parts = read(BASE)
    assert len(parts) == 4300 and digest(BASE) == digest(LIVE)
    sources, assets = obj(), prefabs()
    groups = group_ids(ship)
    floor = floor_surface(parts, groups)
    membership = next(g for g in ship.findall('partGroups/group') if g.get('name') == FITTINGS)
    next_id = max(parts)+1
    sites = []
    for category, key in fitting_positions():
        vertices = np.unique(sources[key].reshape(-1,3).round(8), axis=0)
        y0 = vertices[:,1].min()
        reuse = REUSE_REELS.get(key)
        ids = list(reuse) if reuse else []
        if reuse:
            pieces = [parts[i] for i in reuse[:-1]]
            v = np.concatenate([p for p,_ in world(pieces,assets)])
            delta = (vertices.min(0)+vertices.max(0)-v.min(0)-v.max(0))/2
            delta[1] = y0-v[:,1].min()
            for i in reuse:
                move(parts[i],delta)
        else:
            pieces = assemble(key, vertices, assets)
        values, base_y = bearing_data(pieces, assets, floor, y0)
        assert np.isfinite(values).all(), (key, values)
        dy = float(values.min()-base_y-.009)
        assert abs(dy) <= .16 and np.ptp(values) <= .11, (key, dy, values)
        if reuse:
            for i in reuse:
                move(parts[i], [0,dy,0])
        else:
            for i, part in enumerate(pieces,next_id):
                move(part, [0, dy, 0])
                part.set('instanceId', str(i))
                ship.insert(0, part)
                ids.append(i)
            next_id += len(pieces)
        sites.append({'obj':key, 'category': category, 'parts':ids,
                      'mesh_parts':ids[:-1] if reuse else ids, 'reused':bool(reuse),
                      'codes':[int(piece.get('id')) for piece in pieces],
                      'source_center_m':((vertices.min(0)+vertices.max(0))/2).round(5).tolist()})
    membership.set('ids', membership.get('ids')+','+','.join(
        str(i) for row in sites if not row['reused'] for i in row['parts']))
    ship.set('description',DESCRIPTION)
    ET.indent(root,space='  ')
    ET.ElementTree(root).write(MODEL,encoding='utf-8',xml_declaration=True)
    return sites


def check_clearance(old, site_meshes, assets, sites):
    present = {i:B.world_mesh(p,assets) for i,p in old.items()
               if p.get('isCustomPart')!='true' and p.get('id') in assets.keys() | {'0','701'}}
    index = np.array(list(present))
    lowers = np.array([v.min(0) for v,_ in present.values()])
    uppers = np.array([v.max(0) for v,_ in present.values()])
    collisions = []
    for s in sites:
        a = site_meshes[s['obj']]
        lo, hi = a.min((0,1)), a.max((0,1))
        # Fixed hull, deck and other nearby parts may intersect the sunken foot.
        near = index[np.all((uppers>=lo)&(lowers<=hi),axis=1)]
        for i in near:
            v,f = present[i]
            hits = intersections(a,v[f])
            if len(hits) and hits[:,1].max() > s['bearing_m'][1]+.018:
                collisions.append((s['obj'], int(i), old[i].get('id'),
                                   float(hits[:,1].max()-s['bearing_m'][1]),len(hits)))
    overlaps=[]
    keys=list(site_meshes)
    for j,k in enumerate(keys):
        a=site_meshes[k]
        for l in keys[j+1:]:
            b=site_meshes[l]
            if np.all((a.min((0,1))<=b.max((0,1)))&(a.max((0,1))>=b.min((0,1)))):
                hits=intersections(a,b)
                if len(hits):
                    overlaps.append((k,l,len(hits)))
    return collisions,overlaps,present


def verify(sites):
    a, base_ship, old = read(BASE)
    b, ship, parts = read(MODEL)
    added = [i for s in sites if not s['reused'] for i in s['parts']]
    moved = {i for s in sites if s['reused'] for i in s['parts']}
    assert parts.keys()-old.keys()==set(added) and old.keys()<=parts.keys() and len(parts)<=4500
    assert len(added)==len(set(added)) and len(sites)==60
    assert a.attrib==b.attrib and [ET.tostring(e) for e in a if e.tag!='ship']==[ET.tostring(e) for e in b if e.tag!='ship']
    assert all(same_xml(p, parts[i]) for i,p in old.items() if i not in moved)
    for key, ids in REUSE_REELS.items():
        shifts=[]
        for i in ids:
            original, adjusted = old[i], parts[i]
            assert original.attrib == adjusted.attrib
            assert all(same_xml(p, q) for p,q in zip(original,adjusted,strict=True) if p.tag!='position')
            shifts.append(B.xyz(adjusted,'position')-B.xyz(original,'position'))
        assert np.allclose(shifts,shifts[0],atol=1e-7), key
    assert ship.attrib==dict(base_ship.attrib,description=DESCRIPTION)
    assert [ET.tostring(e) for e in base_ship if e.tag not in ('part','partGroups')]==[
        ET.tostring(e) for e in ship if e.tag not in ('part','partGroups')]
    before, after = group_ids(base_ship), group_ids(ship)
    assert before.keys()==after.keys()
    assert all(before[k]+(added if k==FITTINGS else [])==after[k] for k in before)
    assert all(parts[i].get('ignorePhysics')=='true' for i in added)
    assert all(parts[i].get('id')!='701' and parts[i].get('isCustomPart') is None for i in added)
    assets = prefabs()
    source = obj()
    floor = floor_surface(old, before)
    site_meshes = site_geometry(parts, sites, assets)
    for s in sites:
        src = source[s['obj']]
        t = site_meshes[s['obj']]
        lo, hi = t.min((0,1)), t.max((0,1))
        seat, bottom = bearing_data([parts[i] for i in s['mesh_parts']], assets, floor, src[:,:,1].min())
        assert np.isfinite(seat).all() and .0089 <= min(seat)-bottom <= .0091
        assert np.ptp(seat) <= .11
        s['bearing_m'] = [float(min(seat)),float(max(seat))]
        s['world_bounds_m'] = [lo.round(5).tolist(),hi.round(5).tolist()]
        error = (lo+hi-src.min((0,1))-src.max((0,1)))/2
        s['center_delta_m'] = error.round(5).tolist()
        y_tol = .19 if s['reused'] else .16
        assert np.linalg.norm(error[[0,2]])<.14 and abs(error[1])<y_tol,(s['obj'], error)
        for i in s['mesh_parts']:
            if parts[i].get('id') == '0':
                v,f = N.mesh(parts[i])
                volume = N.volume(v,f)
                assert (abs(volume) if s['reused'] else volume) > 1.e-6
    obstacles = {i:p for i,p in old.items() if i not in moved}
    collisions,overlaps,present = check_clearance(obstacles, site_meshes, assets, sites)
    print('Clearance:',collisions,overlaps,flush=True)
    assert not collisions and not overlaps
    report = {'input_sha256':digest(BASE), 'sha256':digest(MODEL), 'obj_sha256':digest(OBJ),
              'native_prefab_mesh_sha256':digest(ASSETS), 'obj_scale':15, 'parts':len(parts), 'part_limit':4500,
              'parts_added':len(added), 'original_parts':len(old), 'sites':sites,
              'moved_original_ids':sorted(moved),
              'stock_code_counts':dict(sorted(Counter(int(parts[i].get('id')) for i in added).items())),
              'stock_701_forward_count':check_forward(parts), 'contacts_above_deck':collisions,
              'touching_new_sites':overlaps,
              'codes_without_clearance_mesh':sorted({p.get('id') for i,p in obstacles.items() if i not in present},key=int),
              'game_load_checked':False}
    write_json(D/'Verification.json',report)
    print(len(parts),len(added),report['stock_code_counts'],flush=True)


if __name__ == '__main__':
    verify(build())

