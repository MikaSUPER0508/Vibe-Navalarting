from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile
import json
import math
import os
import sys

from hydro_v52 import ASSEMBLY, BASE, D, F, Hydro, N, SPECS, TARGET_MASS, WATERLINE, curve
from hydro_v52 import digest, np, read, summarize, vector

LIVE = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Grozovoi_V51.na'
MODEL = D / 'Grozovoi_V52.na'
HASH = 'd6ce10033e2d2e3602488cbd9c6df002ffeaf3860c64a95c8614956a22c737fc'
HULL_GROUPS = ('Hull Midbody', 'Bow Hull', 'Stern Hull')
SLOPE = 3911.65  # m³/m from the calibrated V35 curve near the painted waterline.
BALLAST_Y = -3.38
BALLAST_SCALE = np.array([1.50, .95/3., 3.0])


def groups(ship):
    return {g.get('name'): set(map(int, g.get('ids').split(','))) for g in ship.findall('partGroups/group')}


def decimal(value):
    return N.fmt(value, 10)


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def counterweight(i, hydro, before):
    spec = hydro.spec['stock']['1629']
    assert 'Part_Counterweight' in spec['components'] and spec['volume'] == 27.
    part = ET.Element('part', {'id': '1629', 'instanceId': str(i), 'ignorePhysics': 'true'})
    weights = before.masses.astype(float)
    volumes = before.volumes.astype(float)
    pos = before.positions.astype(float)
    size = F(spec['volume'] * abs(np.prod(BALLAST_SCALE.astype(F), dtype=F)))
    required_mass = TARGET_MASS - float(np.cumsum(before.masses, dtype=F)[-1])
    # Match the transverse and longitudinal moments about the new buoyancy center.
    mv = weights.sum() + required_mass
    vv = volumes.sum() + size
    wanted = ((volumes @ pos)*mv - (weights @ pos)*vv) / (required_mass*vv - size*mv)
    wanted[1] = BALLAST_Y
    ET.SubElement(part, 'position', dict(zip('xyz', map(decimal, wanted))))
    ET.SubElement(part, 'rotation', dict.fromkeys('xyz', '0'))
    ET.SubElement(part, 'scale', dict(zip('xyz', map(decimal, BALLAST_SCALE))))
    ET.SubElement(part, 'color', hex='685443', gloss='0')
    ET.SubElement(part, 'armor', value=str(spec['armor']))
    ET.SubElement(part, 'counterweight', density=decimal(required_mass/size))
    return part


def shifted_keys(data, chosen):
    active = np.isin(data.ids, list(chosen))
    where = np.flatnonzero(active)
    where = where[np.argsort(data.positions[where, 2])]
    volumes = data.volumes
    levels = data.positions[:, 1].copy()
    offsets = np.cumsum(volumes[where].astype(float)) / SLOPE

    def at(start_y):
        levels[where] = (offsets + start_y).astype(F)
        return float(np.interp(WATERLINE, *curve(levels, volumes)))

    low, high = -.35, .10
    assert at(low) > TARGET_MASS > at(high)
    for _ in range(37):
        mid = (low+high)*.5
        if at(mid) >= TARGET_MASS:
            low = mid
        else:
            high = mid
    result = min((low, high), key=lambda q: abs(at(q) - TARGET_MASS))
    assert abs(at(result) - TARGET_MASS) < .02
    return dict(zip(map(int, data.ids[where]), offsets+result))


def shift_pivot(part, to_y):
    pos = part.find('position')
    motion = np.array([0., to_y-float(pos.get('y')), 0.])
    scale = np.array([float(part.find('scale').get(k)) for k in 'xyz'])
    local = (motion @ N.rotation(part.find('rotation'))) / scale
    pos.set('y', decimal(to_y))
    nodes = part.find('vertexData')
    for i in N.PRE:
        for axis, amount in zip('xyz', local):
            if abs(amount) > 1e-12:
                key = i+axis
                nodes.set(key, decimal(float(nodes.get(key))-amount))


def half_beam(tris, yz, sign):
    a = tris[:, 0]
    u, v = tris[:, 1]-a, tris[:, 2]-a
    det = u[:, 1]*v[:, 2] - u[:, 2]*v[:, 1]
    valid = abs(det) > 1e-11
    a, u, v, det = a[valid], u[valid], v[valid], det[valid]
    dy, dz = (yz[:, None] - a[None, :, 1:]).transpose(2, 0, 1)
    s = (dy*v[:, 2] - dz*v[:, 1]) / det
    t = (dz*u[:, 1] - dy*u[:, 2]) / det
    inside = (s >= -1e-8) & (t >= -1e-8) & (s+t <= 1+1e-8)
    x = a[:, 0] + s*u[:, 0] + t*v[:, 0]
    return np.where(inside, x*sign, -np.inf).max(axis=1)


def ballast_clearance(parts, hull, ballast):
    pos = vector(ballast.find('position')).astype(float)
    dimensions = 3 * vector(ballast.find('scale')).astype(float)
    lo, hi = pos-dimensions/2, pos+dimensions/2
    pieces = []
    lowest = math.inf
    for i in hull:
        v, f = N.mesh(parts[i])
        lowest = min(lowest, float(v[:, 1].min()))
        a, b = v.min(0), v.max(0)
        if b[1] >= lo[1] and a[1] <= hi[1] and b[2] >= lo[2] and a[2] <= hi[2]:
            pieces.extend(v[f])
    t = np.array(pieces)
    y, z = np.meshgrid(np.linspace(lo[1],hi[1],13), np.linspace(lo[2],hi[2],51))
    yz = np.c_[y.ravel(),z.ravel()]
    clearance = min(float((half_beam(t, yz, s) - x).min()) for s,x in ((1, hi[0]), (-1, -lo[0])))
    assert clearance > .10, clearance
    return clearance, lowest


def unchanged(a, b):
    return (a.tag == b.tag and a.attrib == b.attrib and (a.text or '').strip() == (b.text or '').strip()
            and len(a) == len(b) and all(unchanged(c,d) for c,d in zip(a,b)))


def verify(hydro, ids, ballast_id, pivot_audit, before, v50):
    r0, s0, old = read(BASE)
    r, s, p = read(MODEL)
    assert p.keys()-old.keys() == {ballast_id} and not (old.keys()-p.keys())
    assert len(p) == 4688 and list(old) == [i for i in p if i != ballast_id]
    assert groups(s) == groups(s0)
    assert {k:v for k,v in s.attrib.items() if k != 'description'} == {
        k:v for k,v in s0.attrib.items() if k != 'description'}
    for one, two in ((r0, r),(s0, s)):
        sel = ('ship', 'part')
        assert all(unchanged(a,b) for a,b in zip(
            [a for a in one if a.tag not in sel], [b for b in two if b.tag not in sel], strict=True))
    max_motion = 0.
    forwards = 0
    stripes = 0
    for i, item in p.items():
        if i != ballast_id:
            prior = old[i]
            if i in ids:
                a,_ = N.mesh(prior)
                b,_ = N.mesh(item)
                drift = float(np.linalg.norm(b-a,axis=1).max())
                max_motion = max(max_motion, drift)
                assert item.attrib == prior.attrib
                assert unchanged(prior.find('armor'),item.find('armor'))
                for child in item:
                    if child.tag not in ('position', 'vertexData'):
                        assert unchanged(child, prior.find(child.tag))
                assert np.isclose(float(item.find('position').get('y')), pivot_audit[i]['after_y_m'], atol=1e-8)
                assert all(item.find('position').get(v)==prior.find('position').get(v) for v in 'xz')
            else:
                assert unchanged(prior,item), i
        if item.get('id') == '701':
            v,f = N.mesh(item)
            t = v[f[:2]]
            assert v[:4,2].mean() > v[4:,2].mean() and np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,2].sum()>0, i
            forwards += 1
            if item.find('color').get('hex') == 'ADABA8' and abs(v[:,1].min()-WATERLINE) < .001:
                stripes += 1
    assert stripes >= 70 and max_motion < 1e-6
    ballast = p[ballast_id]
    assert ballast.get('id') == '1629' and ballast.get('ignorePhysics') == 'true'
    body = set.union(*(groups(s)[k] for k in HULL_GROUPS))
    clearance, keel = ballast_clearance(p, body, ballast)
    after_rows = hydro.rows(p)
    after = summarize(after_rows)
    assert abs(after['mass_t']-TARGET_MASS) < .01
    assert abs(after['waterline_y_m']-WATERLINE) < .0003
    assert abs(after['volume_at_design_m3']-TARGET_MASS) < .025
    assert max(abs(after['mass_minus_buoyancy_m'][j]) for j in (0,2)) < .002
    assert after['mass_minus_buoyancy_m'][1] < -.65
    assert sum('ignorePhysics' not in q.attrib for q in p.values()) == 1925
    y, v = curve(after_rows.positions[:,1],after_rows.volumes)
    height_checks = [-.10, -.05, 0.0, .05, .10, .125, .15, .175, .20, .25]
    return {'input_sha256': HASH, 'sha256': digest(MODEL), 'steam_build': 26890371,
            'assembly_sha256': digest(ASSEMBLY), 'stats_asset_sha256': digest(SPECS),
            'parts': len(p), 'physically_enabled_part_flags': 1925, 'paint_lower_edge_y_m': WATERLINE,
            'paint_sections_checked': stripes, 'all_701_forward_verified': forwards,
            'max_existing_geometry_world_motion_m': max_motion,
            'input_v50_comparison': v50, 'before_v51': before, 'v52': after,
            'pivot_adjustments_m': pivot_audit, 'displacement_curve_m3': list(zip(height_checks,np.interp(height_checks,y,v).tolist())),
            'hull_geometric_draft_m': after['waterline_y_m'] - keel, 'hull_keel_m': keel,
            'ballast': {'instance': ballast_id, 'id': '1629', 'density_t_per_m3': float(ballast.find('counterweight').get('density')),
                        'dimensions_m': (3*vector(ballast.find('scale'))).tolist(),
                        'position_m': vector(ballast.find('position')).tolist(), 'min_shell_clearance_m': clearance,
                        'mass_t': float(after_rows.masses[after_rows.ids==ballast_id][0]), 'ignore_physics': True},
            'game_load_checked': False}


def build():
    assert digest(BASE) == HASH
    hydro = Hydro()
    root, ship, parts = read(BASE)
    initial = hydro.rows(parts)
    before = summarize(initial)
    v50 = summarize(hydro.rows(read(D.parent/'Grozovoi_V51/input_user_V50.na')[2]))
    previous_calibrated = summarize(hydro.rows(read(D.parent/'Grozovoi_V37/Grozovoi_V37.na')[2]))
    assert v50 == before and abs(previous_calibrated['mass_t']-3600) < .01
    assert abs(previous_calibrated['waterline_y_m']-WATERLINE) < .0003
    assert before['mass_t'] < TARGET_MASS and before['waterline_y_m'] > WATERLINE

    chosen = {i for i in groups(ship)['Hull Midbody'] if parts[i].get('id') == '701'
              and parts[i].find('color').get('hex') == '685443'
              and abs(float(parts[i].find('position').get('y')) - .19765) < .00002
              and 'ignorePhysics' not in parts[i].attrib}
    assert len(chosen) == 13
    assert all(abs(float(parts[i].find('position').get('x'))) < .0001 for i in chosen)
    new_id = max(parts) + 1
    weight = counterweight(new_id, hydro, initial)
    ship.insert(max(j for j,child in enumerate(ship) if child.tag=='part')+1, weight)
    parts[new_id] = weight
    offsets = shifted_keys(hydro.rows(parts), chosen)
    changes = {}
    for i,y in offsets.items():
        changes[i] = {'before_y_m': float(parts[i].find('position').get('y')), 'after_y_m': float(y)}
        shift_pivot(parts[i], y)
    ship.set('description', 'Grozovoi V52 | 3600 t and painted waterline')
    ET.indent(root, space='  ')
    ET.ElementTree(root).write(MODEL, encoding='utf-8', xml_declaration=True)
    result = verify(hydro, chosen, new_id, changes, before, v50)
    result['archived_v37_reference'] = previous_calibrated
    write_json(D/'Verification.json', result)
    print(result['v52'], result['ballast'], flush=True)


def publish():
    check = D/'Verification.json'
    data = json.loads(check.read_text(encoding='utf-8'))
    target = LIVE.with_name(MODEL.name)
    assert digest(LIVE) == digest(BASE) == data['input_sha256'] == HASH
    assert digest(MODEL) == data['sha256']
    if not target.exists():
        with NamedTemporaryFile(dir=target.parent,prefix='.Grozovoi_V52_',suffix='.tmp',delete=False) as f:
            temp=Path(f.name)
            f.write(MODEL.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        try:
            assert digest(LIVE)==HASH and digest(temp)==data['sha256']
            temp.rename(target)
        finally:
            temp.unlink(missing_ok=True)
    assert digest(target)==data['sha256']
    receipt = D/'Installation.json'
    write_json(receipt,{'source':str(LIVE),'source_sha256':HASH,'target':str(target),'sha256':data['sha256'],
                       'game_load_checked':False})
    archive = D/'Grozovoi_V52_Delivery.zip'
    files = [MODEL, BASE, SPECS, check, receipt, D/'extract_v52.py', D/'hydro_v52.py', Path(__file__)]
    with ZipFile(archive, 'w', ZIP_DEFLATED, compresslevel=8) as z:
        for f in files:
            z.write(f,f.name)
    with ZipFile(archive) as z:
        assert z.testzip() is None and all(z.read(f.name)==f.read_bytes() for f in files)
    print(target, data['sha256'])


if __name__ == '__main__':
    (publish if '--publish' in sys.argv else build)()
