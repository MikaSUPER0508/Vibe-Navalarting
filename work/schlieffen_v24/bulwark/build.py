from pathlib import Path
import copy, hashlib, json, math
import xml.etree.ElementTree as ET
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys_path = Path.home() / '.codex' / 'skills' / 'navalart-native-shipwright' / 'scripts'
import sys
sys.path.insert(0, str(sys_path))
import native_geometry as ng

SOURCE = ROOT / 'work' / 'schlieffen_v24' / 'upper' / 'upper.na'
OUTPUT = HERE / 'branch.na'
TARGET = list(range(62015, 62061))
TARGET_THICKNESS = 0.020


def parse(path):
    tree = ET.parse(path)
    ship = tree.find('ship')
    parts = {int(p.get('instanceId')): p for p in ship.findall('part')}
    return tree, ship, parts


def write_world_vertices(part, world):
    # The changed parts are untranslated and unrotated 701s. Keep the native
    # local transform and rewrite the actual eight world vertices in place.
    pos = np.array([float(part.find('position').get(k, 0)) for k in 'xyz'])
    scale = np.array([float(part.find('scale').get(k, 1)) for k in 'xyz'])
    rot = part.find('rotation')
    if any(abs(float(rot.get(k, 0))) > 1e-9 for k in 'xyz') or not np.allclose(scale, 1):
        raise ValueError(f'Unexpected transform on {part.get("instanceId")}')
    local = np.asarray(world) - pos
    d = part.find('vertexData')
    for j, prefix in enumerate(('a','b','c','d','i','ii','iii','iv')):
        for k, value in zip('xyz', local[j]):
            d.set(prefix + k, ng.fmt(value, 7))


def pair_layer(q):
    # Four points are two short thickness edges at the ends of a wall strip.
    dist = np.linalg.norm(q[:, None, :] - q[None, :, :], axis=2)
    dist[np.diag_indices(4)] = np.inf
    pairs = []
    remaining = set(range(4))
    while remaining:
        i = min(remaining, key=lambda a: min(dist[a, b] for b in remaining if b != a))
        j = min((b for b in remaining if b != i), key=lambda b: dist[i, b])
        pairs.append((i, j))
        remaining -= {i, j}
    if len(pairs) != 2 or max(dist[a, b] for a, b in pairs) > 0.20:
        raise ValueError(f'Cannot identify wall thickness pairs: {q.tolist()}')
    return pairs


def shrink_wall(part):
    world, _ = ng.mesh(part)
    original = world.copy()
    layer_measurements = []
    center = np.array([0.0, 25.0])
    for y in sorted(set(np.round(world[:, 1], 7))):
        ids = np.flatnonzero(np.isclose(world[:, 1], y, atol=1e-6))
        if len(ids) != 4:
            raise ValueError((part.get('instanceId'), 'layer', y, len(ids)))
        q = world[ids][:, [0, 2]]
        pairs = pair_layer(q)
        layer_thicknesses = []
        for ia, ib in pairs:
            a, b = ids[ia], ids[ib]
            pa, pb = world[a, [0, 2]], world[b, [0, 2]]
            # The outward point is farther from the centre of the closed
            # platform. Preserve that outer edge and move only its inner pair.
            if np.linalg.norm(pa - center) >= np.linalg.norm(pb - center):
                outer, inner = a, b
            else:
                outer, inner = b, a
            po = world[outer, [0, 2]]
            pi = world[inner, [0, 2]]
            delta = pi - po
            old_thickness = float(np.linalg.norm(delta))
            if old_thickness < TARGET_THICKNESS * 1.01:
                layer_thicknesses.append(old_thickness)
                continue
            world[inner, [0, 2]] = po + delta * (TARGET_THICKNESS / old_thickness)
            layer_thicknesses.append(float(np.linalg.norm(world[inner, [0, 2]] - po)))
        layer_measurements.extend(layer_thicknesses)
    write_world_vertices(part, world)
    after, faces = ng.mesh(part)
    if ng.volume(after, faces) <= 1e-10:
        raise ValueError((part.get('instanceId'), 'nonpositive volume'))
    # Report outer-surface motion separately from inward movement.
    outer_motion = 0.0
    for y in sorted(set(np.round(original[:, 1], 7))):
        ids = np.flatnonzero(np.isclose(original[:, 1], y, atol=1e-6))
        for ia, ib in pair_layer(original[ids][:, [0, 2]]):
            a, b = ids[ia], ids[ib]
            pa, pb = original[a, [0, 2]], original[b, [0, 2]]
            outer = a if np.linalg.norm(pa - center) >= np.linalg.norm(pb - center) else b
            outer_motion = max(outer_motion, float(np.linalg.norm(after[outer] - original[outer])))
    return original, after, outer_motion, layer_measurements


def main():
    tree, ship, parts = parse(SOURCE)
    before = {i: copy.deepcopy(parts[i]) for i in TARGET}
    records = []
    for i in TARGET:
        if i not in parts or parts[i].get('id') != '701':
            raise ValueError(f'Missing target 701 {i}')
        old, new, outer_motion, measured = shrink_wall(parts[i])
        records.append({
            'instanceId': i,
            'old_thickness_m': round(float(np.median([
                np.linalg.norm(old[a,[0,2]] - old[b,[0,2]])
                for y in sorted(set(np.round(old[:,1],7)))
                for a,b in pair_layer(old[np.flatnonzero(np.isclose(old[:,1],y,atol=1e-6))][:,[0,2]])
            ])), 7),
            'new_thickness_m': TARGET_THICKNESS,
            'outer_skin_max_shift_m': outer_motion,
            'max_vertex_shift_m': float(np.max(np.linalg.norm(new - old, axis=1))),
            'measured_thickness_range_m': [min(measured), max(measured)],
            'volume_before_m3': float(ng.volume(old, ng.F)),
            'volume_after_m3': float(ng.volume(new, ng.F)),
        })
    ET.indent(tree, space='  ')
    tree.write(OUTPUT, encoding='utf-8', xml_declaration=True)
    report = {
        'source': str(SOURCE),
        'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'branch_sha256': hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
        'target_role': '顶部平台闭合围板',
        'target_ids': TARGET,
        'target_count': len(TARGET),
        'target_thickness_m': TARGET_THICKNESS,
        'records': records,
        'max_outer_skin_shift_m': max(r['outer_skin_max_shift_m'] for r in records),
        'max_vertex_shift_m': max(r['max_vertex_shift_m'] for r in records),
        'measured_thickness_range_m': [
            min(r['measured_thickness_range_m'][0] for r in records),
            max(r['measured_thickness_range_m'][1] for r in records),
        ],
        'min_volume_after_m3': min(r['volume_after_m3'] for r in records),
        'note': 'Only the newly constructed top-platform closure bulwarks are changed. Decks, cabin walls, structural tower faces, and railings are excluded.'
    }
    (HERE / 'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k != 'records'}, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
