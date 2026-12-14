from pathlib import Path
import copy
import hashlib
import json
import math
import sys
import xml.etree.ElementTree as ET

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent
WORK = ROOT / 'work' / 'grozovoi_v1'
sys.path.insert(0, str(WORK))

import build_v3 as V3
import validate_v4 as V4VAL

BASE = OUT / 'Grozovoi_V4.na'
V1 = OUT / 'Grozovoi_V1_Baseline.na'
MODEL = OUT / 'Grozovoi_V5.na'
BUILD = OUT / 'Grozovoi_V5_Build.json'
OBJ = Path(r'E:\海军素材\模型\雷暴 (2)\雷暴.obj')
EXPECTED_BASE = '6a8f35cb0d7308b50ee2d6d035a2f8511257be963a6d6f4649c8d091c821a83c'
EXPECTED_V1 = '8d0a0f9043802d6c29eecd540275edfbb34414baeafe36cefdd34a218850e6a3'
EXPECTED_OBJ = '2111b0a57ac885978e69f46a1d4de53548112ac9c5686a0ac3dce9d1b7029c68'
JOIN_Z = -34.5
PROFILE_COUNT = 24
SHELL_THICKNESS = 0.075
TIP_FAIRING_END_Z = -66.5
TIP_FAIRING_PASSES = 6
JOIN_SMOOTHING_SPAN = 1.0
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


def section_ring(segments, z, center_y=None, smoothing=1.0):
    points = np.asarray(segments, dtype=float).reshape(-1, 2, 3)
    if not len(points):
        raise ValueError(f'No hull section at Z={z}')

    if center_y is None:
        center_y = float((points[:, :, 1].min() + points[:, :, 1].max()) / 2.0)
    origin = np.asarray([0.0, center_y])
    starts = points[:, 0, :2] - origin
    edges = points[:, 1, :2] - points[:, 0, :2]
    angles = np.arange(PROFILE_COUNT, dtype=float) * (2.0 * math.pi / PROFILE_COUNT)
    directions = np.column_stack((np.cos(angles), np.sin(angles)))
    radii = np.full(PROFILE_COUNT, np.nan, dtype=float)

    for index, direction in enumerate(directions):
        denominator = direction[0] * edges[:, 1] - direction[1] * edges[:, 0]
        valid_edges = np.abs(denominator) > 1e-10
        edge_starts = starts[valid_edges]
        selected_edges = edges[valid_edges]
        selected_denominator = denominator[valid_edges]
        distance = (edge_starts[:, 0] * selected_edges[:, 1]
                    - edge_starts[:, 1] * selected_edges[:, 0]) / selected_denominator
        fraction = (edge_starts[:, 0] * direction[1]
                    - edge_starts[:, 1] * direction[0]) / selected_denominator
        hits = ((distance >= -1e-7) & (fraction >= -1e-7) & (fraction <= 1.0 + 1e-7))
        if np.any(hits):
            radii[index] = float(np.max(distance[hits]))

    valid = np.flatnonzero(np.isfinite(radii))
    if len(valid) < PROFILE_COUNT // 2:
        raise ValueError(f'Insufficient section coverage at Z={z}: {len(valid)}/{PROFILE_COUNT}')
    if len(valid) != PROFILE_COUNT:
        extended = np.r_[valid[-1] - PROFILE_COUNT, valid, valid[0] + PROFILE_COUNT]
        values = np.r_[radii[valid[-1]], radii[valid], radii[valid[0]]]
        missing = np.flatnonzero(~np.isfinite(radii))
        radii[missing] = np.interp(missing, extended, values)

    smoothed = (np.roll(radii, 1) + 2.0 * radii + np.roll(radii, -1)) / 4.0
    radii = radii * (1.0 - smoothing) + smoothed * smoothing
    if np.any(radii <= 0.0):
        raise ValueError(f'Non-positive radial sample at Z={z}')
    ring = np.column_stack((radii * directions[:, 0],
                            center_y + radii * directions[:, 1],
                            np.full(PROFILE_COUNT, float(z))))
    return ring, center_y


def section_smoothing_weight(z):
    amount = np.clip((JOIN_Z - float(z)) / JOIN_SMOOTHING_SPAN, 0.0, 1.0)
    return float(amount * amount * (3.0 - 2.0 * amount))


def source_ring(z):
    segments, _, _ = V3.B.top_cut(float(z))
    return section_ring(segments, z, smoothing=section_smoothing_weight(z))


def saved_ring(parts, z, center_y):
    segments = V4VAL.section_segments(parts, float(z))
    if not len(segments):
        raise ValueError(f'Saved hull has no section at Z={z}')
    ring, _ = section_ring(segments, z, center_y, smoothing=section_smoothing_weight(z))
    return ring


def aft_stations():
    ranges = [(-67.34, -66.50, 0.05),
              (-66.50, -64.24, 0.10),
              (-64.24, -60.00, 0.20),
              (-60.00, -52.00, 0.25),
              (-52.00, -40.00, 0.40),
              (-40.00, JOIN_Z, 0.25)]
    values = []
    for start, end, step in ranges:
        values.extend(np.arange(start, end, step).round(5).tolist())
        values.append(end)
    return sorted(set(round(float(value), 5) for value in values))


def base_join_weight(z):
    knots_z = np.asarray([-37.5, -37.0, -36.5, JOIN_Z], dtype=float)
    weights = np.asarray([0.0, 0.25, 0.65, 1.0], dtype=float)
    return float(np.interp(z, knots_z, weights))


def blended_ring(z, join_parts, retained_parts):
    ring, center_y = source_ring(z)
    weight = base_join_weight(z)
    if weight <= 0.0:
        return ring, center_y
    saved_parts = retained_parts if z >= JOIN_Z - 1e-7 else join_parts
    saved = saved_ring(saved_parts, z, center_y)
    return ring * (1.0 - weight) + saved * weight, center_y


def smooth_grid_normals(grid, center_y):
    normals = np.zeros_like(grid)
    station_count = len(grid)
    profile_count = grid.shape[1]
    for station in range(station_count):
        previous_station = max(0, station - 1)
        next_station = min(station_count - 1, station + 1)
        along_hull = grid[next_station] - grid[previous_station]
        across_hull = np.roll(grid[station], -1, axis=0) - np.roll(grid[station], 1, axis=0)
        for point in range(profile_count):
            normal = np.cross(along_hull[point], across_hull[point])
            length = float(np.linalg.norm(normal))
            radial = np.asarray([grid[station, point, 0],
                                 grid[station, point, 1] - center_y[station], 0.0])
            if length < 1e-10:
                normal = radial
                length = float(np.linalg.norm(normal))
            if length < 1e-10:
                raise ValueError(f'Unable to find an outward normal at {station}, {point}')
            normal /= length
            if float(np.dot(normal, radial)) < 0.0:
                normal *= -1.0
            normals[station, point] = normal
    return normals


def build_shell(ship, station_z, join_parts, retained_parts, next_id):
    rings = [blended_ring(z, join_parts, retained_parts) for z in station_z]
    outer = np.asarray([row[0] for row in rings], dtype=float)
    source_outer = outer.copy()
    center_y = np.asarray([row[1] for row in rings], dtype=float)

    # The OBJ's last aft sections shift their centroids abruptly. Smooth only
    # this radial parameterization, then fade it out before the stable hull.
    ring_angles = np.arange(PROFILE_COUNT, dtype=float) * (2.0 * math.pi / PROFILE_COUNT)
    radii = np.linalg.norm(
        outer[:, :, :2] - np.column_stack((np.zeros(len(center_y)), center_y))[:, None, :],
        axis=2)
    fair_radii = radii.copy()
    fair_centers = center_y.copy()
    for _ in range(TIP_FAIRING_PASSES):
        fair_radii = np.vstack((
            fair_radii[:1],
            (fair_radii[:-2] + 2.0 * fair_radii[1:-1] + fair_radii[2:]) / 4.0,
            fair_radii[-1:]))
        fair_centers = np.r_[
            fair_centers[0],
            (fair_centers[:-2] + 2.0 * fair_centers[1:-1] + fair_centers[2:]) / 4.0,
            fair_centers[-1]]
    fair_outer = np.stack((
        fair_radii * np.cos(ring_angles),
        fair_centers[:, None] + fair_radii * np.sin(ring_angles),
        np.broadcast_to(np.asarray(station_z, dtype=float)[:, None], fair_radii.shape)),
        axis=2)
    start_z = float(station_z[0])
    fair_span = max(TIP_FAIRING_END_Z - start_z, 1e-9)
    fair_weight = np.clip(
        (TIP_FAIRING_END_Z - np.asarray(station_z, dtype=float)) / fair_span, 0.0, 1.0)
    fair_weight = fair_weight * fair_weight * (3.0 - 2.0 * fair_weight)
    outer = outer * (1.0 - fair_weight[:, None, None]) + fair_outer * fair_weight[:, None, None]
    center_y = center_y * (1.0 - fair_weight) + fair_centers * fair_weight

    normals = smooth_grid_normals(outer, center_y)

    along_lengths = np.linalg.norm(np.diff(outer, axis=0), axis=2)
    along_lengths = np.vstack((along_lengths[:1],
                               np.minimum(along_lengths[:-1], along_lengths[1:]),
                               along_lengths[-1:]))
    across_lengths = np.linalg.norm(np.roll(outer, -1, axis=1) - outer, axis=2)
    thickness = np.minimum(SHELL_THICKNESS,
                           0.25 * np.minimum(along_lengths, across_lengths))
    thickness = np.maximum(thickness, 0.001)
    inner = outer - normals * thickness[:, :, None]

    part_ids = []
    profile_count = outer.shape[1]
    for station in range(len(station_z) - 1):
        front_index = station + 1
        for profile in range(profile_count):
            next_profile = (profile + 1) % profile_count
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
            part_ids.append(next_id)
            next_id += 1
    max_fairing_displacement = float(np.linalg.norm(outer - source_outer, axis=2).max())
    return next_id, part_ids, outer, max_fairing_displacement


def replace_anchors(ship, base_parts, base_groups, v1_parts, v1_groups, next_id):
    removed_ids = list(base_groups.get(ANCHOR_GROUP, []))
    V3.remove_parts(ship, removed_ids)
    source_ids = list(v1_groups.get(ANCHOR_GROUP, []))
    if len(source_ids) != 40 or any(v1_parts[i].get('id') != '701' for i in source_ids):
        raise ValueError(f'Unexpected V1 anchor mesh set: {len(source_ids)} parts')

    mapping = {}
    for source_id in source_ids:
        part = copy.deepcopy(v1_parts[source_id])
        part.set('instanceId', str(next_id))
        V3.add_group_part(ship, part, ANCHOR_GROUP)
        mapping[str(source_id)] = next_id
        next_id += 1
    return next_id, removed_ids, mapping


def build():
    if digest(BASE) != EXPECTED_BASE:
        raise ValueError('The V4 starting model changed after review')
    if digest(V1) != EXPECTED_V1:
        raise ValueError('The V1 anchor source changed after review')
    if digest(OBJ) != EXPECTED_OBJ:
        raise ValueError('The OBJ source changed after review')

    root, ship, base_parts, base_groups = read_ship(BASE)
    _, _, v1_parts, v1_groups = read_ship(V1)
    retained_ids = []
    remove_stern_ids = []
    for instance_id in base_groups.get('Stern Hull', []):
        low, _ = V3.B.N.mesh(base_parts[instance_id])[0].min(axis=0), None
        if low[2] < JOIN_Z - 1e-5:
            remove_stern_ids.append(instance_id)
        else:
            retained_ids.append(instance_id)
    retained_parts = [base_parts[i] for i in retained_ids]
    join_parts = [base_parts[i] for i in base_groups.get('Stern Hull', [])]
    if not retained_parts:
        raise ValueError('No retained hull is available for the aft join')
    V3.remove_parts(ship, remove_stern_ids)

    next_id = max(base_parts) + 1
    stations = aft_stations()
    next_id, new_hull_ids, outer_rings, max_fairing_displacement = build_shell(
        ship, stations, join_parts, retained_parts, next_id)
    _, _, v1_parts, v1_groups = read_ship(V1)
    next_id, removed_anchor_ids, anchor_mapping = replace_anchors(
        ship, base_parts, base_groups, v1_parts, v1_groups, next_id)

    marker_colors = {'00FF00', '0000FF', 'FF0000', 'FFFF00', 'FF00FF'}
    markers = [part.get('instanceId') for part in ship.findall('part')
               if part.find('color') is not None
               and part.find('color').get('hex', '').upper() in marker_colors]
    if markers:
        raise ValueError(f'Marker colors remain: {markers[:20]}')
    if any(part.get('id') == '1669' for part in ship.findall('part')):
        raise ValueError('The output contains a 1669 part')

    ship.set('description',
             'Grozovoi V5 | Rebuilt aft hull sections and OBJ-derived outer anchor meshes')
    ship.set('alwaysgeneratenewthumbnail', 'True')
    ET.indent(root, space='  ')
    temporary = MODEL.with_suffix('.na.tmp')
    ET.ElementTree(root).write(temporary, encoding='utf-8', xml_declaration=True)
    temporary.replace(MODEL)

    report = {
        'input_v4': str(BASE),
        'input_v4_sha256': digest(BASE),
        'reference_v1': str(V1),
        'reference_v1_sha256': digest(V1),
        'source_obj': str(OBJ),
        'source_obj_sha256': EXPECTED_OBJ,
        'source_transform': 'OBJ uniformly scaled by 15, same origin, +Z forward',
        'stern_tip_fairing': {
            'end_z_m': TIP_FAIRING_END_Z,
            'longitudinal_smoothing_passes': TIP_FAIRING_PASSES,
            'max_outer_displacement_m': max_fairing_displacement,
        },
        'removed_stern_part_ids': sorted(remove_stern_ids),
        'retained_stern_part_ids': sorted(retained_ids),
        'stern_join_z_m': JOIN_Z,
        'stern_station_count': len(stations),
        'stern_station_z_m': stations,
        'stern_profile_points': PROFILE_COUNT,
        'stern_shell_thickness_max_m': SHELL_THICKNESS,
        'added_stern_701_ids': new_hull_ids,
        'stern_outer_rings_m': outer_rings.tolist(),
        'removed_native_anchor_ids': sorted(removed_anchor_ids),
        'copied_v1_anchor_id_mapping': anchor_mapping,
        'anchor_piece_count': len(anchor_mapping),
        'part_count': len(ship.findall('part')),
        'output_sha256': digest(MODEL),
    }
    BUILD.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({
        'output': str(MODEL),
        'output_sha256': report['output_sha256'],
        'part_count': report['part_count'],
        'stern_station_count': report['stern_station_count'],
        'stern_profile_points': report['stern_profile_points'],
        'stern_cells': len(new_hull_ids),
        'stern_join_z_m': report['stern_join_z_m'],
        'stern_tip_fairing_max_displacement_m': max_fairing_displacement,
        'anchor_pieces': report['anchor_piece_count'],
        'removed_native_anchors': report['removed_native_anchor_ids'],
    }, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    build()
