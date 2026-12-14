from collections import Counter, defaultdict
from copy import deepcopy
from itertools import permutations
import hashlib
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

D = Path(__file__).resolve().parent
ROOT = D.parent
WORK = ROOT / 'work' / 'grozovoi_v1'
sys.path[:0] = [str(WORK), str(D)]

import build_v3 as V3
import build_v5 as V5
import validate_v4 as V4VAL

MODEL = D / 'Grozovoi_V5.na'
BUILD = D / 'Grozovoi_V5_Build.json'
VERIFY = D / 'Grozovoi_V5_Verification.json'
SEAM_TOLERANCE = 0.001


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_ship(path):
    root = ET.parse(path).getroot()
    ship = root.find('ship')
    parts = {int(part.get('instanceId')): part for part in ship.findall('part')}
    groups = {
        group.get('name'): [int(value) for value in group.get('ids', '').split(',') if value]
        for group in ship.findall('./partGroups/group')
    }
    return ship, parts, groups


def canonical(element):
    element = deepcopy(element)
    for node in element.iter():
        if node.text is not None and not node.text.strip():
            node.text = None
        if node.tail is not None and not node.tail.strip():
            node.tail = None
    return ET.tostring(element, encoding='utf-8')


def max_cloud_gap(points):
    points = np.asarray(points, dtype=float)
    if len(points) < 2:
        return 0.0
    return float(np.linalg.norm(points[:, None, :] - points[None, :, :], axis=2).max())


def point_segment_distance(point, segment):
    first, second = segment
    direction = second - first
    amount = float(np.dot(point - first, direction) / max(np.dot(direction, direction), 1e-20))
    nearest = first + np.clip(amount, 0.0, 1.0) * direction
    return float(np.linalg.norm(point - nearest))


def nearest_section_distance(points, segments):
    return max(min(point_segment_distance(point, segment) for segment in segments)
               for point in points)


def match_vertices(expected, actual):
    distances = np.linalg.norm(expected[:, None, :] - actual[None, :, :], axis=2)
    pairs = sorted((float(distances[i, j]), i, j)
                   for i in range(len(expected)) for j in range(len(actual)))
    expected_to_actual = {}
    used_actual = set()
    for distance, expected_index, actual_index in pairs:
        if expected_index in expected_to_actual or actual_index in used_actual:
            continue
        expected_to_actual[expected_index] = actual_index
        used_actual.add(actual_index)
        if len(expected_to_actual) == len(expected):
            break
    error = max(distances[index, actual_index]
                for index, actual_index in expected_to_actual.items())
    return expected_to_actual, float(error)


def inner_vertex_assignment(expected, inner):
    costs = np.linalg.norm(expected[:, None, :] - inner[None, :, :], axis=2)
    assignment = min(
        permutations(range(len(inner))),
        key=lambda order: sum(costs[index, order[index]] for index in range(len(expected))))
    return assignment


def validate():
    build = json.loads(BUILD.read_text(encoding='utf-8'))
    base_ship, base_parts, base_groups = read_ship(V5.BASE)
    ship, parts, groups = read_ship(MODEL)
    _, v1_parts, v1_groups = read_ship(V5.V1)

    if digest(V5.BASE) != build['input_v4_sha256']:
        raise ValueError('V4 input hash changed after the V5 build')
    if digest(V5.V1) != build['reference_v1_sha256']:
        raise ValueError('V1 anchor hash changed after the V5 build')
    if digest(V5.OBJ) != build['source_obj_sha256']:
        raise ValueError('OBJ hash changed after the V5 build')
    if digest(MODEL) != build['output_sha256']:
        raise ValueError('The final V5 model changed after construction')
    if len(parts) != len(ship.findall('part')):
        raise ValueError('Duplicate part instance IDs')

    memberships = defaultdict(list)
    for group in ship.findall('./partGroups/group'):
        identifiers = [int(value) for value in group.get('ids', '').split(',') if value]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError(f'Duplicate IDs in group {group.get("name")}')
        if identifiers and int(group.get('primary', '-1')) not in identifiers:
            raise ValueError(f'Invalid primary ID in group {group.get("name")}')
        for identifier in identifiers:
            if identifier not in parts:
                raise ValueError(f'Group {group.get("name")} references missing part {identifier}')
            memberships[identifier].append(group.get('name'))
    if set(memberships) != set(parts):
        raise ValueError('A part is missing a group or a group contains an unknown part')

    removed = set(build['removed_stern_part_ids']) | set(build['removed_native_anchor_ids'])
    added_stern = [int(identifier) for identifier in build['added_stern_701_ids']]
    anchor_map = {int(source): int(target)
                  for source, target in build['copied_v1_anchor_id_mapping'].items()}
    added = set(added_stern) | set(anchor_map.values())
    expected_ids = (set(base_parts) - removed) | added
    if set(parts) != expected_ids:
        raise ValueError('V5 part additions or removals do not match the build record')
    for identifier in set(base_parts) - removed:
        if canonical(base_parts[identifier]) != canonical(parts[identifier]):
            raise ValueError(f'An unrelated V4 part changed: {identifier}')

    for source_id, target_id in anchor_map.items():
        expected = deepcopy(v1_parts[source_id])
        expected.set('instanceId', str(target_id))
        if canonical(expected) != canonical(parts[target_id]):
            raise ValueError(f'Copied V1 anchor geometry changed at part {target_id}')
    if set(anchor_map) != set(v1_groups.get('Bow Anchors', [])):
        raise ValueError('The complete V1 anchor assembly was not copied')

    marker_colors = {'00FF00', '0000FF', 'FF0000', 'FFFF00', 'FF00FF'}
    markers = [identifier for identifier, part in parts.items()
               if part.find('color') is not None
               and part.find('color').get('hex', '').upper() in marker_colors]
    freeforms = [identifier for identifier, part in parts.items() if part.get('id') == '1669']
    if markers or freeforms:
        raise ValueError(f'Markers or 1669 parts remain: markers={markers[:20]}, 1669={freeforms}')

    forward_failures = []
    minimum_forward_delta = math.inf
    minimum_forward_normal = math.inf
    minimum_volume = math.inf
    minimum_new_jacobian = math.inf
    for identifier, part in parts.items():
        if part.get('id') not in ('0', '701'):
            continue
        vertices, faces = V3.B.N.mesh(part)
        volume = float(V3.B.N.volume(vertices, faces))
        if not np.isfinite(vertices).all() or volume <= 1e-9:
            raise ValueError(f'Invalid native geometry at part {identifier}')
        minimum_volume = min(minimum_volume, volume)
        if part.get('id') != '701':
            continue
        delta = float(vertices[:4, 2].mean() - vertices[4:, 2].mean())
        normals = V3.B.normal(vertices[V3.B.N.F[:2]])
        normal_z = float(V3.B.unit(normals).sum(axis=0)[2])
        minimum_forward_delta = min(minimum_forward_delta, delta)
        minimum_forward_normal = min(minimum_forward_normal, normal_z)
        if delta <= 0.0 or normal_z <= 0.0:
            forward_failures.append(identifier)
        jacobian = float(V3.B.jacobian_min(vertices[:4], vertices[4:]))
        if identifier in added:
            minimum_new_jacobian = min(minimum_new_jacobian, jacobian)
            if jacobian < -1e-8:
                raise ValueError(f'Folded new 701 part {identifier}: {jacobian}')
    if forward_failures:
        raise ValueError(f'701 ABCD face orientation failed: {forward_failures[:20]}')

    station_z = build['stern_station_z_m']
    rings = np.asarray(build['stern_outer_rings_m'], dtype=float)
    profile_count = int(build['stern_profile_points'])
    if rings.shape != (len(station_z), profile_count, 3):
        raise ValueError(f'Unexpected stern ring data shape: {rings.shape}')
    if len(added_stern) != (len(station_z) - 1) * profile_count:
        raise ValueError('The aft shell is missing segment cells')

    outer_occurrences = defaultdict(list)
    inner_occurrences = defaultdict(list)
    outer_vertex_error = 0.0
    for station in range(len(station_z) - 1):
        for profile in range(profile_count):
            next_profile = (profile + 1) % profile_count
            identifier = added_stern[station * profile_count + profile]
            vertices, _ = V3.B.N.mesh(parts[identifier])
            expected_outer = np.asarray([
                rings[station + 1, profile],
                rings[station + 1, next_profile],
                rings[station, profile],
                rings[station, next_profile],
            ])
            actual_indices, error = match_vertices(expected_outer, vertices)
            outer_vertex_error = max(outer_vertex_error, error)
            used = set(actual_indices.values())
            inner_indices = [index for index in range(8) if index not in used]
            inner_points = vertices[inner_indices]
            inner_assignment = inner_vertex_assignment(expected_outer, inner_points)
            corner_keys = [
                (station + 1, profile),
                (station + 1, next_profile),
                (station, profile),
                (station, next_profile),
            ]
            for corner, key in enumerate(corner_keys):
                outer_occurrences[key].append(vertices[actual_indices[corner]])
                inner_occurrences[key].append(inner_points[inner_assignment[corner]])

    maximum_shell_seam_gap = max(
        max(max_cloud_gap(values) for values in occurrences.values())
        for occurrences in (outer_occurrences, inner_occurrences))
    if outer_vertex_error > SEAM_TOLERANCE or maximum_shell_seam_gap > SEAM_TOLERANCE:
        raise ValueError(
            f'Saved aft shell vertex error exceeds 1 mm: outer={outer_vertex_error}, '
            f'shared={maximum_shell_seam_gap}')

    retained_stern_ids = [identifier for identifier in base_groups.get('Stern Hull', [])
                          if identifier in parts and identifier not in removed]
    retained_stern = [parts[identifier] for identifier in retained_stern_ids]
    join_segments = V4VAL.section_segments(retained_stern, V5.JOIN_Z)
    join_points = rings[-1]
    join_vertex_gap = nearest_section_distance(join_points, join_segments)
    join_edge_midpoints = (join_points + np.roll(join_points, -1, axis=0)) / 2.0
    join_edge_deviation = nearest_section_distance(join_edge_midpoints, join_segments)
    if join_vertex_gap > SEAM_TOLERANCE:
        raise ValueError(f'Aft shell outer boundary misses the retained hull by {join_vertex_gap} m')

    anchor_ids = sorted(anchor_map.values())
    anchor_vertices = np.concatenate([V3.B.N.mesh(parts[identifier])[0] for identifier in anchor_ids])
    part_types = Counter(part.get('id') for part in parts.values())
    report = {
        'passed': True,
        'model_sha256': digest(MODEL),
        'input_v4_sha256': digest(V5.BASE),
        'v1_geometry_sha256': digest(V5.V1),
        'obj_sha256': digest(V5.OBJ),
        'part_count': len(parts),
        'part_types': dict(part_types),
        'changed_parts': len(removed) + len(added),
        'removed_native_anchor_count': len(build['removed_native_anchor_ids']),
        'added_v1_anchor_count': len(anchor_ids),
        'anchor_bounds_m': {
            'min': anchor_vertices.min(axis=0).tolist(),
            'max': anchor_vertices.max(axis=0).tolist(),
        },
        'marker_colors_remaining': markers,
        'remaining_1669_parts': len(freeforms),
        '701_checked': sum(part.get('id') == '701' for part in parts.values()),
        '701_forward_failures': len(forward_failures),
        'minimum_abcd_forward_difference_m': minimum_forward_delta,
        'minimum_abcd_forward_normal_z': minimum_forward_normal,
        'minimum_new_701_jacobian': minimum_new_jacobian,
        'minimum_native_0_or_701_volume_m3': minimum_volume,
        'aft_shell_station_count': len(station_z),
        'aft_shell_profile_points': profile_count,
        'aft_shell_cells': len(added_stern),
        'aft_shell_min_z_m': float(rings[:, :, 2].min()),
        'aft_shell_join_z_m': float(rings[:, :, 2].max()),
        'aft_shell_tip_fairing_max_displacement_m': build['stern_tip_fairing']['max_outer_displacement_m'],
        'aft_shell_saved_outer_vertex_error_m': outer_vertex_error,
        'aft_shell_shared_seam_gap_max_m': maximum_shell_seam_gap,
        'aft_join_vertex_gap_m': join_vertex_gap,
        'aft_join_edge_midpoint_deviation_m': join_edge_deviation,
        'game_full_load_test': False,
    }
    VERIFY.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    validate()
