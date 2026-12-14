from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts'),
                str(ROOT / 'work/schlieffen_v4')]
from native_geometry import F, make_vertex_hull, mesh, volume
from sections import components, cut, crossings
from survey import read_obj

BASE = HERE.parent / 'input.na'
OBJ = HERE.parent / 'reference.obj'
OUTPUT = HERE / 'branch.na'
MARKS = (1349, 41002, 41003)
LOWER = (802, 803, 804, 11911, 11912, 11913, 11914, 11921, 11922, 11923)
LEVELS = np.array([3.0775, 3.55, 4.28, 4.9, 5.5])
STATIONS = np.array([77.113335, 79.75, 82.46, 84.76, 87.06, 88.45, 90.13,
                     91.66, 94.73, 97.8, 99.2, 100.6, 102.])
SIDE = F[4:8]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    tree = ET.parse(path)
    ship = tree.find('ship')
    parts = {int(p.get('instanceId')): p for p in ship.findall('part')}
    return tree, ship, parts


def source_skin():
    vertices, objects = read_obj(OBJ, scale=15)
    names = ('gsb038_schlieffen_1944_bow_1_0', 'gsb038_schlieffen_1944_midfront_255_0')
    skins = []
    for name in names:
        mesh_by_material = [faces for (obj, _), faces in objects.items() if obj == name]
        skins.append(components(vertices[np.concatenate(mesh_by_material)])[0])
    return np.concatenate(skins)


def xyz(parts, i):
    return mesh(parts[i])[0]


def contour(source, z, heights, side=1):
    values = crossings(cut(source, 2, z), 1, heights, 0)
    return np.array([np.nan if not len(v)
                     else np.max(v * side) for v in values])


def smoothstep(x):
    x = np.clip(x, 0., 1.)
    return x*x*(3. - 2.*x)


def assign_geometry(part, verts):
    new_part = make_vertex_hull(int(part.get('instanceId')), verts, decimals=8)
    for tag in ('position', 'rotation', 'scale', 'vertexData'):
        part.find(tag).attrib = new_part.find(tag).attrib.copy()
    part.find('color').set('hex', '6B777B')


def end_face(z, low, high, x_low, x_high):
    return np.array([[-x_low, low, z], [x_low, low, z],
                     [-x_high, high, z], [x_high, high, z]])


def edge_error(a, b, points):
    direction = b - a
    t = np.clip(((points - a) @ direction) / (direction @ direction), 0., 1.)
    return np.linalg.norm(points - (a + t[:, None]*direction), axis=1).max()


def main():
    tree, ship, parts = load(BASE)
    template = {i: deepcopy(parts[i]) for i in MARKS}
    source = source_skin()
    # Compare the main shell immediately below the original weather-deck shoulder.
    sample_y = LEVELS.copy()
    sample_y[-1] = 5.47949
    widths_source = np.array([contour(source, z, sample_y) for z in STATIONS])
    assert np.isfinite(widths_source).all()
    assert np.max(np.abs(widths_source - np.array(
        [contour(source, z, sample_y, side=-1) for z in STATIONS]))) < .035

    aft_edge = xyz(parts, 1339)[[1, 3], :]
    front_edge = np.r_[xyz(parts, 41004)[[5, 7]], xyz(parts, 41005)[[7]]]
    aft_width = np.interp(LEVELS, aft_edge[:, 1], aft_edge[:, 0])
    front_width = np.interp(LEVELS, front_edge[:, 1], front_edge[:, 0])
    aft_blend = 1. - smoothstep((STATIONS - STATIONS[0]) / 3.4)
    front_blend = smoothstep((STATIONS - (STATIONS[-1] - 3.4)) / 3.4)
    widths = (widths_source + aft_blend[:, None] * (aft_width - widths_source[0])
              + front_blend[:, None] * (front_width - widths_source[-1]))

    # Keep the untouched lower strake closed. The existing after shoulder has
    # a short armor ledge already present on both ends of #1339.
    lower_by_z = {}
    for i in LOWER:
        for x, y, z in xyz(parts, i):
            if x > 0 and abs(y - LEVELS[0]) < .00002:
                lower_by_z[round(float(z), 4)] = float(x)
    z_lower = np.array(sorted(lower_by_z.keys()))
    x_lower = np.array([lower_by_z[z] for z in z_lower])
    bottom = np.interp(STATIONS, z_lower, x_lower)
    bottom += aft_blend * (aft_width[0] - bottom[0])
    bottom[-1] = front_width[0]
    widths[:, 0] = bottom

    # Retain the short OBJ shoulder under the rigid white plate and taper
    # into its measured lower edge, without moving any part of the white plate.
    white = xyz(parts, 41000)[[5, 1], :]
    x_white = np.interp(STATIONS, white[:, 2], white[:, 0])
    fade = 1. - smoothstep((STATIONS - 87.06) / (91.66 - 87.06))
    delta = (1. - fade) * (x_white - widths[:, -1])
    widths += (smoothstep((LEVELS - 4.28) / (LEVELS[-1] - 4.28))[:, None] * delta).T
    widths[0] = aft_width
    widths[-1] = front_width
    assert np.min(np.diff(widths, axis=1)) > 0

    new_ids = []
    cells = {}
    before_signature = {i: ET.tostring(p) for i, p in parts.items() if i not in MARKS}
    group = next(g for g in ship.findall('partGroups/group') if g.get('name') == '实体船壳')
    insert_at = list(ship).index(ship.find('partGroups'))
    for i in range(len(STATIONS)-1):
        for j in range(len(LEVELS)-1):
            owner = 1349 if STATIONS[i] < 82.46 else 41002 if j < 2 else 41003
            keep = (i, j) in {(0, 0), (4, 0), (4, 2)}
            if keep:
                ident = owner
                element = parts[ident]
            else:
                ident = 110001 + len(new_ids)
                assert ident not in parts
                new_ids.append(ident)
                element = deepcopy(template[owner])
                element.set('instanceId', str(ident))
                ship.insert(insert_at, element)
                insert_at += 1
            ends = [end_face(STATIONS[k], LEVELS[j], LEVELS[j+1],
                             widths[k, j], widths[k, j+1]) for k in (i+1, i)]
            assign_geometry(element, np.concatenate(ends))
            cells[i, j] = ident
    group.set('ids', group.get('ids') + ',' + ','.join(map(str, new_ids)))
    ET.indent(tree, space='  ')
    tree.write(OUTPUT, encoding='utf-8', xml_declaration=True)

    _, _, final = load(OUTPUT)
    assert len(final) == len(parts) + len(new_ids)
    assert all(ET.tostring(final[i]) == sig for i, sig in before_signature.items())
    v = {k: xyz(final, i) for k, i in cells.items()}
    seam = []
    for (i, j), verts in v.items():
        assert volume(verts, F) > 0.
        assert verts[:4, 2].mean() > verts[4:, 2].mean()
        front_vectors = np.cross(verts[1]-verts[0], verts[2]-verts[0])
        assert front_vectors[2] > 0.
        assert len(np.unique(verts, axis=0)) == 8
        if (i+1, j) in v:
            seam.extend(np.linalg.norm(verts[:4] - v[i+1,j][4:], axis=1))
        if (i, j+1) in v:
            seam.extend(np.linalg.norm(verts[[2,3,6,7]] - v[i,j+1][[0,1,4,5]], axis=1))
        if i == 0:
            for sign, idx in ((-1,(4,6)), (1,(5,7))):
                old = xyz(final, 1339)[[0,2] if sign<0 else [1,3]]
                seam.append(edge_error(*old, verts[list(idx)]))
        if i == len(STATIONS)-2:
            neighbor = (41004 if j < 2 else 41005)
            for sign, idx in ((-1,(0,2)), (1,(1,3))):
                old = xyz(final, neighbor)[[4,6] if sign<0 else [5,7]]
                seam.append(edge_error(*old, verts[list(idx)]))

    assert max(seam) <= .001
    # White lower edge rests on top of the red solid. Ahead of the shoulder
    # taper it becomes an exact shared exterior line.
    shared_top = []
    protected_surface_cover = []
    for i in range(4,len(STATIONS)-1):
        verts = v[i,len(LEVELS)-2]
        for k in (2,3,6,7):
            point = verts[k]
            expected_x = np.interp(point[2], white[:, 2], white[:, 0])
            protected_surface_cover.append(abs(point[0]) - expected_x)
            if point[2] >= 91.66 - .00001:
                expected = np.array([np.sign(point[0])*expected_x, 5.5, point[2]])
                shared_top.append(np.linalg.norm(point-expected))
    assert min(protected_surface_cover) >= -.001
    assert max(shared_top) < .001

    # Read the lower strake itself. The shorter after ledge already adjoins #1339,
    # and the rest of the revised bottom must meet both untouched shell sides.
    lower_gap = []
    inherited_ledge = []
    for i in range(len(STATIONS)-1):
        for k in (0,1,4,5):
            point = v[i,0][k]
            sign = np.sign(point[0])
            edge_candidates = []
            for ident in LOWER:
                edge = xyz(final, ident)[[3,7] if sign > 0 else [2,6]]
                if edge[:, 2].min()-.00005 <= point[2] <= edge[:, 2].max()+.00005:
                    edge_candidates.append(edge)
            assert edge_candidates
            if point[2] < 82.46 - .00005:
                where = min(edge_candidates, key=lambda edge: edge_error(*edge, [point]))
                order = np.argsort(where[:, 2])
                contact = [np.interp(point[2], where[order, 2], where[order, j]) for j in (0,1)]
                assert abs(point[1] - contact[1]) <= .001
                assert abs(point[0]) <= abs(contact[0]) + .001
                inherited_ledge.append(abs(contact[0]) - abs(point[0]))
            else:
                lower_gap.append(min(edge_error(*e, [point]) for e in edge_candidates))
    assert max(lower_gap) < .001

    before_skin = np.concatenate([mesh(template[i])[0][SIDE] for i in MARKS])
    after_skin = np.concatenate([verts[SIDE] for verts in v.values()])
    y_tests = np.linspace(3.3, 5.35, 17)
    fit = {'before': [], 'after': [], 'missing_before': 0, 'missing_after': 0}
    for z in np.linspace(77.2, 101.9, 97):
        actual = contour(source, z, y_tests)
        old = contour(before_skin, z, y_tests)
        new = contour(after_skin, z, y_tests)
        for label, val in (('before', old), ('after', new)):
            fit['missing_' + label] += int(np.isnan(val).sum())
            sel = np.isfinite(val)
            if label == 'after':
                sel &= np.isfinite(old)
            fit[label].extend(np.abs(val[sel] - actual[sel]))
    fit.update({label: {'rms': float(np.sqrt(np.mean(np.square(row)))),
                       'max': float(np.max(row)), 'n': len(row)}
                for label,row in fit.items() if isinstance(row,list)})
    report = {
        'input_sha256': digest(BASE), 'source_obj_sha256': digest(OBJ),
        'candidate_sha256': digest(OUTPUT), 'source_scale': 15,
        'source_transform': 'XYZ, no offset, +Z full-size bow (m)',
        'before': len(parts), 'after': len(final), 'modified': list(MARKS), 'added': new_ids,
        'protected_untouched': list([1339, 1365, 41000, 41001, 41004, 41005]),
        'shared_701_seam_pairs': len(seam),
        'max_vertex_gap_m': max(seam), 'max_white_edge_gap_m': max(shared_top),
        'max_lower_strake_gap_m': max(lower_gap), 'inherited_aft_ledge_m': max(inherited_ledge),
        'max_OBJ_shoulder_beyond_white_m': max(protected_surface_cover),
        'minimum_positive_volume_m3': min(volume(verts, F) for verts in v.values()),
        'face_forward': len(v), 'sampled_width_fit_m': fit,
        'stations': STATIONS.tolist(), 'level_y_m': LEVELS.tolist(),
        'profile_positive_x_m': widths.tolist()
    }
    (HERE/'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                   encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('before','after','max_vertex_gap_m',
                                          'max_white_edge_gap_m','sampled_width_fit_m')}))


if __name__ == '__main__':
    main()



