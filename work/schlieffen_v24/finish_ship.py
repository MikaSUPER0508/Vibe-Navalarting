"""Apply the last whole-ship editor corrections, then measure the serialized result."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from assemble import inspect, member, sha
from v24_common import w, mesh, PRE
from native_geometry import rotation


def xyz(part, tag):
    return np.array([float(part.find(tag).get(k)) for k in 'xyz'])


def centre_pivot(part):
    """Move the editor pivot to X=0 without moving a shared world vertex."""
    offset = np.array([xyz(part, 'position')[0], 0., 0.])
    delta = (offset @ rotation(part.find('rotation'))) / xyz(part, 'scale')
    data = part.find('vertexData')
    for prefix in PRE:
        for coord, d in zip('xyz', delta):
            if d:
                key = prefix + coord
                data.set(key, format(float(data.get(key)) + d, '.12g'))
    part.find('position').set('x', '0')


def envelope(part):
    v = mesh(part)[0]
    lo, hi = v[:, 0].min(), v[:, 0].max()
    return lo < 0 < hi and min(-lo, hi) >= max(-lo, hi) / 1.5


def curved_wall(part, library):
    """Take the distinct inner/outer rings from the actual prefab."""
    vertices = np.unique(library[part.get('id')].reshape(-1, 3), axis=0)
    radii = np.linalg.norm(vertices[:, [0, 2]], axis=1)
    inner = radii < .5 * (radii.min() + radii.max())
    assert abs(abs(xyz(part, 'scale')[0]) - abs(xyz(part, 'scale')[2])) < 1.e-8
    def world(points):
        return (points * xyz(part, 'scale')) @ rotation(part.find('rotation')).T + xyz(part, 'position')
    return world(vertices[~inner]), (np.median(radii[~inner]) - np.median(radii[inner])) * abs(xyz(part, 'scale')[0]) * np.cos(np.pi/24)


def main(source, dest, record):
    tree, ship, parts, groups = inspect(source)
    stock = np.load(w.parent / '工作07_5000/funnels/stock.npz')
    curved_before = {}
    pivots_before = {}
    for i in member(groups['0']):
        part = parts[i]
        if part.get('id') == '701' and xyz(part, 'position')[0] != 0 and envelope(part):
            pivots_before[i] = (mesh(part)[0], xyz(part, 'position')[0])
            centre_pivot(part)
        if part.get('id') == '1555':
            curved_before[i] = curved_wall(part, stock)
            part.set('id', '1557')
            for axis in 'xz':
                scale = part.find('scale')
                scale.set(axis, format(float(scale.get(axis)) / 3., '.12g'))
    assert set(curved_before) == {43158, 43167, 43322, 43331}
    description = ship.get('description')
    assert 'V23' in description
    ship.set('description', description.replace('V23', 'V24', 1))
    ET.indent(tree, space='  ')
    tree.write(dest, encoding='utf-8', xml_declaration=True)

    _, _, result, result_groups = inspect(dest)
    pivots = {}
    for i, (before, old_pivot) in pivots_before.items():
        movement = np.linalg.norm(mesh(result[i])[0] - before, axis=1).max()
        assert movement < 1.e-8 and xyz(result[i], 'position')[0] == 0, i
        pivots[i] = dict(old_pivot_x_m=old_pivot, maximum_world_vertex_change_m=movement)
    curved = {}
    gauge = json.loads((w/'bulwark/report.json').read_text(encoding='utf-8'))['gauge_m']
    for i, p in result.items():
        if p.get('id') != '1557':
            continue
        outer, thickness = curved_wall(p, stock)
        assert abs(thickness - gauge) < .00005, (i, thickness)
        entry = dict(normal_thickness_m=thickness)
        if i in curved_before:
            prior, old_thickness = curved_before[i]
            distances = np.linalg.norm(prior[:, None] - outer[None, :], axis=2)
            movement = max(distances.min(0).max(), distances.min(1).max())
            assert movement < .000002, (i, movement)
            entry.update(previous_normal_thickness_m=old_thickness, exterior_max_change_m=movement)
        curved[i] = entry
    assert all(xyz(result[i], 'position')[0] == 0 for i in member(result_groups['0'])
               if result[i].get('id') == '701' and envelope(result[i]))
    value = dict(input_sha256=sha(source), sha256=sha(dest), centered_pivots=pivots,
                 curved_shells=curved, description=ship.get('description'))
    record.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    print('centered', len(pivots), 'curved shells', len(curved), 'parts', len(result))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'dest', 'record'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    main(args.source, args.dest, args.record)
