from hashlib import sha256
import json
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

from inspect_reference import (CATALOG, F, GLYPHS, HERE, HISTORY, INPUT, REGIONS, RES, SOURCE, HULL_GROUPS,
                               as_ids, check_envelope, displacement_curve, groups, map_parts, mesh,
                               mesh_for_rudder, native_triangles, raster, scene, world_rotation,
                               write_xyz, xyz)
from skin_marks import make_paint, side_surface


OUT = HERE / 'Los_Angeles_I_V6_4_Dive_Trim.na'
STOCK = {str(p['id']): p for p in json.loads(CATALOG.read_text(encoding='utf-8-sig'))
         if 'id' in p and not p.get('mod')}
TANKS = (6398, 6399)
FINS = (6400, 6401)
PROP = 6404
MARKER = 0
LABELS = ('35 4 3 2 1 30 9 8 7 6 25 4 3 2 1 20'.split(), '30 9 8 7 6 25 4 3 2 1 20'.split())


def game_values(parts):
    pos, volume, mass = [], [], []
    for part in parts.values():
        kind = part.get('id')
        scale = abs(np.prod(xyz(part, 'scale')))
        density = float(np.clip(float(part.find('armor').get('value')) * .008, .1, 100))
        if kind == '701':
            d = part.find('vertexData')
            v = [[float(d.get(k + a)) for a in 'xyz'] for k in ('a', 'b', 'c', 'd', 'i', 'ii', 'iii', 'iv')]
            capacity = max(.01, np.prod(np.ptp(v, axis=0))) * scale
        else:
            prefab = STOCK[kind]
            capacity = prefab['volume'] * scale
            if prefab['cl'] == 4:
                density = prefab['density']
        pos.append(xyz(part, 'position'))
        volume.append(capacity)
        mass.append(capacity * density)
    return np.array(pos), np.array(volume), np.array(mass)


def stats(parts, target):
    position, volume, mass = game_values(parts)
    heights, curve = displacement_curve(position[volume > 0], volume[volume > 0])
    buoyancy = np.average(position, weights=volume, axis=0)
    center = np.average(position, weights=mass, axis=0)
    rigid_center = center.copy()
    rigid_center[1] = min(center[1], xyz(parts[PROP], 'position')[1])
    tank = np.mean([xyz(parts[i], 'position') for i in TANKS], axis=0)
    reserve = volume.sum() - mass.sum()
    return dict(mass_t=mass.sum(), total_volume_m3=volume.sum(), reserve_t=reserve,
                waterline_m=np.interp(mass.sum(), curve, heights), mass_at_target_t=np.interp(target, heights, curve),
                buoyancy_center=buoyancy.tolist(), nominal_cg=center.tolist(), rigid_cg=rigid_center.tolist(),
                ballast_center=tank.tolist(), full_ballast_righting_arm_m=(volume.sum() * buoyancy[1] - reserve * tank[1]) / mass.sum() - rigid_center[1],
                expected_full_tank_net_force_kN=0.0,
                curve_at_ballast=[(b, float(np.interp(mass.sum() + b * reserve, curve, heights))) for b in (0, .50, .75, .90, .95, .98, .99, 1)])


def runs(mask):
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return list(zip(edges[::2], edges[1::2]))


def reference_digits(region, side, labels):
    src = np.load(HERE / f'{region}_{side:+}.npz')
    rgb = src['rgb']
    mask = (rgb.min(2) >= (112 if region == 'bow' else 105)) & np.isfinite(src['depth'])
    cy, cz, width, height, _ = REGIONS[region]
    mask[:, :220] = False
    mask[:, 436:] = False
    counts = (mask.sum(axis=1) >= 4)
    # JPEG antialiasing leaves occasional blank scanlines inside numerals.
    for first, last in runs(~counts):
        if first and last < len(counts) and last - first <= 4:
            counts[first:last] = True
    rows = [(a, b) for a, b in runs(counts) if b - a >= 14]
    if len(rows) != len(labels):
        raise ValueError((region, side, rows))
    for (a, b), label in zip(rows, labels):
        row = mask[a:b]
        columns = [(u, v) for u, v in runs(row.sum(axis=0) >= 3) if v - u >= 5]
        if len(columns) < len(label):
            # The source anti-aliasing can join the horizontal strokes of a pair.
            full_x = np.flatnonzero(row.sum(axis=0) >= 3)
            mid = round((full_x[0] + full_x[-1]) / 2)
            cut = mid - 5 + int(np.argmin(row[:, mid - 5:mid + 6].sum(axis=0)))
            columns = [(full_x[0], cut), (cut, full_x[-1] + 1)]
        elif len(columns) != len(label):
            raise ValueError((region, side, label, columns))
        for (u, v), digit in zip(columns, label):
            yy, xx = np.nonzero(row[:, u:v])
            y = cy + height / 2 - (a + yy.max() + 1) / RES
            z = cz + side * (width / 2 - (u + (xx.max() + xx.min() + 1) / 2) / RES)
            width_m = (xx.max() - xx.min() + 1) / RES
            yield digit, y, z, (yy.max() - yy.min() + 1) / RES, width_m - (.012 if len(label) == 2 else 0)


def fit_digit(part, surface, side, y, z, height, width, *, unity_view=False):
    glyph = GLYPHS[part.get('id')]
    points = np.unique(glyph.reshape(-1, 3), axis=0)
    cy = y + height / 2
    delta = .025
    dy = (surface(cy + delta, z) - surface(cy - delta, z)) / (2 * delta)
    dz = (surface(cy, z + delta) - surface(cy, z - delta)) / (2 * delta)
    for iteration in range(3):
        normal = np.array([side, -dy, -dz]); normal /= np.linalg.norm(normal)
        # Keep the projected glyph stems upright while laying the digit on the hull's local slope.
        up = np.array([side * dy, 1., 0.]); up /= np.linalg.norm(up)
        right = np.cross(up, normal)
        matrix = np.column_stack((right, up, normal) if unity_view else (-right, up, -normal))
        span = np.ptp(points, axis=0)
        thickness_scale = .08 * abs(normal[0]) if unity_view else .12
        scale = np.array([width / (span[0] * abs(right[2])), height / (span[1] * up[1]), thickness_scale])
        for _ in range(8):
            curved = (points * scale) @ matrix.T
            scale[1] *= height / np.ptp(curved[:, 1])
        triangles = (glyph * scale) @ matrix.T
        shaped = triangles.reshape(-1, 3)
        origin = np.array([side * surface(cy, z), y - shaped[:, 1].min(),
                           z - (shaped[:, 2].min() + shaped[:, 2].max()) / 2])
        triangles += origin
        visible_z = .01 if unity_view else 0.
        visible = triangles[np.max(abs(glyph[:, :, 2] - visible_z), axis=1) < .00003]
        samples = np.vstack((visible.reshape(-1, 3), visible.mean(1),
                             ((visible + np.roll(visible, 1, axis=1)) / 2).reshape(-1, 3)))
        ground = np.array([surface(p[1], p[2]) for p in samples])
        if iteration < 2:
            dy, dz, _ = np.linalg.lstsq(np.column_stack((samples[:, 1] - cy, samples[:, 2] - z,
                                                        np.ones(len(samples)))), ground, rcond=None)[0]
    angles = np.rad2deg([np.arcsin(-matrix[1, 2]), np.arctan2(matrix[0, 2], matrix[2, 2]),
                        np.arctan2(matrix[1, 0], matrix[1, 1])])
    assert np.allclose(world_rotation(angles), matrix, atol=1e-8)
    gaps = side * samples[:, 0] - ground
    origin[0] += side * (.00016 - gaps.min())
    lateral_gap = np.ptp(gaps) + .00016
    write_xyz(part, 'position', origin)
    write_xyz(part, 'rotation', angles)
    write_xyz(part, 'scale', scale)
    return dict(id=int(part.get('instanceId')), digit=str(int(part.get('id')) - 1157), base_y=y,
                base_z=z, max_gap_m=lateral_gap, normal=normal.tolist())


def adjust_marks(parts, ship, hull):
    from itertools import chain, count

    known = json.loads((HISTORY / 'los_angeles_v6_3_marks_audit.json').read_text())['marks']
    named_groups = groups(ship)
    rudder = mesh_for_rudder(parts, as_ids(named_groups['Control leaves']) + as_ids(named_groups['Sail fittings']))
    next_ids = count(max(parts) + 1)
    out = []
    for (region, body), labels in zip((('bow', hull), ('stern', rudder)), LABELS):
        for side in (-1, 1):
            old = [m for m in known if m['side'] == side and m['region'] == ('rudder' if region == 'stern' else region)]
            old.sort(key=lambda m: (m['base_y'], -side * m['base_z']))
            new = list(reference_digits(region, side, labels))
            first = 0
            old_rows = []
            for label in reversed(labels):
                row = old[first:first + len(label)]
                old_rows.append(sorted(row, key=lambda m: -side * m['base_z']))
                first += len(label)
            old_by_digit = [m for row in reversed(old_rows) for m in row]
            for mark, (digit, y, z, height, width) in zip(old_by_digit, new, strict=True):
                part = parts[mark['id']]
                assert part.get('id') == str(1157 + int(digit)), (region, side, mark, digit)
                close = body[(body[:, :, 2].min(1) < z + .3) & (body[:, :, 2].max(1) > z - .3) &
                             (body[:, :, 1].min(1) < y + .4) & (body[:, :, 1].max(1) > y - .2)]

                result = fit_digit(part, side_surface(close, side), side, y, z, height, width)
                forward = world_rotation(xyz(part, 'rotation'))[:, 2]
                baseline = world_rotation(xyz(part, 'rotation'))[:, 1]
                assert -forward[0] * side > 0 and baseline[1] > 0
                part.set('ignorePhysics', 'true')
                result['pieces'] = [mark['id']]
                if result['max_gap_m'] > .00075:
                    pieces = make_paint(GLYPHS[part.get('id')], world_rotation(xyz(part, 'rotation')),
                                        xyz(part, 'scale'), xyz(part, 'position'), close, side,
                                        chain([mark['id']], next_ids), part.find('color').get('hex'))
                    slot = list(ship).index(part)
                    ship.remove(part)
                    for j, piece in enumerate(pieces):
                        ship.insert(slot + j, piece)
                    result['pieces'] = [int(p.get('instanceId')) for p in pieces]
                out.append(dict(result, region=region, side=side, height=height, width=width))
    return out, {'bow': hull, 'stern': rudder}


def check_marks(marks, readback, surfaces, *, unity_view=False):
    for mark in marks:
        z, y, side = mark['base_z'], mark['base_y'], mark['side']
        body = surfaces[mark['region']]
        nearby = body[(body[:, :, 2].min(1) < z + .3) & (body[:, :, 2].max(1) > z - .3) &
                      (body[:, :, 1].min(1) < y + .4) & (body[:, :, 1].max(1) > y - .2)]
        surface = side_surface(nearby, side)
        all_gaps, all_insets = [], []
        for i in mark['pieces']:
            part = readback[i]
            assert part.get('ignorePhysics') == 'true'
            if part.get('id') == '701':
                points, _ = mesh(part)
                outer, inner = points[(0 if side > 0 else 1)::2], points[(1 if side > 0 else 0)::2]
                for x, yy, zz in np.vstack((inner, inner.mean(0))):
                    all_insets.append(side * x - surface(yy, zz))
                outline = outer[[0, 1, 3, 2]]
                samples = np.vstack((outer, outer.mean(0), (outline + np.roll(outline, 1, 0)) / 2))
            else:
                glyph = GLYPHS[part.get('id')]
                visible_z = .01 if unity_view else 0.
                visible = glyph[np.max(abs(glyph[:, :, 2] - visible_z), axis=1) < .00003]
                scale = xyz(part, 'scale')
                rotation = world_rotation(xyz(part, 'rotation'))
                position = xyz(part, 'position')
                world = (visible * scale) @ rotation.T + position
                samples = np.vstack((world.reshape(-1, 3), world.mean(1),
                                     ((world + np.roll(world, 1, axis=1)) / 2).reshape(-1, 3)))
                if unity_view:
                    back = glyph[np.max(abs(glyph[:, :, 2]), axis=1) < .00003]
                    inner = (back.reshape(-1, 3) * scale) @ rotation.T + position
                    all_insets.extend(side * x - surface(yy, zz) for x, yy, zz in inner)
            for x, yy, zz in samples:
                all_gaps.append(side * x - surface(yy, zz))
        assert min(all_gaps) >= -.00003 and max(all_gaps) <= .001, (mark['id'], min(all_gaps), max(all_gaps))
        assert not all_insets or max(all_insets) < 0, (mark['id'], max(all_insets))
        mark['max_gap_m'] = max(all_gaps)


def adjust_weight(parts, hull_ids, target, trim_y):
    positions, volumes, masses = game_values(parts)
    selected = np.isin(list(parts), sorted(hull_ids))
    heights, cumulative = displacement_curve(positions[volumes > 0], volumes[volumes > 0])
    goal_mass = float(np.interp(target, heights, cumulative))
    cb = np.average(positions, weights=volumes, axis=0)
    goal_cg = np.array([trim_y, cb[2]])
    baseline = np.column_stack((np.ones(len(positions)), positions[:, 1:]))
    rows = baseline[selected]
    support = (rows.T * volumes[selected] * .008)
    fixed = masses[~selected] @ baseline[~selected]
    wanted = np.r_[goal_mass, goal_mass * goal_cg] - fixed
    armor_old = np.array([int(parts[i].find('armor').get('value')) for i in list(parts) if i in hull_ids])
    armor_exact = armor_old + rows @ np.linalg.solve(support @ rows, wanted - support @ armor_old)
    armor = np.rint(armor_exact).astype(int)
    # Rebalance the integer rounding using the existing cells nearest the continuous fit.
    normalizer = np.array([1., 5., 30.])
    scaled = support / normalizer[:, None]
    remaining = (wanted - support @ armor) / normalizer
    for _ in range(130):
        change = (scaled ** 2).sum(0) - 2 * abs(remaining @ scaled)
        i = int(np.argmin(change))
        if change[i] >= -1e-10:
            break
        sign = 1 if remaining @ scaled[:, i] > 0 else -1
        armor[i] += sign
        remaining -= sign * scaled[:, i]
    assert np.min(armor) >= 13, (armor.min(), armor.max())
    fitted = dict(zip((i for i in parts if i in hull_ids), armor, strict=True))
    for i, value in fitted.items():
        parts[i].find('armor').set('value', str(value))
    return int(armor.min()), int(armor.max())


def main():
    doc = ET.parse(INPUT)
    ship = doc.find('ship')
    parts = map_parts(ship)
    marker = parts[MARKER]
    assert marker.find('color').get('hex') == 'FF0000' and marker.get('id') == '5'
    target = xyz(marker, 'position')[1]
    base_report = stats(parts, target)
    print('baseline', base_report, flush=True)
    ship.remove(parts.pop(MARKER))
    group_items = groups(ship)
    hull_ids = {i for name in HULL_GROUPS for i in as_ids(group_items[name])}
    hull = scene(parts, sorted(hull_ids))
    marks, surfaces = adjust_marks(parts, ship, hull)
    parts = map_parts(ship)
    # Position equally weighted tanks around the complete boat's volume centroid.
    non_tanks = {i: p for i, p in parts.items() if i not in TANKS}
    positions, volumes, _ = game_values(non_tanks)
    cb = np.average(positions, weights=volumes, axis=0)
    for i, dz in zip(TANKS, (-15.0, 15.0)):
        write_xyz(parts[i], 'position', [cb[0], -.85, cb[2] + dz])
    for i, side in zip(FINS, (1, -1)):
        write_xyz(parts[i], 'position', [side * 2.65, -1.72, 29.0])
        write_xyz(parts[i], 'rotation', [0, 0, 0 if side > 0 else 180])
    limits = adjust_weight(parts, hull_ids, target, -.35)
    clearance = {i: check_envelope(parts[i], hull) for i in (*TANKS, *FINS, PROP)}
    ship.set('description', 'Los Angeles I V6.4 | Marked draft and submarine trim')
    ET.indent(doc.getroot(), space='  ')
    doc.write(OUT, encoding='utf-8', xml_declaration=True)
    live = ET.parse(OUT).find('ship')
    readback = map_parts(live)
    assert len(readback) == len(live.findall('part')) == 1947 + sum(len(m['pieces']) - 1 for m in marks)
    verts = [mesh(p)[0] for p in readback.values() if p.get('id') == '701']
    d = np.array(verts)
    face = d[:, :4, 2].mean(1) - d[:, 4:, 2].mean(1)
    front = d[:, F[:2]]
    normal = np.cross(front[:, :, 1] - front[:, :, 0], front[:, :, 2] - front[:, :, 0])
    assert face.min() > 0 and np.min(normal[:, :, 2].sum(1)) > 0
    reference = map_parts(ET.parse(INPUT).find('ship'))
    assert all(np.array_equal(mesh(p)[0], mesh(readback[i])[0]) for i, p in reference.items() if p.get('id') == '701')
    check_marks(marks, readback, surfaces)
    after = stats(readback, target)
    assert abs(after['waterline_m'] - target) < .001, after
    assert np.linalg.norm((np.array(after['ballast_center']) - after['buoyancy_center'])[[0, 2]]) < .001
    horizontal_difference = (np.array(after['rigid_cg']) - after['buoyancy_center'])[[0, 2]]
    assert np.all(abs(horizontal_difference) < [.015, .001])
    assert after['full_ballast_righting_arm_m'] > .5 and after['reserve_t'] > 0
    native = list(native_triangles(live))
    for region in REGIONS:
        for side in (-1, 1):
            rgb, _ = raster(native, region, side)
            Image.fromarray(rgb).save(HERE / f'{region}_{side:+}_new.png')
    result = dict(sha256=sha256(OUT.read_bytes()).hexdigest(), input_sha256=sha256(INPUT.read_bytes()).hexdigest(),
                  source_sha256=sha256(SOURCE.read_bytes()).hexdigest(), source_scale=68.81,
                  target_m=target, input_parts=len(reference), output_parts=len(readback),
                  checked_701=len(verts), minimum_abcd_forward_m=face.min(), armor_mm=limits,
                  envelope_clearance_m=clearance, before=base_report, after=after, marks=marks)
    (HERE / 'verification.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print({k: v for k, v in result.items() if k not in ('marks', 'before')})


if __name__ == '__main__':
    main()
