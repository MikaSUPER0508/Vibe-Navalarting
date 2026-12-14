import json
from collections import Counter

from build_v49 import B, BASE, D, MODEL, N, OBJ, SHA, LIMIT, YELLOW, SLOT_WALLS, digest, forward
from build_v49 import group_ids, np, obj, previous, read, write_json
from check_v40 import same_xml
from check_v41 import point_distances
from render_v39 import FONT, Image, ImageDraw, ImageFont, render

IMAGE = D / 'Grozovoi_V49_Stern.png'
BG = '#E7EEF4'
INK = '#173547'


def relevant_surface(t):
    a, b = t.min(1), t.max(1)
    return np.all((b >= [-5.85, 1.98, -67.5]) & (a <= [5.85, 4.8, -64.998]), axis=1)


def stern_mesh(parts, ship):
    groups = group_ids(ship)
    ids = set(groups['Stern Hull']) | set(groups['Deck'])
    mesh = {}
    for i in ids:
        if parts[i].get('id') != '701':
            continue
        v, f = N.mesh(parts[i])
        t = v[f]
        if relevant_surface(t).any():
            mesh[i] = t
    return mesh


def ray_depth(points, tris, axes, sign):
    ordered = tris[:, :, axes]
    lo, hi = ordered[:, :, 1:].min(1), ordered[:, :, 1:].max(1)
    output = []
    for p in np.array_split(points, 1 + len(points) // 480):
        local = np.all((lo <= p.max(0)) & (hi >= p.min(0)), axis=1)
        output.append(B.exterior(p, ordered[local], sign) if local.any() else np.full(len(p), -np.inf))
    return sign * np.concatenate(output)


def grid(patches, pitch=.009):
    samples = []
    for x0, x1, q0, q1 in patches:
        x, q = np.meshgrid(np.arange(x0 + pitch * .25, x1, pitch),
                           np.arange(q0 + pitch * .50, q1, pitch))
        samples.append(np.c_[x.ravel(), q.ravel()])
    return np.vstack(samples)


def projection_audit(name, seams, points, axes, sign, src, before, after, limit):
    original = ray_depth(points, src, axes, sign)
    mask = seams(points, original)
    pts, ref = points[mask], original[mask]
    depths = [ray_depth(pts, t, axes, sign) for t in (before, after)]
    missing = [~np.isfinite(z) | ((z - ref) * -sign > limit) for z in depths]
    delta = depths[-1] - ref
    largest = np.argsort(-np.abs(delta))[:6]
    worst = np.c_[pts[largest], ref[largest], depths[-1][largest]]
    result = {'area': name, 'rays': len(pts), 'depth_limit_m': limit,
              'input_uncovered': int(missing[0].sum()), 'v49_uncovered': int(missing[1].sum()),
              'v49_max_source_deviation_m': float(np.max(np.abs(delta))),
              'v49_p95_source_deviation_m': float(np.percentile(np.abs(delta), 95)),
              'v49_worst_points': worst.round(6).tolist()}
    return result


def source_hull():
    pool = previous.split(obj()['stern_34'])
    return max(pool, key=len)


def landing_audit(parts, contacts):
    def triangles(ids):
        return np.concatenate([v[f] for i in ids for v, f in [N.mesh(parts[i])]])

    result = []
    cap = triangles([i for row in contacts for i in row['landing']])
    for row in contacts:
        groove = np.linspace(*row['aft_floor_edge'], 961)
        foot = np.linspace(*row['transom_foot'], 961)
        points = np.r_[groove, foot]
        fixed = max(point_distances(groove, triangles([row['sole']])).max(),
                    point_distances(foot, triangles([row['center_transom']])).max())
        error = max(float(fixed), float(point_distances(points, cap).max()))
        assert error <= .001
        cap_top = ray_depth(points[:, [0, 2]], cap, (1, 0, 2), 1)
        offset = cap_top - points[:, 1]
        assert np.isfinite(cap_top).all() and np.max(np.abs(offset)) <= .001
        floor_bottom = ray_depth(groove[:, [0, 2]], triangles([row['sole']]), (1, 0, 2), -1)
        overlap = cap_top[:len(groove)] - floor_bottom
        assert np.isfinite(overlap).all() and np.min(overlap) > .035
        result.append({'sole': row['sole'], 'center_transom': row['center_transom'],
                       'max_m': error, 'min_internal_overlap_m': float(np.min(overlap))})
    return result


def verify():
    work = json.loads((D / 'Construction.json').read_text(encoding='utf-8'))
    orig, oldship, old = read(BASE)
    root, ship, parts = read(MODEL)
    added = set(map(int, work['added']))
    removed = set(map(int, work['removed']))
    assert digest(BASE) == work['input_sha256'] == SHA and digest(OBJ) == work['obj_sha256']
    assert removed == YELLOW | SLOT_WALLS
    assert parts.keys() - old.keys() == added and old.keys() - parts.keys() == removed
    assert len(ship.findall('part')) == len(parts) <= LIMIT
    assert all(same_xml(old[i], parts[i]) for i in old.keys() - removed)
    assert {k:v for k,v in ship.attrib.items() if k != 'description'} == {
        k:v for k,v in oldship.attrib.items() if k != 'description'}
    assert all(same_xml(a, b) for a, b in zip(
        [x for x in orig if x.tag != 'ship'], [x for x in root if x.tag != 'ship'], strict=True))
    assert all(same_xml(a, b) for a, b in zip(
        [x for x in oldship if x.tag not in ('part', 'partGroups')],
        [x for x in ship if x.tag not in ('part', 'partGroups')], strict=True))
    old_groups, new_groups = group_ids(oldship), group_ids(ship)
    assert old_groups.keys() == new_groups.keys()
    for name, ids in new_groups.items():
        assert [i for i in ids if i not in added] == [i for i in old_groups[name] if i not in removed]
        assert (set(ids) & added) == (added if name == 'Stern Hull' else set())
    assert not any(p.get('id') == '1669' for p in parts.values())
    volume = []
    for i, part in parts.items():
        if part.get('id') != '701':
            continue
        v, f = N.mesh(part)
        assert forward(v), i
        if i in added:
            t = v[f]
            normals = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            assert np.min(np.linalg.norm(normals, axis=1)) > 1e-7, i
            assert np.all(np.einsum('ij,ij->i', normals, t.mean(1) - v.mean(0)) > 0), i
            value = N.volume(v, f)
            assert value > 1e-6 and part.find('armor').get('value') == '35', i
            volume.append(float(value))

    seam_report = {}
    for name, paths in work['seams'].items():
        worst = []
        for row in paths:
            probe = np.linspace(*row['edge'], 241)
            errors = []
            for i in row['ids']:
                v, f = N.mesh(parts[i])
                errors.append(float(point_distances(probe, v[f]).max()))
            worst.append(max(errors))
        assert max(worst) <= .001, (name, max(worst))
        seam_report[name] = {'edges': len(worst), 'max_m': max(worst)}

    landings = landing_audit(parts, work['landing_contacts'])
    true_hull = source_hull()
    before = np.concatenate(list(stern_mesh(old, oldship).values()))
    after = np.concatenate(list(stern_mesh(parts, ship).values()))
    rear = grid([(-5.50, 5.50, 2.418, 3.7185)])
    top = grid([(-1.838, -.624, -66.975, -64.998), (.604, 1.838, -66.975, -64.998),
                (-1.85, -.59, -67.12, -66.80), (.59, 1.85, -67.12, -66.80)])
    checks = [
        projection_audit('transom from aft', lambda p,z: np.isfinite(z) & (z < -66.022),
                         rear, (2, 0, 1), -1, true_hull, before, after, .042),
        projection_audit('anchors and landing from above', lambda p,y: np.isfinite(y) & (y > 2.60) & (y < 3.75),
                         top, (1, 0, 2), 1, true_hull, before, after, .045),
    ]
    for row in checks:
        print(row, flush=True)
    assert all(x['v49_uncovered'] == 0 for x in checks)
    result = {'sha256': digest(MODEL), 'input_sha256': SHA, 'obj_sha256': work['obj_sha256'],
              'input_parts': len(old), 'parts': len(parts), 'part_limit': LIMIT,
              'types': dict(Counter(p.get('id') for p in parts.values())),
              'added': work['added'], 'removed': work['removed'],
              'min_added_volume_m3': min(volume), 'max_added_volume_m3': max(volume),
              'seams': seam_report, 'landing_contacts': landings,
              'projections': checks, 'game_load_checked': False}
    write_json(D / 'Verification.json', result)
    print('Parts:', len(parts), 'Maximum seam (m):',
          max(row['max_m'] for row in [*seam_report.values(), *landings]))


def game_scene(parts):
    assets = previous.mesh_assets()
    tris, colors, skipped = [], [], set()
    for part in parts.values():
        pos = B.xyz(part, 'position')
        if not -73 < pos[2] < -56:
            continue
        code = part.get('id')
        if part.get('isCustomPart') == 'true' or code not in assets.keys() | {'0', '701'}:
            skipped.add(code)
            continue
        v, f = B.world_mesh(part, assets)
        t = v[f]
        if not relevant_surface(t).any():
            continue
        hex_color = part.find('color').get('hex')
        color = [int(hex_color[i:i + 2], 16) for i in (0, 2, 4)]
        tris.extend(t)
        colors.extend([color] * len(t))
    return (np.array(tris), np.array(colors)), sorted(skipped)


def preview():
    old = game_scene(read(BASE)[2])
    new = game_scene(read(MODEL)[2])
    source = obj()['stern_34']
    # Keep the complete stern object so section clipping cannot conceal a seam.
    planks = np.cross(source[:, 1] - source[:, 0], source[:, 2] - source[:, 0])
    y_up = np.abs(planks[:, 1]) / np.maximum(np.linalg.norm(planks, axis=1), 1e-12)
    wood = (y_up > .92) & (source[:, :, 1].min(1) > 3.47) & (source[:, :, 1].max(1) < 3.73)
    obj_scene = source, np.where(wood[:, None], [109, 77, 62], [65, 83, 101])
    size = (689, 360)
    previews = (
        ('从艉后看外封板与下壳', (.025, .08, -1.0), (0., 3.20, -67.07), (11.87, 6.2)),
        ('右舷俯视甲板边与锚槽', (.57, 1.55, -1.23), (0., 3.47, -66.93), (11.33, 5.92)),
        ('左舷低角度看外封板与转折', (-.55, -.40, -1.35), (0., 3.04, -66.84), (11.8, 6.17)),
    )
    image = Image.new('RGB', (2112, 1230), BG)
    pen = ImageDraw.Draw(image)
    pen.text((14, 10), '雷暴 V49　艉封板与双锚槽', font=ImageFont.truetype(FONT, 29), fill=INK)
    for row, (caption, eye, center, span) in enumerate(previews):
        y = 58 + 389 * row
        for col, (title, sc) in enumerate((('手改 V48', old[0]), ('V49', new[0]), ('OBJ ×15', obj_scene))):
            x = 13 + col * 700
            pen.text((x, y), title + '　' + caption, font=ImageFont.truetype(FONT, 18), fill=INK)
            image.paste(render(sc, eye, np.array(center), span, size), (x, y + 27))
    image.save(IMAGE, optimize=True)
    write_json(D / 'Preview.json', {'sha256': digest(MODEL), 'image_sha256': digest(IMAGE),
                                  'skipped_game_part_codes': new[1]})


if __name__ == '__main__':
    import sys
    (preview if '--preview' in sys.argv else verify)()
