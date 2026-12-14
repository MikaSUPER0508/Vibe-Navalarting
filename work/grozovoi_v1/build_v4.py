from pathlib import Path
import copy
import hashlib
import json
import xml.etree.ElementTree as ET

import numpy as np

import build_v3 as V3

D = Path(__file__).resolve().parent
OUT = D.parents[1] / 'OUTPUT'
BASE = OUT / 'Grozovoi_V3.na'
V1 = OUT / 'Grozovoi_V1_Baseline.na'
MODEL = OUT / 'Grozovoi_V4.na'
BUILD = D / 'build_v4.json'
OBJ = Path(r'E:\海军素材\模型\雷暴 (2)\雷暴.obj')

EXPECTED_BASE = '80b92a9f86e5c055ef63697df60232ab1693228a0ce9bdc55b2e99940e035f06'
EXPECTED_V1 = '8d0a0f9043802d6c29eecd540275edfbb34414baeafe36cefdd34a218850e6a3'
EXPECTED_OBJ = '2111b0a57ac885978e69f46a1d4de53548112ac9c5686a0ac3dce9d1b7029c68'
JOIN_STERN_Z = -52.0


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


def world_bounds(part):
    mesh = V3.B.N.mesh(part)
    if mesh is None:
        raise ValueError(f'Unsupported source part {part.get("instanceId")}')
    return mesh[0].min(axis=0), mesh[0].max(axis=0)


def v1_aft_stern_ids(parts, groups):
    selected = []
    for instance_id in groups.get('Stern Hull', []):
        low, high = world_bounds(parts[instance_id])
        if high[2] <= JOIN_STERN_Z + 1e-5:
            selected.append(instance_id)
    return selected


def v1_deck_region_ids(parts, groups, region):
    selected = []
    for instance_id in groups.get('Deck', []):
        low, high = world_bounds(parts[instance_id])
        if region == 'aft' and low[2] < JOIN_STERN_Z - 1e-5:
            selected.append(instance_id)
        elif region == 'bow' and high[2] > 56.7 + 1e-5:
            selected.append(instance_id)
    return selected


def v1_main_shaft_ids(parts, groups):
    selected = []
    for instance_id in groups.get('Shafts and Rudder', []):
        part = parts[instance_id]
        if part.get('id') != '0':
            continue
        low, high = world_bounds(part)
        center_x = float((low[0] + high[0]) / 2)
        if (-56.3 < low[2] and high[2] < -33.6
                and 2.8 < abs(center_x) < 4.6):
            selected.append(instance_id)
    return selected


def add_copied_parts(ship, source_parts, source_ids, group_name, next_id,
                     ignore_physics=False):
    mapping = {}
    for source_id in source_ids:
        part = copy.deepcopy(source_parts[source_id])
        if part.get('id') not in ('0', '701'):
            raise ValueError(f'Unexpected V1 part type {part.get("id")} for {source_id}')
        part.set('instanceId', str(next_id))
        if ignore_physics:
            part.set('ignorePhysics', 'true')
        V3.add_group_part(ship, part, group_name)
        mapping[str(source_id)] = next_id
        next_id += 1
    return next_id, mapping


def build():
    if digest(BASE) != EXPECTED_BASE:
        raise ValueError('The V3 source changed after it was reviewed')
    if digest(V1) != EXPECTED_V1:
        raise ValueError('The archived V1 source changed after it was reviewed')
    if digest(OBJ) != EXPECTED_OBJ:
        raise ValueError('The OBJ reference changed after it was reviewed')

    root, ship, base_parts, base_groups = read_ship(BASE)
    _, _, v1_parts, v1_groups = read_ship(V1)
    freeform_ids = sorted(i for i, part in base_parts.items() if part.get('id') == '1669')
    if len(freeform_ids) != 4:
        raise ValueError(f'Expected four V3 1669 parts, found {freeform_ids}')

    bow_ids = list(v1_groups.get('Bow Hull', []))
    anchor_recess_ids = list(v1_groups.get('Anchor Recesses', []))
    aft_ids = v1_aft_stern_ids(v1_parts, v1_groups)
    aft_deck_ids = v1_deck_region_ids(v1_parts, v1_groups, 'aft')
    bow_deck_ids = v1_deck_region_ids(v1_parts, v1_groups, 'bow')
    shaft_ids = v1_main_shaft_ids(v1_parts, v1_groups)
    if (len(bow_ids), len(aft_ids), len(anchor_recess_ids), len(aft_deck_ids),
            len(bow_deck_ids), len(shaft_ids)) != (217, 226, 218, 98, 73, 6):
        raise ValueError((len(bow_ids), len(aft_ids), len(anchor_recess_ids),
                          len(aft_deck_ids), len(bow_deck_ids), len(shaft_ids)))

    remove_ids = set(freeform_ids)
    for instance_id in base_groups.get('Bow Hull', []):
        remove_ids.add(instance_id)
    for instance_id in base_groups.get('Stern Hull', []):
        if instance_id in freeform_ids:
            continue
        low, _ = world_bounds(base_parts[instance_id])
        if low[2] < JOIN_STERN_Z - 1e-5:
            remove_ids.add(instance_id)
    for instance_id in base_groups.get('Deck', []):
        low, high = world_bounds(base_parts[instance_id])
        if low[2] < JOIN_STERN_Z - 1e-5 or high[2] > 56.7 + 1e-5:
            remove_ids.add(instance_id)

    V3.remove_parts(ship, remove_ids)
    next_id = max(base_parts) + 1
    additions = {}
    for group_name, source_ids in (
            ('Bow Hull', bow_ids),
            ('Stern Hull', aft_ids),
            ('Anchor Recesses', anchor_recess_ids)):
        next_id, mapping = add_copied_parts(ship, v1_parts, source_ids, group_name, next_id)
        additions[group_name] = mapping

    for region_name, source_ids in (('Aft Deck', aft_deck_ids), ('Bow Deck', bow_deck_ids)):
        next_id, mapping = add_copied_parts(ship, v1_parts, source_ids, 'Deck', next_id)
        additions[region_name] = mapping

    shaft_source_ids = sorted(shaft_ids, key=lambda i: (world_bounds(v1_parts[i])[0][0], i))
    next_id, shaft_mapping = add_copied_parts(
        ship, v1_parts, shaft_source_ids, 'Shafts and Rudder', next_id, ignore_physics=True)
    additions['Main Propeller Shafts'] = shaft_mapping

    anchors = base_groups.get('Bow Anchors', [])
    if len(anchors) != 4 or {base_parts[i].get('id') for i in anchors} != {'893', '894'}:
        raise ValueError(f'Unexpected native anchor assembly: {anchors}')

    ship.set('description',
             'Grozovoi V4 | V1 701 bow and stern rebuild, V1 anchor recesses, native 0 shafts')
    ship.set('alwaysgeneratenewthumbnail', 'True')
    ET.indent(root, space='  ')
    ET.ElementTree(root).write(MODEL, encoding='utf-8', xml_declaration=True)

    report = {
        'input_v3': str(BASE),
        'input_v3_sha256': digest(BASE),
        'reference_v1': str(V1),
        'reference_v1_sha256': digest(V1),
        'source_obj': str(OBJ),
        'source_obj_sha256': digest(OBJ),
        'source_transform': 'OBJ uniformly scaled by 15, same origin, +Z forward',
        'removed_instance_ids': sorted(remove_ids),
        'removed_1669_ids': freeform_ids,
        'added_from_v1': additions,
        'aft_stern_join_z': JOIN_STERN_Z,
        'anchor_ids': anchors,
        'anchor_types': {str(i): base_parts[i].get('id') for i in anchors},
        'part_count': len(ship.findall('part')),
        'output_sha256': digest(MODEL),
    }
    BUILD.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    build()
