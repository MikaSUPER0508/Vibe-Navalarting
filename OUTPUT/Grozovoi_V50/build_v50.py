from collections import Counter
from pathlib import Path
import json
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / 'Grozovoi_V49'))
import build_v49 as previous
from build_v49 import B, ET, N, OBJ, LIMIT, digest, forward, group_ids, np, obj, read, write_json
from build_v46 import vertex_part
from check_v40 import same_xml
from check_v41 import point_distances
from gear_v46 import height

LIVE = previous.LIVE.with_name('Grozovoi_V49.na')
BASE = D / 'input_user_V49.na'
MODEL = D / 'Grozovoi_V50.na'
SHA = '916824bf496e35b14d4fcd71a6bd8dbd24a008f450e7d1ae8d0f0e2cbdf775c7'
TRACKS = ((16302, 770), (16313, 782), (16312, 104), (16323, 93))
MARKED = {i for i, _ in TRACKS}
COLOR = '41525E'


def deck_triangles(ship, parts):
    t = B.triangles(parts, group_ids(ship)['Deck'])
    n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    return t[(n[:, 1] > .8*np.linalg.norm(n, axis=1)) & (t[:, :, 1].min(1) > 3.42) &
             (t[:, :, 1].max(1) < 3.85) & (t[:, :, 2].max(1) > -46.) &
             (t[:, :, 2].min(1) < -8.9)]


def deck_heights(deck, xz):
    # A game-serialized plank edge can differ from its mate by a few microns.
    shifts = (0, -.00006, .00006)
    return np.maximum.reduce([height(deck, xz + [0, z]) for z in shifts])


def front_corners(part):
    v = N.mesh(part)[0][:4]
    rs = np.array(sorted(v, key=lambda q: (abs(q[0]), q[1])))
    return rs[[0, 2, 1, 3]]


def source_stations(tri):
    v = np.unique(tri.reshape(-1, 3).round(6), axis=0)
    xs = sorted(set(v[:, 0]), key=abs)
    zs = sorted(set(v[:, 2]))
    assert len(xs) == 2 and len(zs) == 5
    stations = []
    for z in zs:
        sheet = []
        for x in xs:
            raw = v[v[:, 0] == x]
            here = raw[raw[:, 2] == z]
            base = raw[raw[:, 1] < 3.548]
            footprint = np.interp(z, base[:, 2][np.argsort(base[:, 2])],
                                  base[:, 1][np.argsort(base[:, 2])])
            sheet.append(([x, footprint, z], [x, max(here[:, 1]), z]))
        stations.append(np.asarray(sheet)[[0, 1], :].transpose(1, 0, 2).reshape(4, 3))
    assert np.linalg.norm(stations[0][2:] - stations[0][:2], axis=1).min() > .06
    return stations


def track_nodes(mark, source, deck):
    raw = source_stations(source)
    start = front_corners(mark)
    assert np.max(np.abs(start[:, [0, 2]] - raw[0][:, [0, 2]])) < .001
    nodes = [start]
    for q in raw[1:]:
        surface = deck_heights(deck, q[:2, [0, 2]])
        assert np.isfinite(surface).all()
        shift = surface - .012 - q[:2, 1]
        nodes.append(q + np.tile(np.c_[np.zeros(2), shift, np.zeros(2)], (2, 1)))
    return np.array(nodes), np.array(raw)


def build():
    assert digest(BASE) == SHA
    root, ship, parts = read(BASE)
    deck = deck_triangles(ship, parts)
    groups = group_ids(ship)
    deck_edges = next(g for g in ship.findall('partGroups/group') if g.get('name') == 'Deck Edges')
    midback = previous.previous.split(obj()['midback_99'])
    stats = []
    next_id = max(parts) + 1
    for mark, src in TRACKS:
        p = parts[mark]
        assert mark in groups['Deck Edges'] and p.find('color').get('hex') == 'FF0000'
        headings, raw = track_nodes(p, midback[src], deck)
        p.find('color').attrib.update(hex=COLOR, gloss='0')
        ids = []
        for a, b in zip(headings, headings[1:]):
            part, _ = vertex_part(np.r_[a, b], COLOR, physics=False)
            part.set('instanceId', str(next_id))
            ship.insert(0, part)
            ids.append(next_id)
            next_id += 1
        groups['Deck Edges'].extend(ids)
        stats.append({'anchor': mark, 'source_component': src, 'added': ids,
                      'source_sections': raw.tolist(), 'sections': headings.tolist()})
    deck_edges.set('ids', ','.join(map(str, groups['Deck Edges'])))
    ship.set('description', 'Grozovoi V50 | Four deck guides extended towards the bow')
    ET.indent(root, space='  ')
    ET.ElementTree(root).write(MODEL, encoding='utf-8', xml_declaration=True)
    write_json(D / 'Construction.json', {'input_sha256': SHA, 'obj': str(OBJ), 'obj_sha256': digest(OBJ),
                                        'obj_scale': 15, 'obj_object': 'midback_99', 'guides': stats})


def triangle_mesh(parts, ids):
    return np.concatenate([v[f] for i in ids for v, f in [N.mesh(parts[i])]])


def verify():
    construction = json.loads((D / 'Construction.json').read_text(encoding='utf-8'))
    r0, s0, p0 = read(BASE)
    root, ship, parts = read(MODEL)
    assert digest(BASE) == SHA and construction['obj_sha256'] == digest(OBJ)
    assert len(ship.findall('part')) == len(parts) <= LIMIT
    stats = construction['guides']
    added = [i for row in stats for i in row['added']]
    original = group_ids(s0)
    assert group_ids(ship) == (original | {'Deck Edges': original['Deck Edges'] + added})
    assert parts.keys() - p0.keys() == set(added) and not (p0.keys() - parts.keys())
    assert all(same_xml(a, b) for a, b in zip(
        [x for x in r0 if x.tag != 'ship'], [x for x in root if x.tag != 'ship'], strict=True))
    assert all(same_xml(a, b) for a, b in zip(
        [x for x in s0 if x.tag not in ('part', 'partGroups')],
        [x for x in ship if x.tag not in ('part', 'partGroups')], strict=True))
    assert {k:v for k,v in ship.attrib.items() if k != 'description'} == {
        k:v for k,v in s0.attrib.items() if k != 'description'}
    for i, old in p0.items():
        if i in MARKED:
            old.find('color').attrib.update(hex=COLOR, gloss='0')
        assert same_xml(old, parts[i]), i
    for i, p in parts.items():
        if p.get('id') == '701':
            assert forward(N.mesh(p)[0]), i
    deck = deck_triangles(ship, parts)
    for row in stats:
        nodes = np.array(row['sections'])
        ids = row['added']
        errors = []
        for a, b, station in zip([row['anchor']] + ids, ids, nodes):
            perimeter = station[[0, 1, 3, 2]]
            sample = np.concatenate([np.linspace(x, y, 51) for x, y in
                                     zip(perimeter, np.roll(perimeter, 1, axis=0))])
            errors.append(max(point_distances(sample, triangle_mesh(parts, [i])).max() for i in (a, b)))
        assert max(errors) < .001
        route = triangle_mesh(parts, ids)
        for i in ids:
            p = parts[i]
            v, f = N.mesh(p)
            assert p.get('ignorePhysics') == 'true' and N.volume(v, f) > 0
        z = np.linspace(nodes[0, :, 2].max()+.00001, nodes[-1, 0, 2]-.00001, 1201)
        x = np.linspace(*nodes[-1, :2, 0], 5)
        xx, zz = np.meshgrid(x, z)
        xz = np.c_[xx.ravel(), zz.ravel()]
        top = height(route, xz)
        bottom = -height(route * [1, -1, 1], xz)
        support = np.concatenate([deck_heights(deck, q) for q in np.array_split(xz, 9)])
        seat, visible = support - bottom, top - support
        assert np.isfinite(np.r_[seat, visible]).all()
        assert min(seat) > .006 and max(seat) < .018
        assert min(visible) > .048 and max(visible) < .108
        row['max_joint_m'] = float(max(errors))
        row['embed_m'] = [float(min(seat)), float(max(seat))]
        row['visible_height_m'] = [float(min(visible)), float(max(visible))]
        row['sample_points'] = len(xz)
    result = {'input_sha256': SHA, 'sha256': digest(MODEL), 'input_parts': len(p0), 'parts': len(parts),
              'added_parts': len(added), 'by_id': dict(Counter(p.get('id') for p in parts.values())),
              'game_load_checked': False, 'guides': stats}
    write_json(D / 'Verification.json', result)
    print('Parts:', len(parts), 'Maximum joint (mm):', max(r['max_joint_m'] for r in stats) * 1000)


if __name__ == '__main__':
    build()
    verify()
