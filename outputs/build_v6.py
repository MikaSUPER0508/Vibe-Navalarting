from copy import deepcopy
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent

import sys
sys.path[:0] = [str(ROOT / 'work' / 'grozovoi_v1'), str(OUT)]

import build_v3 as V3
import build_v5 as V5
import validate_v4 as V4VAL

BASE = OUT / 'Grozovoi_V5.na'
BASE_BUILD = OUT / 'Grozovoi_V5_Build.json'
ANCHOR_SOURCE = OUT / 'Grozovoi_V2.na'
OBJ = V5.OBJ
MODEL = OUT / 'Grozovoi_V6.na'
BUILD = OUT / 'Grozovoi_V6_Build.json'
EXPECTED_BASE = '63302cb6d679b9d02b7f8d13a6a9d193a0235ef54fcd39a8cc62ff5cd0290d53'
EXPECTED_ANCHORS = 'fb1443dafd5afd166dd5bcdcb30f16451fa8294db2d6fcca79c4f3fbbfb1ccc1'
EXPECTED_OBJ = '2111b0a57ac885978e69f46a1d4de53548112ac9c5686a0ac3dce9d1b7029c68'
PROFILE_COUNT = 24
CAP_FORWARD_DEPTH = 0.02
ANCHOR_GROUP = 'Bow Anchors'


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
    return root, ship, parts, groups


def ray_radius(segments, center_y, angle):
    points = np.asarray(segments, dtype=float).reshape(-1, 2, 3)[:, :, :2].copy()
    points[:, :, 1] -= center_y
    starts = points[:, 0]
    edges = points[:, 1] - points[:, 0]
    direction = np.asarray([np.cos(angle), np.sin(angle)])
    denominator = direction[0] * edges[:, 1] - direction[1] * edges[:, 0]
    valid = np.abs(denominator) > 1e-10
    if not np.any(valid):
        return 0.0
    distance = ((starts[valid, 0] * edges[valid, 1]
                 - starts[valid, 1] * edges[valid, 0]) / denominator[valid])
    fraction = ((starts[valid, 0] * direction[1]
                 - starts[valid, 1] * direction[0]) / denominator[valid])
    hits = ((distance >= -1e-7) & (fraction >= -1e-7) & (fraction <= 1.0 + 1e-7))
    return float(np.max(distance[hits])) if np.any(hits) else 0.0


def seam_profile_angles(segments, center_y):
    points = np.asarray(segments, dtype=float).reshape(-1, 2, 3)[:, :, :2].copy()
    points[:, :, 1] -= center_y
    endpoints = points.reshape(-1, 2)
    corners = []
    for point in np.unique(np.round(endpoints, 10), axis=0):
        radius = float(np.linalg.norm(point))
        if radius <= 1e-9:
            continue
        angle = float(np.arctan2(point[1], point[0]) % (2.0 * np.pi))
        if abs(radius - ray_radius(segments, center_y, angle)) <= 1e-6:
            corners.append(angle)

    corners.sort()
    unique = []
    for angle in corners:
        if not unique or angle - unique[-1] > 1e-6:
            unique.append(angle)
    if len(unique) > 1 and 2.0 * np.pi - unique[-1] + unique[0] <= 1e-6:
        unique.pop()
    if len(unique) > PROFILE_COUNT:
        raise ValueError(f'The join contour has {len(unique)} corners for {PROFILE_COUNT} samples')
    if len(unique) < 8:
        raise ValueError(f'Insufficient exact contour corners at the aft join: {len(unique)}')

    angles = list(unique)
    while len(angles) < PROFILE_COUNT:
        circular_gaps = [((angles[(index + 1) % len(angles)] - angle) % (2.0 * np.pi), index)
                         for index, angle in enumerate(angles)]
        _, index = max(circular_gaps)
        next_angle = angles[(index + 1) % len(angles)]
        gap = (next_angle - angles[index]) % (2.0 * np.pi)
        angles.append((angles[index] + gap / 2.0) % (2.0 * np.pi))
        angles.sort()
    return np.asarray(angles, dtype=float), np.asarray(unique, dtype=float)


def section_ring(segments, z, center_y=None, smoothing=1.0, angles=None):
    points = np.asarray(segments, dtype=float).reshape(-1, 2, 3)
    if not len(points):
        raise ValueError(f'No hull section at Z={z}')

    if center_y is None:
        center_y = float((points[:, :, 1].min() + points[:, :, 1].max()) / 2.0)
    if angles is None:
        angles = np.arange(PROFILE_COUNT, dtype=float) * (2.0 * np.pi / PROFILE_COUNT)
    directions = np.column_stack((np.cos(angles), np.sin(angles)))
    origin = np.asarray([0.0, center_y])
    starts = points[:, 0, :2] - origin
    edges = points[:, 1, :2] - points[:, 0, :2]
    denominator = (directions[:, 0, None] * edges[None, :, 1]
                   - directions[:, 1, None] * edges[None, :, 0])
    valid_edges = np.abs(denominator) > 1e-10
    safe_denominator = np.where(valid_edges, denominator, 1.0)
    distances = ((starts[None, :, 0] * edges[None, :, 1]
                  - starts[None, :, 1] * edges[None, :, 0]) / safe_denominator)
    fractions = ((starts[None, :, 0] * directions[:, None, 1]
                  - starts[None, :, 1] * directions[:, None, 0]) / safe_denominator)
    hits = (valid_edges & (distances >= -1e-7) & (fractions >= -1e-7)
            & (fractions <= 1.0 + 1e-7))
    radii = np.max(np.where(hits, distances, -np.inf), axis=1)
    valid = np.flatnonzero(np.isfinite(radii))
    if len(valid) < len(angles) // 4:
        raise ValueError(f'Incomplete radial section at Z={z}: {len(valid)}/{len(angles)}')
    if len(valid) != len(angles):
        extended = np.r_[valid[-1] - len(angles), valid, valid[0] + len(angles)]
        values = np.r_[radii[valid[-1]], radii[valid], radii[valid[0]]]
        missing = np.flatnonzero(~np.isfinite(radii))
        radii[missing] = np.interp(missing, extended, values)

    if smoothing:
        smoothed = (np.roll(radii, 1) + 2.0 * radii + np.roll(radii, -1)) / 4.0
        radii = radii * (1.0 - smoothing) + smoothed * smoothing
    if np.any(radii <= 0.0):
        raise ValueError(f'Non-positive radial sample at Z={z}')
    ring = np.column_stack((radii * directions[:, 0],
                            center_y + radii * directions[:, 1],
                            np.full(len(angles), float(z))))
    return ring, center_y


def section_smoothing_weight(z):
    amount = np.clip((V5.JOIN_Z - float(z)) / V5.JOIN_SMOOTHING_SPAN, 0.0, 1.0)
    return float(amount * amount * (3.0 - 2.0 * amount))


def source_ring(z, angles):
    segments, _, _ = V5.V3.B.top_cut(float(z))
    return section_ring(segments, z, smoothing=section_smoothing_weight(z), angles=angles)


def saved_ring(parts, z, center_y, angles):
    segments = V4VAL.section_segments(parts, float(z))
    if not len(segments):
        raise ValueError(f'Saved hull has no section at Z={z}')
    return section_ring(segments, z, center_y, smoothing=section_smoothing_weight(z), angles=angles)


def base_join_weight(z):
    knots_z = np.asarray([-37.5, -37.0, -36.5, V5.JOIN_Z], dtype=float)
    weights = np.asarray([0.0, 0.25, 0.65, 1.0], dtype=float)
    return float(np.interp(z, knots_z, weights))


def blended_ring(z, join_parts, retained_parts, angles):
    ring, center_y = source_ring(z, angles)
    weight = base_join_weight(z)
    if weight <= 0.0:
        return ring, center_y
    saved_parts = retained_parts if z >= V5.JOIN_Z - 1e-7 else join_parts
    saved, _ = saved_ring(saved_parts, z, center_y, angles)
    return ring * (1.0 - weight) + saved * weight, center_y


def profile_angles_at(z, seam_angles):
    uniform = np.arange(PROFILE_COUNT, dtype=float) * (2.0 * np.pi / PROFILE_COUNT)
    amount = np.clip((float(z) - V5.TIP_FAIRING_END_Z)
                     / (V5.JOIN_Z - V5.TIP_FAIRING_END_Z), 0.0, 1.0)
    amount = amount * amount * (3.0 - 2.0 * amount)
    return uniform * (1.0 - amount) + seam_angles * amount


def make_aft_shell(ship, station_z, join_parts, retained_parts, next_id, seam_angles):
    station_angles = [profile_angles_at(z, seam_angles) for z in station_z]
    rings = [blended_ring(z, join_parts, retained_parts, station_angles[index])
             for index, z in enumerate(station_z)]
    outer = np.asarray([row[0] for row in rings], dtype=float)
    source_outer = outer.copy()
    center_y = np.asarray([row[1] for row in rings], dtype=float)

    ring_angles = np.asarray(station_angles, dtype=float)
    radii = np.linalg.norm(
        outer[:, :, :2] - np.column_stack((np.zeros(len(center_y)), center_y))[:, None, :],
        axis=2)
    fair_radii = radii.copy()
    fair_centers = center_y.copy()
    for _ in range(V5.TIP_FAIRING_PASSES):
        fair_radii = np.vstack((
            fair_radii[:1],
            (fair_radii[:-2] + 2.0 * fair_radii[1:-1] + fair_radii[2:]) / 4.0,
            fair_radii[-1:]))
        fair_centers = np.r_[
            fair_centers[0],
            (fair_centers[:-2] + 2.0 * fair_centers[1:-1] + fair_centers[2:]),
            fair_centers[-1]] / np.r_[1.0, np.full(len(fair_centers) - 2, 4.0), 1.0]
    fair_outer = np.stack((
        fair_radii * np.cos(ring_angles),
        fair_centers[:, None] + fair_radii * np.sin(ring_angles),
        np.broadcast_to(np.asarray(station_z, dtype=float)[:, None], fair_radii.shape)),
        axis=2)
    start_z = float(station_z[0])
    fair_span = max(V5.TIP_FAIRING_END_Z - start_z, 1e-9)
    fair_weight = np.clip(
        (V5.TIP_FAIRING_END_Z - np.asarray(station_z, dtype=float)) / fair_span, 0.0, 1.0)
    fair_weight = fair_weight * fair_weight * (3.0 - 2.0 * fair_weight)
    outer = outer * (1.0 - fair_weight[:, None, None]) + fair_outer * fair_weight[:, None, None]
    center_y = center_y * (1.0 - fair_weight) + fair_centers * fair_weight

    normals = V5.smooth_grid_normals(outer, center_y)
    along_lengths = np.linalg.norm(np.diff(outer, axis=0), axis=2)
    along_lengths = np.vstack((along_lengths[:1],
                               np.minimum(along_lengths[:-1], along_lengths[1:]),
                               along_lengths[-1:]))
    across_lengths = np.linalg.norm(np.roll(outer, -1, axis=1) - outer, axis=2)
    thickness = np.minimum(V5.SHELL_THICKNESS,
                           0.10 * np.minimum(along_lengths, across_lengths))
    thickness = np.maximum(thickness, 0.001)
    inner = outer - normals * thickness[:, :, None]

    shell_ids = []
    for station in range(len(station_z) - 1):
        front_index = station + 1
        for profile in range(PROFILE_COUNT):
            next_profile = (profile + 1) % PROFILE_COUNT
            front = np.asarray([
                outer[front_index, profile],
                outer[front_index, next_profile],
                inner[front_index, profile],
                inner[front_index, next_profile],
            ])
            back = np.asarray([
                outer[station, profile],
                outer[station, next_profile],
                inner[station, profile],
                inner[station, next_profile],
            ])
            part = V3.make_701(np.concatenate((front, back)), next_id, V3.HULL)
            V3.add_group_part(ship, part, 'Stern Hull')
            shell_ids.append(next_id)
            next_id += 1

    cap_ids = []
    aft_ring = outer[0]
    inner_ring = inner[0]
    for profile in range(PROFILE_COUNT):
        next_profile = (profile + 1) % PROFILE_COUNT
        boundary_quad = np.asarray([
            aft_ring[profile],
            aft_ring[next_profile],
            inner_ring[profile],
            inner_ring[next_profile],
        ])
        forward_quad = boundary_quad + np.asarray([0.0, 0.0, CAP_FORWARD_DEPTH])
        part = V3.make_701(np.concatenate((forward_quad, boundary_quad)), next_id, V3.HULL)
        V3.add_group_part(ship, part, 'Stern Hull')
        cap_ids.append(next_id)
        next_id += 1

    max_fairing_displacement = float(np.linalg.norm(outer - source_outer, axis=2).max())
    return next_id, shell_ids, cap_ids, outer, inner, max_fairing_displacement


def copy_obj_anchor(ship, source_parts, source_ids, next_id):
    mapping = {}
    for source_id in source_ids:
        part = deepcopy(source_parts[source_id])
        part.set('instanceId', str(next_id))
        V3.add_group_part(ship, part, ANCHOR_GROUP)
        mapping[str(source_id)] = next_id
        next_id += 1
    return next_id, mapping


def build():
    if digest(BASE) != EXPECTED_BASE:
        raise ValueError('The V5 base changed after it was reviewed')
    if digest(ANCHOR_SOURCE) != EXPECTED_ANCHORS:
        raise ValueError('The OBJ-derived V2 anchor source changed after review')
    if digest(OBJ) != EXPECTED_OBJ:
        raise ValueError('The OBJ source changed after review')

    root, ship, base_parts, base_groups = read_ship(BASE)
    _, _, anchor_parts, anchor_groups = read_ship(ANCHOR_SOURCE)
    previous_build = json.loads(BASE_BUILD.read_text(encoding='utf-8'))
    old_stern_ids = [int(value) for value in previous_build['added_stern_701_ids']]
    old_anchor_ids = list(base_groups.get(ANCHOR_GROUP, []))
    source_anchor_ids = list(anchor_groups.get(ANCHOR_GROUP, []))
    if len(old_stern_ids) != 3504:
        raise ValueError(f'Unexpected V5 aft hull set: {len(old_stern_ids)} parts')
    if len(old_anchor_ids) != 40:
        raise ValueError(f'Unexpected V5 anchor set: {len(old_anchor_ids)} parts')
    if len(source_anchor_ids) != 184 or any(anchor_parts[i].get('id') != '701'
                                             for i in source_anchor_ids):
        raise ValueError(f'Unexpected OBJ-derived anchor set: {len(source_anchor_ids)} parts')

    v4_root, v4_ship, v4_parts, v4_groups = read_ship(V5.BASE)
    join_parts = [v4_parts[i] for i in v4_groups.get('Stern Hull', [])]
    retained_parts = [v4_parts[i] for i in previous_build['retained_stern_part_ids']]
    if not retained_parts:
        raise ValueError('No original hull sections are available at the aft join')

    V3.remove_parts(ship, set(old_stern_ids) | set(old_anchor_ids))
    next_id = max(base_parts) + 1
    station_z = V5.aft_stations()
    seam_segments = V4VAL.section_segments(retained_parts, V5.JOIN_Z)
    seam_center_y = float((seam_segments[:, :, 1].min() + seam_segments[:, :, 1].max()) / 2.0)
    profile_angles, seam_corner_angles = seam_profile_angles(seam_segments, seam_center_y)
    next_id, shell_ids, cap_ids, outer_rings, inner_rings, max_fairing_displacement = (
        make_aft_shell(ship, station_z, join_parts, retained_parts, next_id, profile_angles))
    next_id, anchor_mapping = copy_obj_anchor(ship, anchor_parts, source_anchor_ids, next_id)

    markers = {'00FF00', '0000FF', 'FF0000', 'FFFF00', 'FF00FF'}
    marker_ids = [part.get('instanceId') for part in ship.findall('part')
                  if part.find('color') is not None
                  and part.find('color').get('hex', '').upper() in markers]
    freeforms = [part.get('instanceId') for part in ship.findall('part')
                 if part.get('id') == '1669']
    if marker_ids or freeforms:
        raise ValueError(f'Marker colors or 1669 remain: markers={marker_ids[:20]}, 1669={freeforms}')

    ship.set('description',
             'Grozovoi V6 | Faired and capped stern hull, OBJ-aligned outer anchors')
    ship.set('alwaysgeneratenewthumbnail', 'True')
    ET.indent(root, space='  ')
    temporary = MODEL.with_suffix('.na.tmp')
    ET.ElementTree(root).write(temporary, encoding='utf-8', xml_declaration=True)
    temporary.replace(MODEL)

    report = {
        'input_v5': str(BASE),
        'input_v5_sha256': digest(BASE),
        'source_v2_anchor_model': str(ANCHOR_SOURCE),
        'source_v2_anchor_model_sha256': digest(ANCHOR_SOURCE),
        'source_obj': str(OBJ),
        'source_obj_sha256': digest(OBJ),
        'source_transform': 'OBJ uniformly scaled by 15, same origin, +Z forward',
        'removed_v5_stern_ids': old_stern_ids,
        'removed_v5_anchor_ids': old_anchor_ids,
        'copied_obj_anchor_id_mapping': anchor_mapping,
        'anchor_piece_count': len(anchor_mapping),
        'stern_join_z_m': V5.JOIN_Z,
        'stern_tip_z_m': station_z[0],
        'stern_station_count': len(station_z),
        'stern_station_z_m': station_z,
        'stern_profile_points': PROFILE_COUNT,
        'stern_profile_angles_rad': profile_angles.tolist(),
        'stern_join_exact_corner_angles_rad': seam_corner_angles.tolist(),
        'stern_shell_thickness_max_m': V5.SHELL_THICKNESS,
        'stern_cap_forward_depth_m': CAP_FORWARD_DEPTH,
        'stern_shell_ids': shell_ids,
        'stern_aft_cap_ids': cap_ids,
        'stern_outer_rings_m': outer_rings.tolist(),
        'stern_inner_rings_m': inner_rings.tolist(),
        'stern_tip_fairing': {
            'end_z_m': V5.TIP_FAIRING_END_Z,
            'longitudinal_smoothing_passes': V5.TIP_FAIRING_PASSES,
            'max_outer_displacement_m': max_fairing_displacement,
        },
        'part_count': len(ship.findall('part')),
        'output_sha256': digest(MODEL),
    }
    BUILD.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({
        'output': str(MODEL),
        'output_sha256': report['output_sha256'],
        'part_count': report['part_count'],
        'stern_stations': len(station_z),
        'stern_profiles': len(profile_angles),
        'aft_shell_cells': len(shell_ids),
        'aft_cap_cells': len(cap_ids),
        'seam_corners_preserved': len(seam_corner_angles),
        'anchor_pieces': len(anchor_mapping),
    }, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    build()
