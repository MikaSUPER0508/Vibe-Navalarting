from collections import Counter
from pathlib import Path
from shutil import copy2
import math
import os
import sys
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / 'Grozovoi_V34'))
from build_v34 import ET, LIVE, N, R, S, forward, json, np
from check_v33 import SPEC, paint_ids
from hydro_v32 import F, curve, report, stats, vector
from tune_v32 import displacement_at, new_pivot

SOURCE = LIVE.with_name('Grozovoi_V34.na')
SNAPSHOT = D / 'input_live_V34.na'
OUT = D / 'Grozovoi_V35.na'
TARGET = 3600.0
HULL_GROUPS = ('Hull Midbody', 'Stern Hull', 'Bow Hull')
SHIP_CONFIG_NON_MODULE_HP = 0.2  # NavalArt Steam Build 26890371, configs/shipconfig.
SPEC['35418'] = {'box': [2.0, 2.0999999046325684, 2.0], 'proxy': {'density': 0.5}}


def armor(part):
    return int(part.find('armor').get('value'))


def set_armor(part, value):
    part.find('armor').set('value', str(value))


def shift_hull(parts, hull):
    levels = np.array([F(part.find('position').get('y')) for part in parts.values()])
    volumes = np.array([stats(part)[1] for part in parts.values()])
    moving = np.array([i in hull for i in parts])

    def at_paint(offset):
        return displacement_at((levels + moving * offset).astype(F), volumes)

    low, high = -.25, 0.0
    assert at_paint(low) > TARGET > at_paint(high)
    for _ in range(40):
        middle = (low + high) / 2
        if at_paint(middle) > TARGET:
            low = middle
        else:
            high = middle
    offset = min((low, high), key=lambda value: abs(at_paint(value) - TARGET))
    for i in hull:
        new_pivot(parts[i], offset)
    return offset


def reinforce(parts, hull):
    z_center = mass_center(parts)[2]
    for i in hull:
        assert armor(parts[i]) in (27, 28)
        set_armor(parts[i], 35)

    positions = {i: j for j, i in enumerate(parts)}
    old_mass = np.array([stats(part)[0] for part in parts.values()], dtype=F)
    masses = old_mass.copy()
    trim = []
    for i in hull:
        part = parts[i]
        vertices, _ = N.mesh(part)
        if abs(vector(part, 'position')[0]) > .0005 or abs(vertices[:, 0].max() + vertices[:, 0].min()) > .001:
            continue
        set_armor(part, 34)
        light_mass = stats(part)[0]
        set_armor(part, 35)
        distance = abs(vector(part, 'position')[2] - z_center)
        trim.append((distance, i, positions[i], light_mass))

    # Retain 35 mm throughout the shell except for the centerline pieces used for mass trim.
    remaining = float(np.cumsum(masses, dtype=F)[-1]) - TARGET
    assert remaining > 0
    for _, i, j, light_mass in sorted(trim):
        reduction = float(old_mass[j] - light_mass)
        if 0 < reduction <= remaining:
            remaining -= reduction
            masses[j] = light_mass
            set_armor(parts[i], 34)

    best_error = abs(float(np.cumsum(masses, dtype=F)[-1]) - TARGET)
    best = None
    for _, i, j, light_mass in trim:
        current = masses[j]
        alternative = light_mass if armor(parts[i]) == 35 else old_mass[j]
        if abs(float(alternative - current)) > .03:
            continue
        masses[j] = alternative
        error = abs(float(np.cumsum(masses, dtype=F)[-1]) - TARGET)
        masses[j] = current
        if error < best_error:
            best_error = error
            best = i
    if best is not None:
        set_armor(parts[best], 69 - armor(parts[best]))
    assert abs(float(curve(parts)[0]) - TARGET) <= .005


def mass_center(parts):
    return np.average([vector(part, 'position') for part in parts.values()],
                      axis=0, weights=[stats(part)[0] for part in parts.values()])


def shell_hp(parts, hull):
    return math.fsum(SHIP_CONFIG_NON_MODULE_HP * float(stats(parts[i])[1]) * armor(parts[i]) ** .3
                     for i in hull)


def verify(hull, offset):
    root_before = ET.parse(SNAPSHOT).getroot()
    root_after = ET.parse(OUT).getroot()
    ship_before, base, groups_before = R.read(SNAPSHOT)
    ship, parts, groups_after = R.read(OUT)
    assert groups_before == groups_after
    assert tuple(base) == tuple(parts)
    assert ET.tostring(ship_before.find('partGroups')) == ET.tostring(ship.find('partGroups'))
    assert {k: v for k, v in ship.attrib.items() if k != 'description'} == {
        k: v for k, v in ship_before.attrib.items() if k != 'description'}
    for old, new in zip((p for p in ship_before if p.tag != 'part'), (p for p in ship if p.tag != 'part'), strict=True):
        assert ET.tostring(old) == ET.tostring(new)
    for old, new in zip((p for p in root_before if p.tag != 'ship'), (p for p in root_after if p.tag != 'ship'), strict=True):
        assert ET.tostring(old) == ET.tostring(new)

    max_motion = 0.0
    waterline_count = 0
    for i, part in parts.items():
        old = base[i]
        if i not in hull:
            assert ET.tostring(old) == ET.tostring(part), i
            continue
        assert part.attrib == old.attrib and part.get('ignorePhysics') is None
        compare_nodes = {'position', 'vertexData', 'armor'}
        for node in part:
            if node.tag not in compare_nodes:
                assert ET.tostring(node) == ET.tostring(old.find(node.tag)), i
        assert abs(float(part.find('position').get('y')) - float(old.find('position').get('y')) - offset) <= 1e-7
        old_v, old_faces = N.mesh(old)
        new_v, faces = N.mesh(part)
        assert np.array_equal(old_faces, faces)
        max_motion = max(max_motion, float(np.linalg.norm(new_v - old_v, axis=1).max()))
        if part.find('color').get('hex') == 'ADABA8' and abs(new_v[:, 1].min() - .125) < .001:
            waterline_count += 1
    assert max_motion < 1e-6 and waterline_count >= 78

    hulls = [part for part in parts.values() if part.get('id') == '701']
    assert all(forward(N.mesh(part)[0]) for part in hulls)
    painted = paint_ids() & set(parts)
    assert all(parts[i].get('ignorePhysics') == 'true' for i in painted)
    before, after = report(base), report(parts)
    assert abs(after['mass_t'] - TARGET) <= .005 and abs(after['waterline_difference_m']) < .00025
    hp_before, hp_after = shell_hp(base, hull), shell_hp(parts, hull)
    assert hp_after > hp_before
    return {'input_sha256': S.digest(SNAPSHOT), 'sha256': S.digest(OUT),
            'part_count': len(parts), 'rebalanced_701_count': len(hull), 'armor_part_ids': sorted(hull),
            'shell_armor_mm_counts': dict(sorted(Counter(armor(parts[i]) for i in hull).items())),
            'physics_before': before, 'physics_after': after,
            'shell_hp_before': hp_before, 'shell_hp_after': hp_after, 'ship_hp_increase': hp_after - hp_before,
            'mass_center_before_m': mass_center(base).tolist(), 'mass_center_after_m': mass_center(parts).tolist(),
            'hull_pivot_y_shift_m': offset, 'max_world_vertex_drift_m': max_motion,
            'waterline_stripe_sections': waterline_count, 'verified_701_forward': len(hulls),
            'paint_physics_verified': len(painted), 'game_load_checked': False}


def write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def build():
    if not SNAPSHOT.exists():
        copy2(SOURCE, SNAPSHOT)
    assert S.digest(SOURCE) == S.digest(SNAPSHOT)
    root = ET.parse(SNAPSHOT).getroot()
    ship = root.find('ship')
    parts = {int(node.get('instanceId')): node for node in ship.findall('part')}
    groups = S.group_ids(ship)
    hull = {i for name in HULL_GROUPS for i in groups[name]
            if parts[i].get('id') == '701' and parts[i].get('ignorePhysics') is None}
    assert hull
    offset = shift_hull(parts, hull)
    reinforce(parts, hull)
    if ship.get('description') == 'Grozovoi V34 | Cylindrical bridge column':
        ship.set('description', 'Grozovoi V35 | 3600 t hull rebalance')
    ET.ElementTree(root).write(OUT, encoding='utf-8', xml_declaration=True)
    data = verify(hull, offset)
    write_json(D / 'Verification.json', data)
    print({k: v for k, v in data.items() if k != 'armor_part_ids'}, flush=True)
    return data


def deliver(data):
    target = SOURCE.with_name(OUT.name)
    assert S.digest(SOURCE) == data['input_sha256'] and S.digest(OUT) == data['sha256']
    if not target.exists():
        with NamedTemporaryFile(dir=target.parent, prefix='.Grozovoi_V35_', suffix='.tmp', delete=False) as f:
            temporary = Path(f.name)
            f.write(OUT.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        try:
            assert S.digest(SOURCE) == data['input_sha256'] and S.digest(temporary) == data['sha256']
            temporary.rename(target)
        finally:
            temporary.unlink(missing_ok=True)
    assert OUT.read_bytes() == target.read_bytes()

    installation = D / 'Installation.json'
    write_json(installation, {'target': str(target), 'sha256': data['sha256'], 'input': str(SOURCE),
                              'input_sha256': data['input_sha256'], 'game_load_checked': False})
    files = [OUT, SNAPSHOT, D / 'Verification.json', installation, Path(__file__).resolve()]
    manifest = D / 'Manifest.json'
    checksums = {path.name: S.digest(path) for path in files}
    write_json(manifest, {'model': OUT.name, 'parts': data['part_count'], 'files_sha256': checksums})
    archive = D / 'Grozovoi_V35_Delivery.zip'
    with ZipFile(archive, 'w', compression=ZIP_DEFLATED, compresslevel=8) as output:
        for path in (*files, manifest):
            output.write(path, path.name)
    with ZipFile(archive) as result:
        assert result.testzip() is None
        assert set(result.namelist()) == set(checksums) | {manifest.name}
        assert all(result.read(path.name) == path.read_bytes() for path in (*files, manifest))
    print(target, data['sha256'], S.digest(archive), flush=True)


if __name__ == '__main__':
    verification = build()
    if sys.argv[1:] == ['--install']:
        deliver(verification)
