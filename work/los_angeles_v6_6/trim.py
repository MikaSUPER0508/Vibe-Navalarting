from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import os
import sys
import xml.etree.ElementTree as ET

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HISTORY_ROOT = Path.home() / 'Documents/Codex/2026-11-28/new-chat-2'
os.chdir(HISTORY_ROOT)
sys.path.insert(0, str(ROOT / 'work/los_angeles_v6_4'))
from inspect_reference import F, HULL_GROUPS, as_ids, check_envelope, groups, map_parts, mesh, scene, world_rotation, write_xyz, xyz
from tune import STOCK, displacement_curve, game_values as stock_values


SAVES = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
LIVE = SAVES / 'USS SSN-688 Los Angeles.na'
BASE = HERE / 'input_game_verified.na'
NAME = 'USS SSN-688 Los Angeles V6.6.na'
CANDIDATE = HERE / NAME
TARGET_MASS = 6900.
HOVER = 18.2
SCALE = .5
TANK_OFFSETS = (-30., -10., 10., 30.)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def values(parts):
    p, v, m = stock_values(parts)
    for i, part in enumerate(parts.values()):
        counter = part.find('counterweight')
        if counter is not None:
            m[i] = v[i] * float(counter.get('density'))
    return p, v, m


def curve(pos, vol):
    return displacement_curve(pos[vol > 0], vol[vol > 0])


def waterline(parts):
    pos, vol, mass = values(parts)
    h, v = curve(pos, vol)
    return float(np.interp(mass.sum(), v, h))


def armor_parts(parts):
    mark_file = ROOT / 'outputs/Los_Angeles_I_V6_5/verification.json'
    marks = json.loads(mark_file.read_text(encoding='utf-8'))['marks']
    mark_ids = {i for mark in marks for i in mark['pieces']}
    assert mark_ids <= set(parts)
    assert all(parts[i].get('ignorePhysics') == 'true' for i in mark_ids)
    return {i for i, p in parts.items() if p.get('id') == '701' and i not in mark_ids}, mark_ids


def counterweight(ident, center, vol, mass, armor):
    p = ET.Element('part', id='1629', instanceId=str(ident), ignorePhysics='true')
    ET.SubElement(p, 'counterweight', density=format(mass / vol, '.12g'))
    dims = np.array([1.35, .70, vol / (1.35 * .70)])
    for tag, vec in [('position', center), ('rotation', [0., 0., 0.]), ('scale', dims / 3)]:
        ET.SubElement(p, tag)
        write_xyz(p, tag, vec)
    ET.SubElement(p, 'color', hex='4A4B45', gloss='0')
    ET.SubElement(p, 'armor', value=str(armor))
    return p, dims


def set_controls(ship, parts, structural, outer_hull):
    tanks = [i for i, p in parts.items() if p.get('id') == '101']
    assert len(tanks) == 2
    next_id = max(parts) + 1
    non_tank = {i: p for i, p in parts.items() if i not in tanks}
    p, v, m = values(non_tank)
    hull_mask = np.isin(list(non_tank), sorted(structural))
    dry_tank_mass = 432 * SCALE ** 3 * len(TANK_OFFSETS) * .25
    reference_armor = int((TARGET_MASS - m[~hull_mask].sum() - dry_tank_mass) / (v[hull_mask].sum() * .008))
    cv = 3.0
    # Use a single ordinary adjustable counterweight to resolve the fractional armor step and two horizontal moments.
    for armor in range(reference_armor, reference_armor - 4, -1):
        m[hull_mask] = v[hull_mask] * armor * .008
        cw_mass = TARGET_MASS - m.sum() - dry_tank_mass
        m0 = m.sum() + cw_mass
        v0 = v.sum() + cv
        vw = v @ p
        mw = m @ p
        xy = (mw - vw * m0 / v0) / (cv * m0 / v0 - cw_mass)
        center = [xy[0], -2.9, xy[2]]
        if abs(center[0]) < 2.0 and abs(center[2]) < 37.0 and 0 < cw_mass / cv <= 80:
            break
    else:
        raise ValueError('Could not position a single trim weight inside the main hull')
    adjust, dims = counterweight(next_id, center, cv, cw_mass, armor)
    for i in structural:
        parts[i].find('armor').set('value', str(armor))
    for number in range(1, 3):
        ident = next_id + number
        new = deepcopy(parts[tanks[0]])
        new.set('instanceId', str(ident))
        parts[ident] = new
        tanks.append(ident)
    parts[next_id] = adjust
    for item in (adjust, *[parts[i] for i in tanks[-2:]]):
        ship.insert(list(ship).index(ship.find('partGroups')), item)
    cb = (vw + cv * np.array(center)) / v0
    clearances = {}
    for i, delta in zip(tanks, TANK_OFFSETS):
        tank = parts[i]
        write_xyz(tank, 'position', [cb[0], -.85, cb[2] + delta])
        write_xyz(tank, 'scale', [SCALE] * 3)
        clearances[i] = check_envelope(tank, outer_hull)
    from skin_marks import side_surface
    from itertools import product
    lo, hi = np.array(center) - dims/2, np.array(center) + dims/2
    nearby = outer_hull[(outer_hull[:, :, 2].min(1) < hi[2]) & (outer_hull[:, :, 2].max(1) > lo[2]) &
                        (outer_hull[:, :, 1].min(1) < hi[1]) & (outer_hull[:, :, 1].max(1) > lo[1])]
    fits = []
    for side in (-1, 1):
        surface = side_surface(nearby, side)
        fits.extend(surface(y, z) - side*x for x, y, z in product(*zip(lo, hi)))
    assert min(fits) > .05, (center, dims, min(fits))
    pg = groups(ship)['Submarine controls']
    original_members = as_ids(pg)
    pg.set('ids', ','.join(map(str, original_members + tanks[-2:] + [next_id])))
    return tanks, next_id, armor, clearances, min(fits)


def move_local_y(part, height):
    pos = xyz(part, 'position')
    translation = np.array([0., height - pos[1], 0.])
    local = world_rotation(xyz(part, 'rotation')).T @ translation / xyz(part, 'scale')
    vertex = part.find('vertexData')
    for prefix in ('a','b','c','d','i','ii','iii','iv'):
        for i, axis in enumerate('xyz'):
            key = prefix + axis
            if abs(local[i]) > 1.e-12:
                vertex.set(key, format(float(vertex.get(key)) - local[i], '.12g'))
    part.find('position').set('y', format(height, '.12g'))


def calibrate_curve(parts, selectable, target_y):
    ids = list(parts)
    p, v, m = values(parts)
    heights, cumulative = curve(p, v)
    remaining = float(np.interp(target_y, heights, cumulative) - m.sum())
    assert remaining > 600
    chosen = []
    choices = sorted((i for i in range(len(ids)) if ids[i] in selectable and p[i, 1] < target_y - .55),
                     key=lambda i: (-v[i], ids[i]))
    for i in choices:
        if v[i] <= remaining:
            chosen.append(i)
            remaining -= v[i]
    assert remaining < .13, remaining
    reserve = v.sum() - m.sum()
    mass_shift = v[chosen].sum()
    top = float(max(p[:, 1]))
    saturation = top + (HOVER - top) / (1 - .25*reserve/mass_shift)
    assert top < HOVER < saturation < 25, (top, saturation)
    for i in chosen:
        move_local_y(parts[ids[i]], saturation)
    return [ids[i] for i in chosen], float(mass_shift), float(saturation)


def stats(parts, saturation, base_waterline, tanks):
    p, v, masses = values(parts)
    h, cv = curve(p, v)
    mass, volume = masses.sum(), v.sum()
    reserve = volume - mass
    cb = np.average(p, weights=v, axis=0)
    cg = np.average(p, weights=masses, axis=0)
    cg_runtime = np.array([cg[0], min(cg[1], .2), cg[2]])
    tc = np.mean([xyz(parts[i], 'position') for i in tanks], axis=0)
    hover_y = float(np.interp(mass + .75 * reserve, cv, h))
    full_neutral_at = float(h[np.argmax(cv >= (volume - 5e-7))])
    draft = np.interp(mass, cv, h)
    assert abs(mass-TARGET_MASS) < 1.e-5
    assert abs(draft-base_waterline) < .001
    assert abs(hover_y-HOVER) < .001
    assert abs(full_neutral_at-saturation) < .001
    assert np.max(abs((cb-cg)[[0, 2]])) < 1e-5 and np.max(abs((cb-tc)[[0, 2]])) < 1e-5
    def vertical(y, b):
        return 9.81 * (np.interp(y, h, cv) - mass - b * reserve)

    assert vertical(hover_y-.5, .75) < -250 and vertical(hover_y+.5, .75) > 250
    assert vertical(hover_y, 1) < -4000
    assert abs(vertical(saturation, 1)) < 1e-4
    physical, vols, weights = (z.astype(np.float32) for z in (p, v, masses))
    h32, cv32 = curve(physical, vols)
    m32 = np.cumsum(weights, dtype=np.float32)[-1]
    draft32 = np.interp(m32, cv32, h32)
    assert abs(float(m32) - TARGET_MASS) < .10
    assert abs(draft32 - base_waterline) < .001
    return dict(displacement_t=float(mass), displacement_float32_t=float(m32), total_game_buoyancy_m3=float(volume),
                reserve_equivalent_t=float(reserve), base_waterline_y_m=base_waterline,
                tuned_waterline_y_m=float(draft), tuned_waterline_float32_y_m=float(draft32),
                actual_75_percent_equilibrium_y_m=hover_y, full_ballast_curve_saturation_y_m=full_neutral_at,
                cg_m=cg.tolist(), rigid_body_cg_m=cg_runtime.tolist(), buoyancy_center_m=cb.tolist(),
                tank_force_center_m=tc.tolist(), restoring_arm_at_hover_m=float(((mass+.75*reserve)*cb[1]-.75*reserve*tc[1])/mass-cg_runtime[1]),
                net_vertical_kN={'empty_at_baseline': float(vertical(base_waterline, 0)),
                                 '75pct_half_m_shallower': float(vertical(hover_y-.5, .75)),
                                 '75pct_at_hover': float(vertical(hover_y, .75)),
                                 '75pct_half_m_deeper': float(vertical(hover_y+.5, .75)),
                                 '100pct_from_surface': float(vertical(base_waterline, 1)),
                                 '100pct_at_hover': float(vertical(hover_y, 1)),
                                 '100pct_at_saturation': float(vertical(saturation, 1))})


def main():
    expected = digest(BASE)
    assert digest(LIVE) == expected
    baseline = ET.parse(BASE)
    original = map_parts(baseline.find('ship'))
    target_y = waterline(original)
    doc = ET.parse(BASE)
    ship = doc.find('ship')
    parts = map_parts(ship)
    structural, marks = armor_parts(parts)
    named = groups(ship)
    main_cells = {i for name in HULL_GROUPS for i in as_ids(named[name])}
    outer_hull = scene(parts, sorted(main_cells))
    tanks, counter, armor, clearances, trim_room = set_controls(ship, parts, structural, outer_hull)
    changed, moved, plateau = calibrate_curve(parts, main_cells, target_y)
    ship.set('description', 'USS SSN-688 Los Angeles V6.6 | 6900 t, uniform armor, 75% static underwater trim')
    ET.indent(doc.getroot(), space='  ')
    doc.write(CANDIDATE, encoding='utf-8', xml_declaration=True)
    result_ship = ET.parse(CANDIDATE).find('ship')
    saved = map_parts(result_ship)
    assert len(saved) == len(result_ship.findall('part')) == len(original) + 3
    assert all(saved[i].find('armor').get('value') == str(armor) for i in structural)
    protected = set(original) - structural - set(tanks)
    assert all(ET.tostring(saved[i]).strip() == ET.tostring(original[i]).strip() for i in protected)
    assert all(saved[i].get('ignorePhysics') == 'true' for i in marks)
    result = stats(saved, plateau, target_y, tanks)
    geometry_delta = []
    float32_geometry_delta = []
    vertices = []
    for i, p in saved.items():
        if p.get('id') != '701':
            continue
        w, _ = mesh(p)
        vertices.append(w)
        reference, _ = mesh(original[i])
        geometry_delta.append(np.linalg.norm(w-reference, axis=1).max())
        actual = []
        for part in (p, original[i]):
            vertex = part.find('vertexData')
            local = np.array([[float(vertex.get(prefix + axis)) for axis in 'xyz']
                              for prefix in ('a', 'b', 'c', 'd', 'i', 'ii', 'iii', 'iv')], dtype=np.float32)
            actual.append((local * xyz(part, 'scale').astype(np.float32)) @
                          world_rotation(xyz(part, 'rotation')).astype(np.float32).T + xyz(part, 'position').astype(np.float32))
        float32_geometry_delta.append(np.linalg.norm(actual[0]-actual[1], axis=1).max())
    shape = np.array(vertices)
    leading = shape[:, :4, 2].mean(1)-shape[:, 4:, 2].mean(1)
    faces = shape[:, F[:2]]
    normal = np.cross(faces[:, :, 1]-faces[:, :, 0], faces[:, :, 2]-faces[:, :, 0])
    assert leading.min() > 0 and normal[:, :, 2].sum(1).min() > 0 and max(geometry_delta) <= .001
    assert 2 * max(float32_geometry_delta) <= .001
    upper = float(shape[:, :, 1].max())
    for i, p in saved.items():
        kind = p.get('id')
        if kind == '701' or i in marks:
            continue
        prefab = STOCK[kind]
        if prefab.get('lo') is not None:
            from itertools import product
            coords = np.array(list(product(*zip(prefab['lo'], prefab['hi']))))
            coords = (coords * xyz(p, 'scale')) @ world_rotation(xyz(p, 'rotation')).T + xyz(p, 'position')
            upper = max(upper, float(coords[:, 1].max()))
    assert result['actual_75_percent_equilibrium_y_m'] - upper >= 3, (upper, result['actual_75_percent_equilibrium_y_m'])
    propulsion = {str(i): saved[i].get('id') for i in (1, 3, 7)}
    assert propulsion == {'1':'49', '3':'49', '7':'522'} and set(map(int, propulsion)) <= protected
    record = dict(input_sha256=expected, installed_candidate_sha256=digest(CANDIDATE), game_build=26890371,
                  parts=len(saved), checked_701=len(shape), max_original_world_vertex_shift_m=float(max(geometry_delta)),
                  max_unity_float32_world_vertex_shift_m=float(max(float32_geometry_delta)),
                  max_world_shift_same_seam_bound_m=float(2*max(float32_geometry_delta)), structural_armor_mm=armor,
                  adjusted_701_count=len(structural), original_propulsion=propulsion,
                  baseline_displacement_t=float(values(original)[2].sum()), changed_curve_pivots=changed,
                  moved_volume_m3=moved, stock_tanks={str(i): xyz(saved[i], 'position').tolist() for i in tanks},
                  tank_geometric_volume_per_piece_m3=432*SCALE**3, tank_clearance_m=clearances,
                  counterweight_id=counter, counterweight_density_t_m3=float(saved[counter].find('counterweight').get('density')),
                  counterweight_clearance_m=trim_room, highest_geometry_y_m=upper,
                  submerged_top_clearance_m=HOVER-upper, modeled=result, game_runtime_trial=False)
    (HERE / 'verification.json').write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in record.items() if k != 'changed_curve_pivots'}, indent=2))


if __name__ == '__main__':
    main()
