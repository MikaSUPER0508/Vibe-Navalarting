from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

from tune import D, GAME, MOD, SOURCE, hyd, load, native, np, read_spec, report

CATALOG = Path.home() / 'Desktop' / '零件数据集.zip'
CACHE = D / 'SpeedPrefabs.json'
ENGINE_CACHE = D / 'SpeedReplacement.json'
OLD_ENGINES = (1753, 651)
NEW_ENGINE_ID = '1364'


def part_inputs():
    assembly_hash = hashlib.sha256((GAME / 'Managed/Assembly-CSharp.dll').read_bytes()).hexdigest()
    if CACHE.exists():
        data = json.loads(CACHE.read_text('utf-8'))
        if data['assembly_sha256'] == assembly_hash:
            return data['stock']
    sys.path.insert(0, str(D.parent / 'alaska_v3'))
    from prefab import UnityPy, vec
    with ZipFile(CATALOG) as archive:
        records = json.loads(archive.read('NavalArt_Vanilla_Parts/data/navalart_parts.json'))['parts']
    engine_ids = {str(q['id']) for q in records if 'Part_Engine' in (q.get('components') or [])}
    _, _, parts = load(SOURCE)
    needed = {p.get('id') for p in parts.values()} | engine_ids | {'1605'}
    env = UnityPy.load(str(GAME / 'globalgamemanagers'), str(GAME / 'resources.assets'))
    stock = dict(next(o.read().m_Container for o in env.objects if o.type.name == 'ResourceManager'))
    result = {}
    for code in sorted(needed):
        if code == '940001':
            mod = UnityPy.load(str(MOD))
            go = next(p.read() for k, p in mod.container.items() if k.endswith('/940001.prefab'))
        else:
            entry = stock.get(f'parts/{code}')
            if entry is None:
                continue
            go = entry.read()
        components = [p.component.deref() for p in go.m_Component if p.component]
        scripts = {p.read(check_read=False).m_Script.read().m_ClassName: p
                   for p in components if p.type.name == 'MonoBehaviour'}
        box = next((p.read() for p in components if p.type.name == 'BoxCollider'), None)
        result[code] = dict(box_size=vec(box.m_Size).tolist() if box else None,
                            scripts=sorted(scripts),
                            engine_hp=(struct.unpack_from('<f', scripts['Part_Engine'].get_raw_data(), 64)[0]
                                       if 'Part_Engine' in scripts else None))
    CACHE.write_text(json.dumps(dict(assembly_sha256=assembly_hash, stock=result), indent=2), 'utf-8')
    return result


def local_box(part, stock):
    code = part.get('id')
    if code == '701':
        vertices = part.find('vertexData')
        coords = np.array([[float(vertices.get(v + axis)) for axis in 'xyz'] for v in native.PRE])
        return np.ptp(coords, axis=0)
    if code == '0':
        d = part.find('data')
        value = lambda key: float(d.get(key, 0))
        width = max(value('frontWidth') + max(0, value('frontSpread')),
                    value('backWidth') + max(0, value('backSpread')))
        return np.array((width, value('height'), value('length')))
    info = stock.get(code)
    if info and info['box_size'] is not None:
        return np.array(info['box_size'])
    return None


def effective_power(engine_powers, mass):
    levels = sorted(engine_powers)
    return ((mass / 1000) ** .3 + max(levels, default=0)
            + sum(value ** max(.1, 1 - .05 * index)
                  for index, value in enumerate(levels) if index > 0))


def engine_replacement_input():
    assembly_hash = hashlib.sha256((GAME / 'Managed/Assembly-CSharp.dll').read_bytes()).hexdigest()
    if ENGINE_CACHE.exists():
        data = json.loads(ENGINE_CACHE.read_text('utf-8'))
        if data['assembly_sha256'] == assembly_hash:
            return data
    sys.path.insert(0, str(D.parent / 'alaska_v3'))
    from prefab import UnityPy, MeshHandler, mat, vec
    env = UnityPy.load(str(GAME / 'globalgamemanagers'), str(GAME / 'resources.assets'))
    stock = dict(next(o.read().m_Container for o in env.objects if o.type.name == 'ResourceManager'))
    prefab = stock[f'parts/{NEW_ENGINE_ID}'].read()
    components = [p.component.deref() for p in prefab.m_Component if p.component]
    attr = next(p for p in components if p.type.name == 'MonoBehaviour' and
                p.read(check_read=False).m_Script.read().m_ClassName == 'PartAttribute')
    raw = attr.get_raw_data()
    offset = 40
    for _ in range(2):
        size = struct.unpack_from('<I', raw, offset)[0]
        offset = (offset + 4 + size + 3) & ~3
    _, _, rho, volume, weight, _, _, category, _, _, _, armor = struct.unpack_from('<ii4f6i', raw, offset)
    result = dict(assembly_sha256=assembly_hash, id=NEW_ENGINE_ID,
                  mass_prefab=dict(density=rho, volume=volume, weight=weight, part_class=category, armor=armor))
    meshes = []

    def collect(go, rotation, position, root=False):
        if not go.m_IsActive:
            return
        components = [p.component.deref() for p in go.m_Component if p.component]
        transform = next(p.read() for p in components if p.type.name == 'Transform')
        if not root:
            position = position + rotation @ vec(transform.m_LocalPosition)
            rotation = rotation @ mat(transform.m_LocalRotation) @ np.diag(vec(transform.m_LocalScale))
        if any(p.type.name == 'MeshRenderer' and p.read().m_Enabled for p in components):
            for item in components:
                if item.type.name != 'MeshFilter' or not (mesh := item.read().m_Mesh):
                    continue
                handler = MeshHandler(mesh.read())
                handler.process()
                meshes.append(np.asarray(handler.m_Vertices) @ rotation.T + position)
        for child in transform.m_Children:
            collect(child.read().m_GameObject.read(), rotation, position)

    collect(prefab, np.eye(3), np.zeros(3), True)
    points = np.concatenate(meshes)
    boxes = [p.read() for p in components if p.type.name == 'BoxCollider']
    for box in boxes:
        center = vec(box.m_Center)
        half = vec(box.m_Size) * .5
        points = np.vstack((points, center-half, center+half))
    result['local_envelope'] = [points.min(0).tolist(), points.max(0).tolist()]
    ENGINE_CACHE.write_text(json.dumps(result, indent=2), 'utf-8')
    return result


def fit_engine(ship, parts, spec):
    """Exchange two hidden, overlapping engines for a single stock 65k engine."""
    src, redundant = (parts[i] for i in OLD_ENGINES)
    assert src.get('id') == redundant.get('id') == '281'
    p = deepcopy(src)
    data = engine_replacement_input()
    spec[NEW_ENGINE_ID] = data['mass_prefab']
    old_mass, old_volume = np.array([hyd.stats(q, spec) for q in (src, redundant)]).sum(axis=0)
    p.set('id', NEW_ENGINE_ID)
    p.find('engine').set('generateSmoke', 'False')
    bounds = np.asarray(data['local_envelope'])
    # Keep the original above-waterline pivot. Volume parity minimizes the
    # trim change, while the narrowed x/z footprint gives clearance in the hull.
    scale_x, scale_y = .85, .39
    scale = np.array([scale_x, scale_y, float(old_volume) / (spec[NEW_ENGINE_ID]['volume'] * scale_x * scale_y)])
    width_span = (bounds[1] - bounds[0]) * scale
    for tag, values in [('position', hyd.xml_xyz(src.find('position'))), ('scale', scale), ('rotation', [0, 0, 0])]:
        for axis, value in zip('xyz', values):
            p.find(tag).set(axis, native.fmt(value, 10))
    position = hyd.xml_xyz(p.find('position'))
    world = bounds * scale + position
    z_min, z_max = world[:, 2]
    x_min, x_max = world[:, 0]
    y_min, y_max = world[:, 1]
    # A full-envelope check against the modeled outer skin. At these stations
    # the planned engine volume is well away from the stern and bow openings.
    groups = {g.get('name'): list(map(int, g.get('ids').split(','))) for g in ship.iter('group')}
    skin = []
    for label in ('Underwater hull', 'Waterline lower', 'Waterline', 'Topsides', 'Main deck', 'Raised deck'):
        for i in groups.get(label, []):
            mesh = native.mesh(parts[i])
            if mesh is None:
                continue
            v, f = mesh
            if v[:, 2].min() <= z_max and v[:, 2].max() >= z_min and v[:, 1].max() >= y_min - .2:
                skin.extend(v[f])
    triangles = np.asarray(skin)
    end = max(abs(x_min), abs(x_max))
    lateral_minimum = np.inf
    deck_minimum = np.inf
    for z in np.linspace(z_min, z_max, 15):
        for y in np.linspace(y_min, y_max, 13):
            hits = native.ray_hits(np.array([-40.,y,z]), np.array([1.,0.,0.]), triangles)
            if len(hits) < 2:
                raise ValueError(f'No closed skin at replacement engine Y={y:.4f} Z={z:.4f}')
            lateral_minimum = min(lateral_minimum, min(hits[-1]-40.,40.-hits[0])-end)
        for x in np.linspace(x_min, x_max, 9):
            hits = native.ray_hits(np.array([x, y_max, z]), np.array([0.,1.,0.]), triangles)
            if not len(hits):
                raise ValueError(f'No deck above replacement engine X={x:.4f} Z={z:.4f}')
            deck_minimum = min(deck_minimum, hits[-1])
    assert lateral_minimum > .05 and deck_minimum > .05, (lateral_minimum, deck_minimum, world)
    new_mass, new_volume = hyd.stats(p, spec)
    for element_index, element in enumerate(ship):
        if element is src:
            ship[element_index] = p
            break
    parts[OLD_ENGINES[0]] = p
    ship.remove(redundant)
    del parts[OLD_ENGINES[1]]
    for g in ship.iter('group'):
        ids = g.get('ids').split(',')
        old_id = str(OLD_ENGINES[1])
        if old_id in ids:
            assert g.get('primary') != old_id
            g.set('ids', ','.join(i for i in ids if i != old_id))
    return dict(replaced_instance=OLD_ENGINES[0], removed_instance=OLD_ENGINES[1],
                rated_engine_hp=65000., new_stock_id=NEW_ENGINE_ID,
                mass_change_t=float(new_mass-old_mass), accounted_volume_change_m3=float(new_volume-old_volume),
                envelope_m=world.tolist(), sample_min_lateral_shell_clearance_m=float(lateral_minimum),
                sample_min_deck_cover_m=float(deck_minimum), envelope_span_m=width_span.tolist())


def calm_hud_speed(parts, hydro, stock=None):
    """Estimate steady speed from the given final-save parts and hydro report."""
    stock = part_inputs() if stock is None else stock
    mass = hydro['mass_t']
    volume = hydro['total_accounted_volume_m3']
    waterline = hydro['static_waterline_y_m']
    lows, highs, sources = [np.zeros(3)], [np.zeros(3)], [None]
    displacement_y = [0]
    engines = []
    props = []
    for instance, part in parts.items():
        code = part.get('id')
        info = stock.get(code, {})
        if 'Part_ReferenceImage' in info.get('scripts', []):
            continue
        position = hyd.xml_xyz(part.find('position'))
        rotation = native.rotation(part.find('rotation'))
        scale = hyd.xml_xyz(part.find('scale'))
        box = local_box(part, stock)
        hp = info.get('engine_hp')
        if hp is not None:
            engines.append(dict(instance=instance, part_id=int(code), rated_hp=hp))
        if box is not None:
            vector = rotation @ (scale * box)
            # CalculateShipData encapsulates a BoxCollider-size vector at the
            # part pivot, including the Unity Bounds behavior for signed axes.
            lows.append(position - abs(vector) * .5)
            highs.append(position + abs(vector) * .5)
            sources.append(instance)
            displacement_y.extend((position[1] - abs(vector[1]) * .5,
                                   position[1] + abs(vector[1]) * .5))
        if 'Part_Propeller' in info.get('scripts', []):
            assert box is not None
            radius = max(vector) * .5
            depth = waterline - position[1]
            immersion = 1. if depth >= radius else .01 if depth <= -radius else .01 + .99 * (depth + radius) / (2 * radius)
            forward = rotation[2, 2]
            efficiency = immersion * forward * (.5 + .5 * forward ** 2) if immersion > .05 else 0.
            props.append(dict(instance=instance, part_id=int(code), radius_m=float(radius), shaft_depth_m=float(depth),
                              clearance_below_water_m=float(depth - radius), forward_cosine=float(forward),
                              efficiency=float(efficiency)))
    dims = np.max(highs, axis=0) - np.min(lows, axis=0)
    beam, height, length = map(float, dims)
    bounds_instances = dict(min=[sources[j] for j in np.argmin(lows, axis=0)],
                            max=[sources[j] for j in np.argmax(highs, axis=0)])
    drag = float(np.clip((height * beam) ** .06 - .74, .01, 2.))
    ratio = mass / volume
    immersion = float(np.clip((waterline - min(displacement_y)) / height, 0, 1))
    hp = effective_power([r['rated_hp'] for r in engines], mass)
    eta = sum(p['efficiency'] for p in props) / len(props) if props else 0.
    onset = 2.43 * np.sqrt(length)

    def required(speed):
        wet_drag = drag * ratio * (mass * speed + 4 * speed ** 2)
        wave_drag = mass * immersion * max(0, speed - onset) ** 2
        return (wet_drag + wave_drag) * max(speed, 1.) / 109.5

    def terminal(fraction):
        target = hp * eta * fraction
        a, b = 0., 300.
        for _ in range(45):
            m = (a + b) * .5
            if required(m) < target:
                a = m
            else:
                b = m
        return (a + b) * .5

    return dict(estimated_full_speed_hud_knots=terminal(1.), estimated_half_speed_hud_knots=terminal(.5),
                meets_33_to_35=33 <= terminal(1.) <= 35,
                target_engine_hp={str(speed): float(required(speed) / eta) if eta > 0 else None
                                  for speed in (33, 34, 35)},
                engine_effective_hp=hp, engines=engines, propellers=props, overall_dimensions_m=dict(
                    length=length, beam=beam, height=height), bounds_instances=bounds_instances,
                drag_coefficient=drag, wet_ratio=ratio, wave_resistance_onset_hud_knots=float(onset),
                conditions='calm water, straight ahead, healthy engines and propellers, no sea-trial measurement')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('input', type=Path)
    parser.add_argument('--mass', type=float)
    parser.add_argument('--volume', type=float)
    parser.add_argument('--waterline', type=float)
    args = parser.parse_args()
    _, _, parts = load(args.input)
    spec = read_spec()
    if 'parts' in spec:
        spec = spec['parts']
    hydro = report(parts, spec)
    for key, value in (('mass_t', args.mass), ('total_accounted_volume_m3', args.volume),
                       ('static_waterline_y_m', args.waterline)):
        if value is not None:
            hydro[key] = value
    out = calm_hud_speed(parts, hydro)
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
