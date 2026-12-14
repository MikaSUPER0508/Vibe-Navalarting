import argparse
from collections import defaultdict
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from assemble import digest, load_obj, triangles
from build import F, LIMIT, mesh, ray_distances, volume
from survey import connected_faces, section


def check_hexes(v):
    # Reorder to lower then upper Z, with each section indexed (u,v).
    q = v[:, [4, 5, 6, 7, 0, 1, 2, 3]].reshape(-1, 2, 2, 2, 3)
    samples = np.array([0., .5, 1.])
    w = np.stack([1-samples, samples], 1)
    d = np.array([-1., 1.])
    du = np.einsum('ia,jb,c,nabck->nijk', w, w, d, q)
    dv = np.einsum('ia,jc,b,nabck->nijk', w, w, d, q)
    dw = np.einsum('ib,jc,a,nabck->nijk', w, w, d, q)
    det = np.einsum('nijkm,nijkm->nijk', du[:, :, :, None, :],
                    np.cross(dv[:, :, None, :, :], dw[:, None, :, :, :]))
    return det.min(axis=(1, 2, 3))


def geometry_check(path, built, plan):
    parts = ET.parse(path).findall('./ship/part')
    keys = [int(p.attrib['instanceId']) for p in parts]
    type_ids = {p.attrib['id'] for p in parts}
    assert len(keys) <= LIMIT and len(set(keys)) == len(keys)
    assert type_ids <= {'0', '701'} and len(plan) == len(keys)
    assert all(p.get('ignorePhysics', 'false').lower() == 'false' for p in parts)
    members = ET.parse(path).findall('./ship/partGroups/group')
    groups = {g.get('name'): list(map(int, g.get('ids').split(','))) for g in members}
    assert groups == built['groups']
    assert sorted(i for ids in groups.values() for i in ids) == sorted(keys)
    assert all(int(g.get('primary')) in groups[g.get('name')] for g in members)
    assert len({g.get('hotkey') for g in members}) == len(members)
    exact, nominal32, hex_ids = [], [], []
    hull_slices, volumes = defaultdict(list), []
    group_of = {i: name for name, ids in groups.items() for i in ids}
    for iid, part in zip(keys, parts):
        v, f = mesh(part)
        signed = volume(v, f)
        assert signed > 1e-10, (iid, signed)
        volumes.append(signed)
        hull_slices[group_of[iid]].append(v[f])
        if part.get('id') == '701':
            assert all(float(part.find('rotation').get(k)) == 0 for k in 'xyz')
            assert all(float(part.find('scale').get(k)) == 1 for k in 'xyz')
            position = np.array([part.find('position').get(k) for k in 'xyz'], dtype=np.float32)
            tags = ['a', 'b', 'c', 'd', 'i', 'ii', 'iii', 'iv']
            local = np.array([[part.find('vertexData').get(t+k) for k in 'xyz']
                              for t in tags], dtype=np.float32)
            nominal32.append((local+position).astype(float))
            exact.append(v)
            hex_ids.append(iid)
    exact, nominal32 = np.array(exact), np.array(nominal32)
    front = nominal32[:, F[:2]]
    area_z = np.cross(front[:, :, 1]-front[:, :, 0], front[:, :, 2]-front[:, :, 0])[:, :, 2]
    advance = nominal32[:, :4, 2].mean(1)-nominal32[:, 4:, 2].mean(1)
    assert (area_z > 0).all() and (advance > 0).all()
    jacobian = check_hexes(nominal32)
    q = nominal32[:, F]
    areas = np.linalg.norm(np.cross(q[:, :, 1]-q[:, :, 0], q[:, :, 2]-q[:, :, 0]), axis=2)
    assert (areas > 1e-12).all()
    assert (jacobian > 0).all(), [(iid, float(j)) for iid, j in zip(hex_ids, jacobian) if j <= 0]
    points = plan[np.array(hex_ids)-1].reshape(-1, 3)
    _, keys_to_points, counts = np.unique(np.round(points, 7), axis=0,
                                          return_inverse=True, return_counts=True)
    checked = defaultdict(list)
    for key, saved, game in zip(keys_to_points, exact.reshape(-1, 3), nominal32.reshape(-1, 3)):
        if counts[key] > 1:
            checked[key].append([saved, game])
    max_errors = np.zeros(2)
    pairs = 0
    for values_at_point in checked.values():
        coords = np.array(values_at_point)
        error = np.linalg.norm(coords[:, None]-coords[None, :], axis=3)
        max_errors = np.maximum(max_errors, error.max(axis=(0, 1)))
        pairs += len(coords)*(len(coords)-1)//2
    assert (max_errors <= .001).all()
    assert np.linalg.norm(nominal32.reshape(-1, 3)-points, axis=1).max() < .001
    return {
        'parts': len(parts), 'part_types': {'701': len(hex_ids), '0': len(parts)-len(hex_ids)},
        'groups': {name: len(ids) for name, ids in groups.items()},
        'part_limit': LIMIT, 'shared_positions': len(checked), 'shared_vertex_pairs': pairs,
        'longitudinal_701_front_mean_gap_min_m': float(advance.min()),
        'front_triangle_cross_z_min_m2': float(area_z.min()),
        'min_sampled_jacobian': float(jacobian.min()),
        'min_part_volume_m3': min(volumes),
        'maximum_seam_mm': {'xml_world': float(max_errors[0]*1000),
                            'float32_world': float(max_errors[1]*1000)},
        'standalone_paint_parts': 0,
    }, {name: np.concatenate(t) for name, t in hull_slices.items()}


def compare_hull(path, candidate):
    v, _, _, obj = load_obj(path)
    f = triangles(obj['Hull'][2])[:, :, 0]-1
    main = v[f[connected_faces(v, f)[0]]]
    add = [n for n in obj if n.startswith(('Fwd_Door_', 'Tube_', 'VLS_Door_'))]
    closed = np.concatenate([main, *(v[triangles(obj[n][2])[:, :, 0]-1] for n in add)])
    angles = np.linspace(0, 2*np.pi, 96, endpoint=False)
    dirs = np.stack([np.cos(angles), np.sin(angles)], axis=1)
    lo, hi = main[:, :, 2].min(), main[:, :, 2].max()
    zs = np.r_[np.arange(lo+.25, hi-.15, .45), 84.9, 85.02, 85.09, 85.125]
    errors = []
    worst = (-1., 0., 0.)
    displaced_slices = []
    for z in zs:
        new = section(candidate, 2, z, [0, 1])
        if not len(new):
            displaced_slices.append(float(z))
            z += .00002
            new = section(candidate, 2, z, [0, 1])
        raw = section(closed, 2, z, [0, 1])
        center = [0, (raw[..., 1].max()+raw[..., 1].min())/2]
        r = ray_distances(raw, dirs, center)
        n = ray_distances(new, dirs, center)
        good = np.isfinite(r) & np.isfinite(n)
        e = np.abs(r[good]-n[good])
        errors.extend(e)
        i = int(e.argmax())
        worst = max(worst, (float(e[i]), float(z), float(np.degrees(angles[good][i]))))
    return {
        'quantity': 'absolute difference between outermost crossings on same XY radial rays',
        'sections': len(zs), 'valid_rays': len(errors), 'invalid_rays': len(zs)*len(dirs)-len(errors),
        'median_m': float(np.median(errors)), 'p95_m': float(np.percentile(errors, 95)),
        'max_m': worst[0], 'worst_z_m': worst[1], 'worst_ray_angle_deg': worst[2],
        'slices_shifted_20_micrometres': displaced_slices,
    }


def verify(path, source):
    build = json.loads(path.with_name('Build.json').read_text(encoding='utf-8'))
    assert digest(path) == build['candidate_sha256'] and digest(source) == build['source_sha256']
    plan = np.load(path.with_name('BuildVertices.npz'))['vertices']
    checks, groups = geometry_check(path, build, plan)
    checks['model_sha256'] = digest(path)
    checks['reference_sha256'] = digest(source)
    checks['hull_source_comparison'] = compare_hull(source, groups['Main hull'])
    checks['game_load_verified'] = False
    path.with_name('Verification.json').write_text(json.dumps(checks, indent=2), encoding='utf-8')
    print(json.dumps(checks, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('model', type=Path)
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    verify(args.model, args.source)
