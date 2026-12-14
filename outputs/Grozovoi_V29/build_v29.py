from collections import Counter
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / 'Grozovoi_V28'))
from survey_v28 import A, B, N, R, S, T, V, json, np
from rails_v28 import seat_func, exterior

BASE = D / 'input_live_V28.na'
MODEL = D / 'Grozovoi_V29.na'
LIVE = T.PETRO.with_name('Grozovoi_V28.na')
V28 = D.parent / 'Grozovoi_V28'
DESCRIPTION = 'Grozovoi V29 | Native guardrails'
NOMINAL = np.array([1, 2, 3, 5, 3, 6, 9, 15], float)
BAYS = np.array([1, 2, 3, 5, 1, 2, 3, 5], int)
MAIN = 'Deck Edges'
UPPER = 'Upper Screens'
EMBED = .023
MAX_EDGE_X = .022
MAX_EDGE_Y = .012


def rail_source():
    return json.loads((V28 / 'Build.json').read_text('utf-8'))['rails']


def read_prefabs():
    with np.load(D / 'Native_Meshes.npz') as z:
        return {key[1:]: (z[key], z['f' + key[1:]]) for key in z.files if key.startswith('v')}


def kind_for(length, upper):
    stretch = length / NOMINAL
    pitch = length / BAYS
    pitch_limit = 2.65 if upper else 3.30
    cost = np.log(stretch)**2 + 2.5 * np.maximum(pitch - pitch_limit, 0.)**2
    index = int(np.argmin(cost))
    code = (808 if upper else 800) + index
    return code, NOMINAL[index], BAYS[index], float(cost[index])


def plan_run(run, tri):
    upper = run['support'] == UPPER
    seat = seat_func(tri, run['side'], run['offset_m'])
    lo, hi = run['span']
    stations = np.linspace(lo, hi, int(np.ceil((hi-lo)/.145))+1)
    if upper:
        corners = tri[:,:,2].ravel()
        stations = np.union1d(stations, corners[(corners > lo) & (corners < hi)].round(6))
    points = np.array([seat(z) for z in stations])
    if run['span'][0] == -66.50:
        # Fair the route inward at the step in the aft deck edge near Z=-52.
        # Stay on the deck instead of following its 0.11 m transverse jump.
        z = points[:, 2]
        fade = np.clip((z + 55.) / 3., 0., 1.)
        shift = .111 * (fade * fade * (3. - 2. * fade))
        points[z < -52., 0] -= run['side'] * shift[z < -52.]
        points[:, 1] = exterior(points[:, [0,2]], tri[:, :, [1,0,2]], 1.)
    n = len(points)
    costs = np.full(n, np.inf)
    costs[0] = 0
    prev = np.full(n, -1)
    for j in range(1, n):
        start = np.searchsorted(points[:, 2], points[j,2] - 15.5)
        for i in range(start, j):
            a, b = points[i], points[j]
            span = b[2] - a[2]
            delta = b - a
            length = np.linalg.norm(delta)
            if not .35 <= length <= 15.5 or not np.isfinite(costs[i]):
                continue
            t = (points[i:j+1, 2] - a[2]) / span
            error = np.abs(points[i:j+1, :2] - (a[:2] + t[:,None] * delta[:2]))
            peak_x, peak_y = error.max(0)
            if peak_x > MAX_EDGE_X or peak_y > MAX_EDGE_Y:
                continue
            _, _, _, distortion = kind_for(length, upper)
            cost = costs[i] + 1 + .16*distortion + .07*(peak_x/MAX_EDGE_X)**2
            if cost < costs[j]:
                costs[j], prev[j] = cost, i
    ends = [n-1]
    while ends[-1]:
        parent = int(prev[ends[-1]])
        assert parent >= 0, (run['span'], run['side'], points[ends[-1]])
        ends.append(parent)
    nodes = points[ends[::-1]].copy()
    if lo == -66.50:
        # Seat the short transom turn deeper so its top post meets the
        # longitudinal section without following the local deck bevel.
        nodes[0, 1] = nodes[1, 1] + .002
    if lo == 53.30:
        # Ease the pitch change across the foredeck break. Both post feet
        # still seat in the deck when the shared joint is raised slightly.
        assert len(nodes) == 3
        nodes[1, 1] += .017
    return nodes


def element(a, b, upper, color):
    delta = b - a
    code, nominal, bays, _ = kind_for(np.linalg.norm(delta), upper)
    angle = [np.degrees(-np.arctan2(delta[1], np.hypot(delta[0],delta[2]))),
             np.degrees(np.arctan2(delta[0],delta[2])), 0.]
    scale = [1., (.76+EMBED)/.70 if upper else (1.108+EMBED)/1.05, np.linalg.norm(delta)/nominal]
    position = (a+b)/2 - [0, EMBED, 0]
    rail = ET.Element('part', id=str(code), instanceId='0', ignorePhysics='true')
    for key, xyz in [('position', position), ('rotation', angle), ('scale', scale)]:
        ET.SubElement(rail, key, **dict(zip('xyz', (N.fmt(v, 8) for v in xyz))))
    ET.SubElement(rail, 'color', hex=color)
    ET.SubElement(rail, 'armor', value='5')
    return rail


def build():
    ship, parts, group = R.read(BASE)
    _, previous, _ = R.read(V28 / 'Grozovoi_V28.na')
    runs = rail_source()
    old = {i for run in runs for i in run['post_ids'] + run['rails']}
    assert len(old) == 340 and len(parts) == 3730
    assert all(parts[i].get('id') == '0' and
               np.max(np.abs(R.geom(parts[i])[0] - R.geom(previous[i])[0])) < .001
               for i in old)
    color, = {parts[i].find('color').get('hex') for i in old}
    floor = {MAIN: V.cat(parts, group['Deck']), UPPER: V.cat(parts, T.v26['aft']['floor'])}
    S.INPUT, S.OUT, S.MODEL = BASE, D, MODEL
    edit = S.Ship()
    for i in sorted(old):
        edit.remove(i, 'Replaced by stocked rail sections')
    sections = []
    for run in runs:
        group_name = run['support']
        upper = group_name == UPPER
        nodes = plan_run(run, floor[group_name])
        ids = [edit.place(element(a,b,upper,color), group_name, 'Stock guardrail')
               for a,b in zip(nodes, nodes[1:])]
        sections.append({k: run[k] for k in ('side','span','support','offset_m')} |
                        {'ids': ids, 'nodes': nodes.tolist()})
        print(group_name, run['side'], run['span'], len(ids), flush=True)
    # Keep the live ordering and metadata, except the description and edited group lists.
    for g in edit.ship.findall('./partGroups/group'):
        name = g.get('name')
        if edit.groups[name] != group[name]:
            g.set('ids', ','.join(map(str, edit.groups[name])))
            if int(g.get('primary')) not in edit.groups[name]:
                g.set('primary', str(edit.groups[name][0]))
    for rail in reversed([edit.parts[i] for i in edit.added]):
        edit.ship.remove(rail)
        edit.ship.insert(0, rail)
    edit.ship.set('description', DESCRIPTION)
    ET.indent(edit.root, space='  ')
    ET.ElementTree(edit.root).write(MODEL, encoding='utf-8', xml_declaration=True)
    report = {'input_path': str(LIVE), 'input_sha256': S.digest(BASE),
              'previous_parts': len(parts), 'removed': sorted(old), 'added': sorted(edit.added),
              'parts': len(edit.parts), 'native_types': dict(Counter(edit.parts[i].get('id') for i in edit.added)),
              'sha256': S.digest(MODEL), 'rails': sections,
              'source_obj_sha256': A.SOURCE_HASH, 'source_scale': 15,
              'geometry_basis': 'V28 railing breaks and live deck top surfaces'}
    (D / 'Build.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(report['previous_parts'], report['parts'], report['native_types'], flush=True)


if __name__ == '__main__':
    build()

