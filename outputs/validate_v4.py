from pathlib import Path
import collections
import copy
import hashlib
import json
import math
import xml.etree.ElementTree as ET

import numpy as np

import build_v3 as V3
import validate_v3 as V3VAL
from build_v4 import BASE, BUILD, MODEL, OBJ, OUT, V1, digest, read_ship

D = Path(__file__).resolve().parent
V1_REPORT = OUT.parent / 'outputs' / 'Grozovoi_V1' / 'Grozovoi_V1_Verification.json'
V2_MARKED = OUT / 'Grozovoi_V2_Marked_Input.na'


def canonical(element):
    element = copy.deepcopy(element)
    for node in element.iter():
        if node.text is not None and not node.text.strip():
            node.text = None
        if node.tail is not None and not node.tail.strip():
            node.tail = None
    return ET.tostring(element, encoding='utf-8')


def section_segments(parts, z):
    result = []
    for part in parts:
        mesh = V3.B.N.mesh(part)
        if mesh is None:
            continue
        vertices, faces = mesh
        for triangle in vertices[faces]:
            hits = []
            for a, b in ((0, 1), (1, 2), (2, 0)):
                first, second = triangle[a], triangle[b]
                da, db = first[2] - z, second[2] - z
                if abs(da) < 1e-8 and abs(db) < 1e-8:
                    hits.extend((first, second))
                elif abs(da) < 1e-8:
                    hits.append(first)
                elif abs(db) < 1e-8:
                    hits.append(second)
                elif da * db < 0:
                    hits.append(first + (second - first) * (-da / (db - da)))
            unique = []
            for point in hits:
                if not any(np.linalg.norm(point - other) < 1e-7 for other in unique):
                    unique.append(point)
            if len(unique) >= 2:
                first, second = max(
                    ((unique[i], unique[j])
                     for i in range(len(unique)) for j in range(i + 1, len(unique))),
                    key=lambda pair: np.linalg.norm(pair[0] - pair[1]))
                if np.linalg.norm(first - second) > 1e-8:
                    result.append([first, second])
    return np.asarray(result, dtype=float).reshape(-1, 2, 3)


def point_segment_distance(point, segment):
    first, second = segment
    direction = second - first
    amount = float(np.dot(point - first, direction) / max(np.dot(direction, direction), 1e-20))
    nearest = first + np.clip(amount, 0, 1) * direction
    return float(np.linalg.norm(point - nearest))


def directed_segment_distance(source, target):
    points = np.concatenate([source.reshape(-1, 3), source.mean(axis=1)], axis=0)
    return max(min(point_segment_distance(point, segment) for segment in target)
               for point in points)


def section_distance(a, b):
    if not len(a) or not len(b):
        return math.inf
    return max(directed_segment_distance(a, b), directed_segment_distance(b, a))


def part_bounds(parts, ids):
    lows, highs = [], []
    for instance_id in ids:
        vertices, _ = V3.B.N.mesh(parts[instance_id])
        lows.append(vertices.min(axis=0))
        highs.append(vertices.max(axis=0))
    return np.min(lows, axis=0), np.max(highs, axis=0)


def shaft_end_rings(part):
    vertices, _ = V3.B.N.mesh(part)
    if len(vertices) != 48:
        raise ValueError(f'Unexpected 0 hull vertex count for {part.get("instanceId")}')
    return vertices[:24], vertices[24:]


def ring_at_z(part, z):
    rings = shaft_end_rings(part)
    return min(rings, key=lambda points: abs(float(points[:, 2].mean()) - z))


def point_cloud_gap(a, b):
    distances = np.linalg.norm(a[:, None, :] - b[None, :, :], axis=2)
    return float(max(distances.min(axis=0).max(), distances.min(axis=1).max()))


def validate():
    _, base, base_parts, base_groups = read_ship(BASE)
    _, ship, parts, groups = read_ship(MODEL)
    build = json.loads(BUILD.read_text(encoding='utf-8'))
    v1_checks = json.loads(V1_REPORT.read_text(encoding='utf-8'))
    v2_marked_ship = ET.parse(V2_MARKED).getroot().find('ship')
    v2_marked = {int(part.get('instanceId')): part for part in v2_marked_ship.findall('part')}

    if digest(BASE) != build['input_v3_sha256'] or digest(V1) != build['reference_v1_sha256']:
        raise ValueError('Source hash changed during validation')
    if digest(OBJ) != build['source_obj_sha256']:
        raise ValueError('OBJ hash changed during validation')
    if digest(MODEL) != build['output_sha256']:
        raise ValueError('The saved V4 model changed after construction')

    if len(parts) != len(ship.findall('part')):
        raise ValueError('Duplicate instance IDs')
    group_members = [instance_id for values in groups.values() for instance_id in values]
    if any(instance_id not in parts for instance_id in group_members):
        raise ValueError('A part group references a missing instance')
    if not set(parts).issubset(set(group_members)):
        raise ValueError('Some parts have no group membership')
    for group in ship.findall('./partGroups/group'):
        ids = [int(value) for value in group.get('ids', '').split(',') if value]
        if ids and int(group.get('primary', '-1')) not in ids:
            raise ValueError(f'Invalid primary part for {group.get("name")}')

    freeforms = [instance_id for instance_id, part in parts.items() if part.get('id') == '1669']
    if freeforms:
        raise ValueError(f'1669 parts remain: {freeforms}')
    marker_colors = {'00FF00', '0000FF', 'FF0000', 'FFFF00', 'FF00FF'}
    markers = [instance_id for instance_id, part in parts.items()
               if part.find('color') is not None
               and part.find('color').get('hex', '').upper() in marker_colors]
    if markers:
        raise ValueError(f'Marker colors remain: {markers[:20]}')

    expected_parts = set(base_parts) - set(build['removed_instance_ids'])
    added_ids = set()
    for mapping in build['added_from_v1'].values():
        added_ids.update(int(instance_id) for instance_id in mapping.values())
    if set(parts) != expected_parts | added_ids:
        raise ValueError('V4 part changes do not match the recorded replacement set')

    for instance_id in sorted(expected_parts):
        if canonical(base_parts[instance_id]) != canonical(parts[instance_id]):
            raise ValueError(f'An unrelated V3 part changed: {instance_id}')

    for group_name, mapping in build['added_from_v1'].items():
        if group_name == 'Main Propeller Shafts':
            source_group = 'Shafts and Rudder'
        elif group_name in ('Aft Deck', 'Bow Deck'):
            source_group = 'Deck'
        else:
            source_group = group_name
        ids = [int(instance_id) for instance_id in mapping.values()]
        if not set(ids).issubset(set(groups.get(source_group, []))):
            raise ValueError(f'Copied pieces are missing from {source_group}')

    old_anchor_ids = base_groups.get('Bow Anchors', [])
    new_anchor_ids = groups.get('Bow Anchors', [])
    anchor_types = collections.Counter(parts[i].get('id') for i in new_anchor_ids)
    if anchor_types != collections.Counter({'893': 2, '894': 2}):
        raise ValueError(f'Unexpected anchor types: {anchor_types}')
    if set(old_anchor_ids) != set(new_anchor_ids):
        raise ValueError('The native anchor pair changed during the hull rebuild')
    for instance_id in old_anchor_ids:
        if canonical(base_parts[instance_id]) != canonical(parts[instance_id]):
            raise ValueError(f'Native anchor {instance_id} changed during the hull rebuild')

    changed_geometry = {int(instance_id) for instance_id in added_ids}
    forward_failures = []
    minimum_forward_delta = math.inf
    minimum_forward_normal = math.inf
    minimum_volume = math.inf
    minimum_new_jacobian = math.inf
    for instance_id, part in parts.items():
        kind = part.get('id')
        if kind not in ('0', '701'):
            continue
        vertices, faces = V3.B.N.mesh(part)
        volume = V3.B.N.volume(vertices, faces)
        if not np.isfinite(vertices).all() or volume <= 1e-9:
            raise ValueError(f'Invalid actual mesh for {instance_id}')
        minimum_volume = min(minimum_volume, volume)
        if kind != '701':
            continue
        delta = float(vertices[:4, 2].mean() - vertices[4:, 2].mean())
        normals = V3.B.normal(vertices[V3.B.N.F[:2]])
        normal_z = float(V3.B.unit(normals).sum(axis=0)[2])
        minimum_forward_delta = min(minimum_forward_delta, delta)
        minimum_forward_normal = min(minimum_forward_normal, normal_z)
        if delta <= 0 or normal_z <= 0:
            forward_failures.append(instance_id)
        jacobian = float(V3.B.jacobian_min(vertices[:4], vertices[4:]))
        if instance_id in changed_geometry:
            minimum_new_jacobian = min(minimum_new_jacobian, jacobian)
            if jacobian < -1e-8:
                raise ValueError(f'Folded new 701 part {instance_id}: {jacobian}')
    if forward_failures:
        raise ValueError(f'701 ABCD faces point away from the bow: {forward_failures[:20]}')

    blue_seams = V3VAL.blue_seams(v2_marked, parts)
    if len(blue_seams) != 16 or max(row['gap_m'] for row in blue_seams) > 0.001:
        raise ValueError('The doubled blue hull sections are no longer joined within 1 mm')
    v3_build = json.loads((D / 'build_v3.json').read_text(encoding='utf-8'))
    blue_parts = v3_build['blue_source_ids'] + v3_build['blue_added_ids']
    if any(canonical(base_parts[int(i)]) != canonical(parts[int(i)]) for i in blue_parts):
        raise ValueError('A doubled blue hull section changed during the final rebuild')
    if any(int(i) not in parts for i in v3_build['green_added_ids']):
        raise ValueError('A rebuilt green transition part is missing')

    aft_added = [int(i) for i in build['added_from_v1']['Stern Hull'].values()]
    aft_low, aft_high = part_bounds(parts, aft_added)
    if abs(aft_low[2] - (-67.347)) > 0.002 or abs(aft_high[2] - (-52.0)) > 0.002:
        raise ValueError(f'The replacement aft hull does not span the tail: {aft_low[2]}, {aft_high[2]}')

    retained_stern = [i for i in base_groups.get('Stern Hull', [])
                      if i in parts and i not in build['removed_instance_ids']]
    aft_join = section_distance(section_segments([parts[i] for i in aft_added], -52.0),
                                section_segments([parts[i] for i in retained_stern], -52.0))
    if not np.isfinite(aft_join) or aft_join > 0.001:
        raise ValueError(f'The aft hull join at Z=-52 m exceeds 1 mm: {aft_join}')

    aft_deck_ids = [int(i) for i in build['added_from_v1']['Aft Deck'].values()]
    bow_deck_ids = [int(i) for i in build['added_from_v1']['Bow Deck'].values()]
    retained_deck = [i for i in base_groups.get('Deck', [])
                     if i in parts and i not in build['removed_instance_ids']]
    aft_deck_join = section_distance(section_segments([parts[i] for i in aft_deck_ids], -52.0),
                                     section_segments([parts[i] for i in retained_deck], -52.0))
    bow_deck_join = section_distance(section_segments([parts[i] for i in bow_deck_ids], 56.7),
                                     section_segments([parts[i] for i in retained_deck], 56.7))
    if not np.isfinite(aft_deck_join) or aft_deck_join > 0.001:
        raise ValueError(f'The aft deck join at Z=-52 m exceeds 1 mm: {aft_deck_join}')
    if not np.isfinite(bow_deck_join) or bow_deck_join > 0.001:
        raise ValueError(f'The bow deck join at Z=56.7 m exceeds 1 mm: {bow_deck_join}')

    aft_sections = []
    for z in (-67.25, -67.0, -66.0, -65.0, -64.24, -63.5, -62.0,
              -60.0, -58.0, -56.0, -55.5, -54.0, -52.0):
        segments = section_segments([parts[i] for i in groups['Stern Hull']], z)
        if not len(segments):
            raise ValueError(f'Missing stern cross-section at Z={z}')
        points = segments.reshape(-1, 3)
        aft_sections.append({
            'z': z,
            'section_segments': len(segments),
            'x_bounds_m': [float(points[:, 0].min()), float(points[:, 0].max())],
            'y_bounds_m': [float(points[:, 1].min()), float(points[:, 1].max())],
        })

    aft_deck_sections = []
    for z in (-67.0, -66.0, -65.0, -64.24, -63.5, -62.0,
              -60.0, -58.0, -56.0, -55.5, -54.0, -53.0, -52.0):
        segments = section_segments([parts[i] for i in groups['Deck']], z)
        if not len(segments):
            raise ValueError(f'Missing stern deck cross-section at Z={z}')
        aft_deck_sections.append({'z': z, 'section_segments': len(segments)})

    bow_deck_sections = []
    for z in (56.7, 57.3, 58.25, 60.0, 63.18, 65.0, 66.22, 67.2, 68.0):
        segments = section_segments([parts[i] for i in groups['Deck']], z)
        if not len(segments):
            raise ValueError(f'Missing bow deck cross-section at Z={z}')
        bow_deck_sections.append({'z': z, 'section_segments': len(segments)})

    shaft_mapping = build['added_from_v1']['Main Propeller Shafts']
    shaft_ids = [int(instance_id) for instance_id in shaft_mapping.values()]
    if len(shaft_ids) != 6 or any(parts[i].get('id') != '0' for i in shaft_ids):
        raise ValueError('The twin propeller shafts must use six native 0 parts')
    shaft_join_gaps = []
    for sign in (-1, 1):
        side = [i for i in shaft_ids
                if float(V3.B.N.mesh(parts[i])[0][:, 0].mean()) * sign > 0]
        side.sort(key=lambda i: float(V3.B.N.mesh(parts[i])[0][:, 2].mean()), reverse=True)
        if len(side) != 3:
            raise ValueError(f'Expected three 0 shaft segments on side {sign}')
        for index, (first_id, second_id) in enumerate(zip(side, side[1:])):
            shared_z = -38.5 if index == 0 else -55.96
            gap = point_cloud_gap(ring_at_z(parts[first_id], shared_z),
                                  ring_at_z(parts[second_id], shared_z))
            shaft_join_gaps.append({'side': sign, 'z': shared_z, 'gap_m': gap})
            if gap > 0.001:
                raise ValueError(f'0 shaft end rings do not meet within 1 mm: {gap}')

    v1_seams = v1_checks['seams']
    for name, seam in v1_seams.items():
        if seam['within_1_mm'] != seam['samples']:
            raise ValueError(f'The V1 source seam failed its 1 mm check: {name}')

    report = {
        'passed': True,
        'model_sha256': digest(MODEL),
        'input_v3_sha256': digest(BASE),
        'v1_geometry_sha256': digest(V1),
        'obj_sha256': digest(OBJ),
        'parts': len(parts),
        'combined_with_upper_and_funnels': len(parts) + 443,
        'part_types': dict(collections.Counter(part.get('id') for part in parts.values())),
        'removed_1669_ids': build['removed_1669_ids'],
        'remaining_1669_parts': 0,
        'added_v1_701': {
            name: len(mapping)
            for name, mapping in build['added_from_v1'].items() if name != 'Main Propeller Shafts'
        },
        'added_native_0_propeller_shafts': len(shaft_ids),
        '701_checked': sum(part.get('id') == '701' for part in parts.values()),
        '701_forward_failures': len(forward_failures),
        'minimum_abcd_forward_difference_m': minimum_forward_delta,
        'minimum_abcd_forward_normal_z': minimum_forward_normal,
        'minimum_new_701_jacobian': minimum_new_jacobian,
        'minimum_native_0_or_701_volume_m3': minimum_volume,
        'aft_hull_bounds_m': {'min_z': float(aft_low[2]), 'max_z': float(aft_high[2])},
        'aft_join_at_z_minus_52_gap_m': aft_join,
        'aft_deck_join_at_z_minus_52_gap_m': aft_deck_join,
        'bow_deck_join_at_z_56_7_gap_m': bow_deck_join,
        'aft_section_checks': aft_sections,
        'aft_deck_section_checks': aft_deck_sections,
        'bow_deck_section_checks': bow_deck_sections,
        'source_v1_seams_within_1_mm': {
            name: seam['within_1_mm'] == seam['samples'] for name, seam in v1_seams.items()
        },
        'blue_shared_seams': len(blue_seams),
        'blue_shared_gap_max_m': max(row['gap_m'] for row in blue_seams),
        'native_anchor_parts': dict(anchor_types),
        'anchor_ids': new_anchor_ids,
        'shaft_end_ring_gaps': shaft_join_gaps,
        'marker_colors_remaining': markers,
        'game_full_load_test': False,
    }
    path = OUT / 'Grozovoi_V4_Verification.json'
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    validate()
