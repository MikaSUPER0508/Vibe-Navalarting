from collections import defaultdict
from pathlib import Path
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / 'Grozovoi_V48'))
import build_v48 as previous
from build_v48 import B, ET, N, OBJ, digest, forward, group_ids, np, obj, read, write_json

BASE = D / 'input_user_V48.na'
MODEL = D / 'Grozovoi_V49.na'
LIVE = previous.LIVE.with_name('Grozovoi_V48.na')
SHA = '12e91a99424f52c18d0b892ba10ac08de895ee7dcce6c3ed2ea56a9184791201'
LIMIT = 4900
YELLOW = {539, 11565, 11566, 11583, 11584, 11589, 11590, 11755, 11756,
          11806, 11807, 11887, 11888}
SLOT_WALLS = {11873, 11874}
BLUE = '0E2744'


class Edit(previous.Edit):
    def __init__(self):
        self.root, self.ship, self.parts = read(BASE)
        self.groups = group_ids(self.ship)
        self.group_elements = {g.get('name'): g for g in self.ship.findall('partGroups/group')}
        self.next_id = max(self.parts) + 1
        self.added = {}
        self.removed = {}
        self.changed = {}
        self.seams = defaultdict(list)
        self.landing_contacts = []

    def solid(self, points, region, *, diagonals=(), color=BLUE):
        v = np.array(points)
        for order in previous.previous.v46.CUBE_ORDERS:
            mesh = v[order]
            if not forward(mesh) or N.volume(mesh, N.F) <= 1e-6:
                continue
            t = mesh[N.F]
            normals = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            if np.any(np.einsum('ij,ij->i', normals, t.mean(1) - mesh.mean(0)) <= 0):
                continue
            edges = {tuple(sorted(pair)) for f in order[N.F] for pair in zip(f, np.roll(f, 1))}
            if not all(tuple(sorted(d)) in edges for d in diagonals):
                continue
            part = N.make_vertex_hull(0, mesh, color=color, armor=35, physics=True, decimals=9)
            return self.put(part, 'Stern Hull', region)
        raise ValueError((region, diagonals, v))

    def join(self, region, a, b, *paths):
        for p, q in paths:
            self.seams[region].append({'ids': [a, b], 'edge': [p.tolist(), q.tolist()]})

    def export(self):
        for name, values in self.groups.items():
            self.group_elements[name].set('ids', ','.join(map(str, values)))
        self.ship.set('description', 'Grozovoi V49 | Rebuilt stern transom and anchor recesses')
        ET.indent(self.root, space='  ')
        ET.ElementTree(self.root).write(MODEL, encoding='utf-8', xml_declaration=True)


def build_side(edit, side):
    mirrored = np.array([side, 1, 1])

    def p(x, y, z):
        return np.array([x, y, z]) * mirrored

    # Wood perimeter, deck-top edge of the shell, and chine from the saved
    # deck and the x15 source. The second chine point lies on the source edge.
    deck = np.array([p(1.839, 3.7185, -67.2315), p(2.7405, 3.702, -67.1085),
                     p(4.1115, 3.651, -66.789), p(5.475, 3.5625, -66.339)])
    crown = np.array([p(1.839, 3.7185, -67.251), p(2.7435, 3.702, -67.128),
                      p(4.116, 3.6435, -66.807), p(5.4885, 3.5625, -66.3525)])
    chine_inlet = p(1.839, 2.6145, -66.846)
    chine_outer = p(3.42, 2.616, -66.519)
    chine_tip = p(5.1795, 2.6175, -66.0015)
    chine = np.array([chine_inlet, chine_inlet + .37 * (chine_outer - chine_inlet),
                      chine_outer, chine_tip])
    chine_inside = chine + [0, 0, .148]
    chine_inside[-1] = chine_tip - p(.16, 0, 0)

    # Each upper shell part spans the full height. Its top face meets the
    # wood directly and its thickness runs into the hull.
    shell = [np.array([a, b, c, d]) for a, b, c, d in zip(chine, chine_inside, crown, deck)]
    closures = [edit.solid(np.r_[a, b], 'upper transom', diagonals=(diagonal, (3, 6)))
                for a, b, diagonal in zip(shell, shell[1:], ((0, 6), (2, 4), (2, 4)))]
    for j, (a, b) in enumerate(zip(closures, closures[1:]), 1):
        c, i, t, w = shell[j]
        edit.join('transom to transom', a, b, (c, t), (t, w), (w, i), (i, c))
    wood = (11753, 11761, 11761) if side > 0 else (11754, 11762, 11762)
    for j, (a, b) in enumerate(zip(closures, wood)):
        edit.join('transom to deck', a, b, (deck[j], deck[j + 1]))
    edit.join('transom to hull side', closures[-1], 12325 if side > 0 else 12326,
              (chine[-1], crown[-1]))
    edit.join('outer chine', closures[-1], 12794 if side > 0 else 12795,
              (chine[-2], chine[-1]))

    # Leave the two anchor races open to the stern. The visible inner face
    # of each shoulder is bounded by the same sloping edge as the new floor.
    root_x = .603 if side > 0 else .6225
    start_center = p(.6225, 3.6555, -64.9995)
    start_side = p(1.839, 3.6315, -64.998)
    end_center = p(root_x, 2.613, -66.975)
    floor_top = np.array([start_center, start_side, end_center, chine_inlet])
    sole = edit.solid(np.array([floor_top[0], floor_top[0] + [0, -.046, 0],
                                floor_top[1], floor_top[1] + [0, -.046, 0],
                                floor_top[2], floor_top[2] + [0, -.046, 0],
                                floor_top[3], floor_top[3] + [0, -.046, 0]]),
                      'anchor race floor')
    edit.join('anchor floor to forward deck', sole, 11884 if side > 0 else 11879,
              (start_center, start_side))
    center_top = p(.601903 if side > 0 else .621362, 3.648988, -67.301387)
    central_crown = p(root_x, 3.6435, -67.3185)
    outer = np.array([start_side, start_side - [0, .043, 0], deck[0], chine_inlet])
    outside = edit.solid(np.r_[outer, outer + p(.092, -.009, .008)],
                         'anchor race outside shoulder', diagonals=((0, 3),))
    center = np.array([start_center, start_center - [0, .043, 0], central_crown, end_center])
    inside = center + p(-.058, -.003, 0)
    inside[2] = center_top
    inside[3] = p(root_x - .022, 2.618487, -66.948)
    middle = edit.solid(np.r_[center, inside], 'anchor race center shoulder',
                        diagonals=((0, 3), (0, 6)))
    edit.join('anchor floor to shoulder', sole, outside, (start_side, chine_inlet))
    edit.join('anchor floor to shoulder', sole, middle, (start_center, end_center))
    edit.join('inner shoulder to center transom', middle, 11557 if side > 0 else 11558,
              (central_crown, end_center), (central_crown, center_top))
    edit.join('outer shoulder to transom', outside, closures[0],
              (deck[0], chine_inlet))
    edit.join('outer shoulder to deck', outside, wood[0], (start_side, deck[0]))
    center_deck = 11764 if side > 0 else 11763
    edit.join('inner shoulder to deck', middle, center_deck, (start_center, center_top))

    # A single solid section per change in the chine. The broad top of
    # these sections is the landing below the races and center transom.
    bottom = np.array([p(0, 2.418, -66.9645), p(1.1175, 2.418, -66.873),
                       p(1.839, 2.418, -66.756)])
    near_hull = (12472 if side > 0 else 12477)
    upper = np.array([p(0, 2.6115, -67.1025), p(1.1175, 2.613, -66.987), chine_inlet])
    cap_in = np.array([p(0, 2.6115, -66.934), p(1.1175, 2.613, -66.872), chine_inside[0]])
    edge = np.array([chine[1], chine_outer])
    # The outboard part of this band tapers into the existing chine. Its
    # leading edge sits 0.3 mm within the neighbouring lower hull.
    start = bottom[-1]
    for q in edge:
        line = start + ((q[0] - start[0]) / (chine_outer[0] - start[0])) * (chine_outer - start)
        bottom = np.vstack([bottom, line + [0, -.00024, .00018]])
    upper = np.vstack([upper, edge])
    cap_in = np.vstack([cap_in, chine_inside[1:3]])
    bottom_inside = bottom + [0, .002, .13]
    bottom_inside[-1, 1] -= .014
    lower = [np.array([a, b, c, d]) for a, b, c, d in zip(bottom, bottom_inside, upper, cap_in)]
    landings = [edit.solid(np.r_[a, b], 'lower transom and landing')
                for a, b in zip(lower, lower[1:])]
    for j, (a, b) in enumerate(zip(landings, landings[1:]), 1):
        lo, li, hi, hii = lower[j]
        edit.join('landing to landing', a, b, (lo, hi), (hi, hii), (hii, li), (li, lo))
    for j, lower_hull in enumerate([11767 if side > 0 else 11768] * 2 + [near_hull] * 2):
        edit.join('transom to lower hull', landings[j], lower_hull, (bottom[j], bottom[j + 1]))
    for j in range(2):
        edit.join('upper and lower transom', closures[j], landings[j + 2],
                  (chine[j], chine[j + 1]))
    edit.landing_contacts.append({
        'sole': sole, 'center_transom': 11557 if side > 0 else 11558,
        'landing': landings[:2], 'aft_floor_edge': [end_center.tolist(), chine_inlet.tolist()],
        'transom_foot': [[-.021, 2.6115, -67.0275], end_center.tolist()],
    })
    return landings


def build():
    assert digest(BASE) == SHA
    edit = Edit()
    assert set(i for i, p in edit.parts.items() if p.find('color').get('hex') == 'FFFF00') == YELLOW
    for i in sorted(YELLOW | SLOT_WALLS):
        edit.drop(i, 'yellow marked stern shell' if i in YELLOW else 'anchor race inside shoulder')
    sides = [build_side(edit, s) for s in (1, -1)]
    edit.join('landing centerline', sides[0][0], sides[1][0],
              (np.array([0, 2.418, -66.9645]), np.array([0, 2.6115, -67.1025])))
    edit.export()
    write_json(D / 'Construction.json', {'input_sha256': SHA, 'obj': str(OBJ),
                                       'obj_sha256': digest(OBJ), 'obj_scale': 15,
                                       'added': edit.added, 'removed': edit.removed,
                                       'seams': edit.seams, 'landing_contacts': edit.landing_contacts,
                                       'parts': len(edit.parts)})
    print(MODEL, len(edit.parts))


if __name__ == '__main__':
    build()
