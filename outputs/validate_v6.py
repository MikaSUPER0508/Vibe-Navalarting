from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

D = Path(__file__).resolve().parent
ROOT = D.parent
sys_path = [str(ROOT / 'work' / 'grozovoi_v1'), str(D)]
import sys
sys.path[:0] = sys_path

import build_v3 as V3
import build_v5 as V5
import build_v6 as V6
import validate_v4 as V4VAL
import validate_v5 as V5VAL

MODEL = D / 'Grozovoi_V6.na'
BUILD = D / 'Grozovoi_V6_Build.json'
VERIFY = D / 'Grozovoi_V6_Verification.json'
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


def distance_to_cloud(point, points):
    points = np.asarray(points, dtype=float)
    return float(np.linalg.norm(points - point, axis=1).min())


def validate():
    build = json.loads(BUILD.read_text(encoding='utf-8'))
    base_ship, base_parts, base_groups = read_ship(V6.BASE)
    anchor_ship, anchor_parts, anchor_groups = read_ship(V6.ANCHOR_SOURCE)
    ship, parts, groups = read_ship(MODEL)

    if digest(V6.BASE) != build['input_v5_sha256']:
        raise ValueError('The V5 input changed after the V6 build')
    if digest(V6.ANCHOR_SOURCE) != build['source_v2_anchor_model_sha256']:
        raise ValueError('The OBJ-derived anchor source changed after the V6 build')
    if digest(V6.OBJ) != build['source_obj_sha256']:
        raise ValueError('The OBJ reference changed after the V6 build')
    if digest(MODEL) != build['output_sha256']:
        raise ValueError('The final V6 model changed after construction')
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

    removed_stern = set(build['removed_v5_stern_ids'])
    removed_anchors = set(build['removed_v5_anchor_ids'])
    shell_ids = [int(value) for value in build['stern_shell_ids']]
    cap_ids = [int(value) for value in build['stern_aft_cap_ids']]
    anchor_mapping = {int(source): int(target)
                      for source, target in build['copied_obj_anchor_id_mapping'].items()}
    added_ids = set(shell_ids) | set(cap_ids) | set(anchor_mapping.values())
    expected_ids = (set(base_parts) - removed_stern - removed_anchors) | added_ids
    if set(parts) != expected_ids:
        raise ValueError('V6 additions or removals do not match the build record')

    for identifier in set(base_parts) - removed_stern - removed_anchors:
        if canonical(base_parts[identifier]) != canonical(parts[identifier]):
            raise ValueError(f'An unrelated V5 part changed: {identifier}')
    if set(removed_stern) != set(json.loads(V6.BASE_BUILD.read_text(encoding='utf-8'))
                                 ['added_stern_701_ids']):
        raise ValueError('The complete earlier stern set was not replaced')
    if set(removed_anchors) != set(base_groups.get(V6.ANCHOR_GROUP, [])):
        raise ValueError('The complete earlier anchor set was not removed')

    for source_id, target_id in anchor_mapping.items():
        expected = deepcopy(anchor_parts[source_id])
        expected.set('instanceId', str(target_id))
        if canonical(expected) != canonical(parts[target_id]):
            raise ValueError(f'An OBJ-derived anchor piece changed during assembly: {target_id}')
    if set(anchor_mapping) != set(anchor_groups.get(V6.ANCHOR_GROUP, [])):
        raise ValueError('The complete OBJ-derived anchor group was not copied')

    marker_colors = {'00FF00', '0000FF', 'FF0000', 'FFFF00', 'FF00FF'}
    markers = [identifier for identifier, part in parts.items()
               if part.find('color') is not None
               and part.find('color').get('hex', '').upper() in marker_colors]
    freeforms = [identifier for identifier, part in parts.items() if part.get('id') == '1669']
    if markers or freeforms:
        raise ValueError(f'Markers or 1669 parts remain: markers={markers[:20]}, 1669={freeforms}')

    forward_failures = []
    minimum_forward_delta = float('inf')
    minimum_forward_normal = float('inf')
    minimum_volume = float('inf')
    minimum_new_jacobian = float('inf')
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
        normals = V3.B.normal(vertices[faces[:2]])
        normal_z = float(normals.sum(axis=0)[2])
        minimum_forward_delta = min(minimum_forward_delta, delta)
        minimum_forward_normal = min(minimum_forward_normal, normal_z)
        if delta <= 0.0 or normal_z <= 0.0:
            forward_failures.append(identifier)
        if identifier in added_ids:
            jacobian = float(V3.B.jacobian_min(vertices[:4], vertices[4:]))
            minimum_new_jacobian = min(minimum_new_jacobian, jacobian)
            if jacobian < -1e-8:
                raise ValueError(f'Folded new 701 part {identifier}: {jacobian}')
    if forward_failures:
        raise ValueError(f'701 ABCD face orientation failed: {forward_failures[:20]}')

    station_z = build['stern_station_z_m']
    rings = np.asarray(build['stern_outer_rings_m'], dtype=float)
    inner_rings = np.asarray(build['stern_inner_rings_m'], dtype=float)
    profile_count = int(build['stern_profile_points'])
    if rings.shape != (len(station_z), profile_count, 3):
        raise ValueError(f'Unexpected outer aft ring data shape: {rings.shape}')
    if inner_rings.shape != rings.shape:
        raise ValueError(f'Unexpected inner aft ring data shape: {inner_rings.shape}')
    if len(shell_ids) != (len(station_z) - 1) * profile_count:
        raise ValueError('The aft shell is missing longitudinal or profile cells')
    if len(cap_ids) != profile_count:
        raise ValueError('The stern end cap is incomplete')

    outer_occurrences = defaultdict(list)
    inner_occurrences = defaultdict(list)
    outer_vertex_error = 0.0
    inner_vertex_error = 0.0
    for station in range(len(station_z) - 1):
        for profile in range(profile_count):
            next_profile = (profile + 1) % profile_count
            identifier = shell_ids[station * profile_count + profile]
            vertices, _ = V3.B.N.mesh(parts[identifier])
            outer_expected = np.asarray([
                rings[station + 1, profile], rings[station + 1, next_profile],
                rings[station, profile], rings[station, next_profile],
            ])
            inner_expected = np.asarray([
                inner_rings[station + 1, profile], inner_rings[station + 1, next_profile],
                inner_rings[station, profile], inner_rings[station, next_profile],
            ])
            actual_outer, error_outer = V5VAL.match_vertices(outer_expected, vertices)
            actual_inner, error_inner = V5VAL.match_vertices(inner_expected, vertices)
            outer_vertex_error = max(outer_vertex_error, error_outer)
            inner_vertex_error = max(inner_vertex_error, error_inner)
            for corner, point in enumerate(outer_expected):
                key = [(station + 1, profile), (station + 1, next_profile),
                       (station, profile), (station, next_profile)][corner]
                outer_occurrences[key].append(vertices[actual_outer[corner]])
            for corner, point in enumerate(inner_expected):
                key = [(station + 1, profile), (station + 1, next_profile),
                       (station, profile), (station, next_profile)][corner]
                inner_occurrences[key].append(vertices[actual_inner[corner]])

    shell_seam_gap = max(
        max(max_cloud_gap(values) for values in occurrences.values())
        for occurrences in (outer_occurrences, inner_occurrences))
    if max(outer_vertex_error, inner_vertex_error, shell_seam_gap) > SEAM_TOLERANCE:
        raise ValueError('The saved aft shell does not meet its 1 mm vertex tolerance')

    cap_boundary_error = 0.0
    cap_seam_gap = 0.0
    aft_ring_points = []
    first_outer = rings[0]
    first_inner = inner_rings[0]
    for profile in range(profile_count):
        next_profile = (profile + 1) % profile_count
        identifier = cap_ids[profile]
        vertices, _ = V3.B.N.mesh(parts[identifier])
        boundary = np.asarray([
            first_outer[profile], first_outer[next_profile],
            first_inner[profile], first_inner[next_profile],
        ])
        cap_boundary_error = max(cap_boundary_error,
                                 max(distance_to_cloud(point, vertices) for point in boundary))
        aft_ring_points.extend(boundary)
        if profile > 0:
            previous = V3.B.N.mesh(parts[cap_ids[profile - 1]])[0]
            shared = [first_outer[profile], first_inner[profile]]
            cap_seam_gap = max(cap_seam_gap,
                               max(max(distance_to_cloud(point, previous),
                                       distance_to_cloud(point, vertices))
                                   for point in shared))
    if cap_boundary_error > SEAM_TOLERANCE or cap_seam_gap > SEAM_TOLERANCE:
        raise ValueError('The aft end cap has a gap along its rim')

    retained_ids = [identifier for identifier in V5.read_ship(V5.BASE)[3].get('Stern Hull', [])
                    if identifier not in removed_stern]
    _, v4_parts, _ = read_ship(V5.BASE)
    retained = [v4_parts[identifier] for identifier in retained_ids]
    join_segments = V4VAL.section_segments(retained, V5.JOIN_Z)
    join_outer = rings[-1]
    join_vertex_gap = V5VAL.nearest_section_distance(join_outer, join_segments)
    join_midpoints = (join_outer + np.roll(join_outer, -1, axis=0)) / 2.0
    join_midpoint_deviation = V5VAL.nearest_section_distance(join_midpoints, join_segments)
    if max(join_vertex_gap, join_midpoint_deviation) > SEAM_TOLERANCE:
        raise ValueError(
            f'The aft shell join deviates from the retained hull: '
            f'vertices={join_vertex_gap}, edge_midpoints={join_midpoint_deviation}')

    anchor_ids = sorted(anchor_mapping.values())
    anchor_vertices = np.concatenate([V3.B.N.mesh(parts[identifier])[0] for identifier in anchor_ids])
    part_types = Counter(part.get('id') for part in parts.values())
    report = {
        'passed': True,
        'model_sha256': digest(MODEL),
        'input_v5_sha256': digest(V6.BASE),
        'v2_anchor_source_sha256': digest(V6.ANCHOR_SOURCE),
        'obj_sha256': digest(V6.OBJ),
        'part_count': len(parts),
        'part_types': dict(part_types),
        'removed_v5_stern_parts': len(removed_stern),
        'removed_v5_anchor_parts': len(removed_anchors),
        'added_stern_shell_cells': len(shell_ids),
        'added_stern_cap_cells': len(cap_ids),
        'added_obj_anchor_parts': len(anchor_ids),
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
        'aft_shell_cells': len(shell_ids),
        'aft_shell_tip_z_m': float(rings[:, :, 2].min()),
        'aft_shell_join_z_m': float(rings[:, :, 2].max()),
        'aft_shell_tip_fairing_max_displacement_m': build['stern_tip_fairing']['max_outer_displacement_m'],
        'aft_shell_outer_vertex_error_m': outer_vertex_error,
        'aft_shell_inner_vertex_error_m': inner_vertex_error,
        'aft_shell_shared_seam_gap_max_m': shell_seam_gap,
        'aft_cap_boundary_error_m': cap_boundary_error,
        'aft_cap_shared_rim_gap_max_m': cap_seam_gap,
        'aft_join_vertex_gap_m': join_vertex_gap,
        'aft_join_edge_midpoint_deviation_m': join_midpoint_deviation,
        'game_full_load_test': False,
    }
    VERIFY.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    validate()
