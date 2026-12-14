import json
import xml.etree.ElementTree as ET

import numpy as np

from trim import CANDIDATE, HERE, curve, digest, map_parts, mesh, values


def exercise(keys, displacement, bottom, mass, start_y, start_ballast, target_ballast, seconds):
    step = .02
    total = displacement[-1]
    reserve = total - mass
    weight_ratio = mass / total
    mean_draft = float(np.interp(mass, displacement, keys)) - bottom
    xs = np.linspace(0, mean_draft, 17)
    shortfalls = np.maximum(0, 1 - np.interp(xs + bottom, keys, displacement) / mass)
    integral = np.sum((shortfalls[:-1] + shortfalls[1:]) * np.diff(xs) / 2)
    drag_length = np.clip(2 * integral, .25, max(4 * mean_draft, 1))
    y, fall, b = start_y, 0., start_ballast
    samples = []
    for i in range(round(seconds / step)):
        if abs(target_ballast - b) >= .04 * step:
            b += np.sign(target_ballast - b) * .04 * step
        submerged = float(np.interp(y, keys, displacement))
        sample_delta = max(.05, .05 * (y-bottom))
        lo, hi = max(bottom, y-sample_delta), y+sample_delta
        dv = np.interp(hi, keys, displacement) - np.interp(lo, keys, displacement)
        omega = min(6., np.sqrt(9.81 * max(dv, 0) / ((hi-lo) * total * weight_ratio)))
        drag = min(1., submerged/mass) * (.3 * omega * fall + fall * abs(fall) / drag_length)
        drag = np.clip(drag, -min(58.86, abs(fall)/step), min(58.86, abs(fall)/step))
        fall += step * (9.81 * (mass + b * reserve - submerged) / mass - drag)
        y += step * fall
        if (i+1) % round(5/step) == 0:
            samples.append(dict(seconds=round((i+1)*step), water_plane_y=float(y),
                                downward_speed=float(fall), actual_ballast=float(b)))
    return samples


def main():
    record_path = HERE / 'verification.json'
    record = json.loads(record_path.read_text(encoding='utf-8'))
    assert digest(CANDIDATE) == record['installed_candidate_sha256']
    parts = map_parts(ET.parse(CANDIDATE).find('ship'))
    positions, volumes, masses = values(parts)
    keys, displacement = curve(positions, volumes)
    bottom = min(mesh(part)[0][:, 1].min() for part in parts.values() if part.get('id') == '701')
    depth, hover = record['modeled']['tuned_waterline_y_m'], record['modeled']['actual_75_percent_equilibrium_y_m']
    rise_into_hover = exercise(keys, displacement, bottom, masses.sum(), depth, 0., .75, 120)
    dive_to_full = exercise(keys, displacement, bottom, masses.sum(), hover, .75, 1., 30)
    assert abs(rise_into_hover[-1]['water_plane_y'] - hover) < .05
    assert abs(rise_into_hover[-1]['downward_speed']) < .005
    assert dive_to_full[0]['water_plane_y'] > hover + 1
    assert dive_to_full[-1]['water_plane_y'] > record['modeled']['full_ballast_curve_saturation_y_m'] - .05
    record['calm_level_heave_checks'] = {'scope': 'Vertical one-degree-of-freedom approximation. Station averaging reduces '
                                                   'to a single curve in level flat water. Hydroplane and thrust inputs are zero.',
                                         'dive_and_hover_at_75_percent': rise_into_hover,
                                         'further_descent_when_commanded_to_100_percent': dive_to_full}
    record_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    print('75%', rise_into_hover[3], rise_into_hover[-1])
    print('100%', dive_to_full[0], dive_to_full[-1])


if __name__ == '__main__':
    main()
