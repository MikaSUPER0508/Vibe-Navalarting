from hashlib import sha256
from math import atan2, degrees
from pathlib import Path
import json
import xml.etree.ElementTree as ET

import numpy as np

from tune import FINS, OUT, PROP, STOCK, TANKS, game_values, stats
from inspect_reference import HERE, HISTORY, INPUT, displacement_curve, map_parts, mesh, world_rotation, xyz


def signed_fin_angle(velocity, local_right, forward):
    velocity = velocity - local_right * np.dot(velocity, local_right)
    target = forward if np.dot(velocity, forward) >= 0 else -forward
    angle = degrees(atan2(np.cross(velocity, target)[0], np.dot(velocity, target)))
    return -angle if np.dot(velocity, forward) >= 0 else angle


def floats_as_game(parts):
    pos, volume, mass = (a.astype(np.float32) for a in game_values(parts))
    with_volume = volume > 0
    y, curve = displacement_curve(pos[with_volume], volume[with_volume])
    weight = np.cumsum(mass, dtype=np.float32)[-1]
    cumulative = curve.astype(np.float32)
    return float(np.interp(weight, cumulative, y))


def main():
    result_file = HERE / 'verification.json'
    checks = json.loads(result_file.read_text(encoding='utf-8'))
    assert sha256(OUT.read_bytes()).hexdigest() == checks['sha256']
    original = ET.parse(INPUT).find('ship')
    ship = ET.parse(OUT).find('ship')
    parts = map_parts(ship)
    assert [g.attrib for g in ship.findall('partGroups/group')] == [g.attrib for g in original.findall('partGroups/group')]
    old = map_parts(original)
    assert set(old) - set(parts) == {0}
    assert all(parts[i].get('id') == '106' and parts[i].get('ignorePhysics') is None for i in FINS)
    assert all(parts[i].get('id') == '101' and parts[i].get('ignorePhysics') is None for i in TANKS)
    assert np.allclose(xyz(parts[FINS[0]], 'position'), xyz(parts[FINS[1]], 'position') * [-1, 1, 1])
    assert all(ET.tostring(parts[i]) == ET.tostring(old[i]) for i in (6402, 6403, 6404, 6405))
    actual = stats(parts, checks['target_m'])
    game_build = '26890371'
    dll = Path('D:/STEAM/steamapps/common/NavalArt/NavalArt_Data/Managed/Assembly-CSharp.dll')
    assembly_hash = sha256(dll.read_bytes()).hexdigest()
    assert assembly_hash == 'dd2d270c6f3ddd2ef7037b91da7f4c4d4ae15aecb059c8ec442e43bec4e59076'
    prefabs = json.loads((HISTORY / 'sub_prefabs.json').read_text(encoding='utf-8-sig'))
    fin_fields = {offset: value for offset, value, _ in prefabs['106']['fields']['Part_Fin']}
    fin_area = fin_fields[64]
    assert [fin_fields[68], fin_fields[72]] == [10, -10]
    assert fin_area == 4
    tanks = STOCK['101']
    assert tanks['volume'] == 432 and tanks['density'] == .25
    game_mass, reserve = actual['mass_t'], actual['reserve_t']
    stock_engines = json.loads((HISTORY / 'stock_engines.json').read_text(encoding='utf-8-sig'))
    main_engine = max(stock_engines[parts[i].get('id')]['fields']['power'] for i in (6402, 6403))
    power = main_engine + main_engine ** .95 + (game_mass / 1000) ** .3
    hull_geometry = np.array([mesh(p)[0] for p in parts.values() if p.get('id') == '701'])
    low, high = hull_geometry.min((0, 1)), hull_geometry.max((0, 1))
    width, height, length = high - low
    drag = float(np.clip((width * height) ** .06 - .74, .01, 2))
    speed_by_gear = []
    for throttle in (.25, .50, 1.0):
        thrust = (power / 1000) * 730 * 150 * throttle
        roots = np.roots((4 * drag, game_mass * drag, 0, -thrust))
        speed_by_gear.append(float(next(r.real for r in roots if r.real > 0 and abs(r.imag) < 1e-7)))
    first = speed_by_gear[0]
    sample_force = []
    for command, ballast in ((-0.25, .998), (0., 1.), (0., .9992), (0., .95), (0., .5), (0., 0.)):
        fin_forces = []
        for ident in FINS:
            part = parts[ident]
            initial = xyz(part, 'rotation')
            deployed = initial.copy()
            deployed[0] = -10 * command
            right, forward = (world_rotation(deployed)[:, axis] for axis in (0, 2))
            angle = signed_fin_angle(np.array([0, 0, first]), right, forward)
            fin_forces.append(3.924 * fin_area * first ** 2 * angle)
        net = (1 - ballast) * reserve * 9.81 + sum(fin_forces)
        arm = xyz(parts[FINS[0]], 'position')[2] - actual['rigid_cg'][2]
        sample_force.append(dict(fin_axis=command, ballast_actual=ballast, force_per_fin_kN=fin_forces,
                                 net_vertical_force_kN=net, fin_pitch_moment_kN_m=-arm * sum(fin_forces)))
    assert sample_force[0]['net_vertical_force_kN'] < -500 and sample_force[0]['fin_pitch_moment_kN_m'] > 0, sample_force[0]
    assert sample_force[1]['net_vertical_force_kN'] == 0 and sample_force[2]['net_vertical_force_kN'] < 10
    assert sample_force[4]['net_vertical_force_kN'] > 4300 and sample_force[5]['net_vertical_force_kN'] > 8600
    recommended_dive_depth_display = 2 * (high[1] - ((low + high) / 2)[1] + 1.5)
    float32_draft = floats_as_game(parts)
    assert abs(float32_draft - checks['target_m']) < .001
    checks['physics'] = dict(
        game_build=game_build, assembly_sha256=assembly_hash, game_trial=False,
        game_volume_and_mass_float32_waterline_m=float32_draft,
        tank_equal_force=True, nominal_prop_clearance_from_surface_m=actual['waterline_m'] - (xyz(parts[PROP], 'position')[1] + .55),
        estimated_engine_hp=power, fully_submerged_speed_estimate_internal_m_s=speed_by_gear,
        typical_cases=sample_force, fully_submerged_start_depth_display_m=recommended_dive_depth_display,
        throttle_gear_recommended=1, direction_rudder_slider_slot_left_to_right=3,
        centered_fin_angle_deg=0, ballast_target_fraction=1.0,
        method='Calm undamaged level start. Native hydroplane direction, static force/moment and steady straight-ahead drag/thrust estimate. No game runtime.')
    result_file.write_text(json.dumps(checks, indent=2), encoding='utf-8')
    print(json.dumps(checks['physics'], indent=2))


if __name__ == '__main__':
    main()
