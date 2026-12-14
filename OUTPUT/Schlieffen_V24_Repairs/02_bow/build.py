import copy
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts'))
from native_geometry import F, make_vertex_hull, mesh, ray_hits, volume

INPUT = HERE.parent / 'input.na'
RIM = (6204, 6207, 6210, 6213, 6216, 6219, 6222, 6225, 6228, 6231, 6234)
SOLE = tuple(range(8734, 8744))
WINGS = ((12561, 12562), (12569, 12570))
# Station profiles use the OBJ's rising root and narrowed foot across the fitting.
# The real .na deck replaces the OBJ datum at the mounting interface.
FOOT = np.array([
    [141.544, 1.39, 9.003],
    [141.840, 1.22, 9.162],
    [142.150, 0.98, 9.311],
    [142.253847, 0.92, 9.344],
    [142.460, 0.76, 9.35043],
    [142.670, 0.58, 9.35244],
    [142.74894, 0.49, 9.35315],
    [142.940, 0.25, 9.35515],
    [143.100, 0.00, 9.360],
    [143.622, 0.00, 9.360],
    [143.671984, 0.00, 9.214],
])


def write_geometry(part, vertices):
    source = make_vertex_hull(part.get('instanceId'), vertices, decimals=8)
    for tag in ('vertexData', 'position', 'rotation', 'scale'):
        part.find(tag).attrib = source.find(tag).attrib.copy()


def top_rail(parts):
    rows = []
    for index, i in enumerate(RIM):
        v, _ = mesh(parts[i])
        if index == 0:
            rows.append(v[4])
        if i == 6225:
            continue
        rows.append(v[0])
    return np.array(rows)


def section(rail, z, side):
    outer, deck_y = [float(np.interp(z, rail[:, 2], rail[:, c])) for c in (0, 1)]
    inner, height = [float(np.interp(z, FOOT[:, 0], FOOT[:, c])) for c in (1, 2)]
    # Fade the outboard bevel into the deck at the rear end.
    setback = min(0.050, 0.16*outer, (outer-inner)*0.22, (z-FOOT[0,0])*0.22)
    height = max(height, deck_y + 0.003)
    inner_l, inner_r = (inner, outer) if side > 0 else (-outer, -inner)
    top_l, top_r = (inner, outer-setback) if side > 0 else (-outer+setback, -inner)
    if side == 0:
        inner_l, inner_r = -outer, outer
        top_l, top_r = -outer+setback, outer-setback
    return np.array([
        [inner_l, deck_y-0.00024, z], [inner_r, deck_y-0.00024, z],
        [top_l, height, z], [top_r, height, z],
    ])


def write_branch():
    tree = ET.parse(INPUT)
    ship = tree.find('ship')
    parts = {int(p.get('instanceId')): p for p in ship.findall('part')}
    group = ship.find('partGroups')
    group_node = next(g for g in group if str(SOLE[0]) in g.get('ids').split(','))
    rail = top_rail(parts)
    # Include all distinct structural rim breaks; merge the 33 μm transition
    # into the next actual rim node.
    stations = sorted({
        *FOOT[:,0], *[z for z in rail[:,2] if FOOT[0,0] < z < FOOT[-1,0]
                  and np.min(abs(FOOT[:,0]-z)) > 0.0001],
    })
    transitions = {}
    added = []
    changed = set()
    template = parts[SOLE[0]]
    for counter, (z0, z1, side) in enumerate(
        (a,b,side) for a,b in zip(stations, stations[1:])
        for side in ((-1,1) if a < 143.100 else (0,))
    ):
        i = SOLE[counter] if counter < len(SOLE) else 120001+len(added)
        if i in parts:
            part = parts[i]
        else:
            part = copy.deepcopy(template)
            part.set('instanceId', str(i))
            ship.insert(list(ship).index(group), part)
            added.append(i)
        write_geometry(part, np.r_[section(rail,z1,side),section(rail,z0,side)])
        transitions[i] = (z0,z1,side)
        changed.add(i)
    group_node.set('ids', group_node.get('ids') + ',' + ','.join(map(str, added)))

    for aft, front in WINGS:
        va = mesh(parts[aft])[0].copy()
        vf = mesh(parts[front])[0].copy()
        va[:2, 1] = np.interp(142.150, FOOT[:,0], FOOT[:,2])
        va[4:6, 1] = np.interp(141.840, FOOT[:,0], FOOT[:,2])
        va[6:8, 1] = va[4, 1] + 0.015
        vf[4:6, 1] = va[:2, 1]
        write_geometry(parts[aft], va)
        write_geometry(parts[front], vf)
        changed.update((aft,front))

    output = HERE/'branch.na'
    ET.indent(tree, space='  ')
    tree.write(output, encoding='utf-8', xml_declaration=True)
    saved = {int(p.get('instanceId')): p for p in ET.parse(output).findall('ship/part')}
    check(saved, rail, changed, transitions, added, output)


def check(parts, rail, changed, transitions, added, output):
    actual = {i: mesh(parts[i])[0] for i in changed}
    volumes = {i: volume(v,F) for i,v in actual.items()}
    forward = {
        i: (float(v[:4,2].mean() - v[4:,2].mean()),
            float(np.cross(v[F[0,1]]-v[F[0,0]], v[F[0,2]]-v[F[0,0]])[2]))
        for i,v in actual.items()
    }
    assert all(v > 0 for v in volumes.values())
    assert all(a > 0 and n > 0 for a,n in forward.values()), forward

    def max_delta(a,b):
        dist = np.linalg.norm(a[:,None]-b[None,:],axis=2)
        return float(dist.min(axis=1).max())

    pair_interfaces = []
    rim_gap = []
    for i,(a,b,side) in transitions.items():
        for j,(c,d,nside) in transitions.items():
            same_row = nside == side
            if b == c and (same_row or nside == 0):
                pair_interfaces.append(max_delta(actual[i][:4],actual[j][4:]))
                if side != 0 and nside == 0:
                    # The split side's central edge terminates at a
                    # T-junction on the continuous full-width face.
                    outer = [0,2] if side < 0 else [1,3]
                    pair_interfaces[-1] = max_delta(actual[i][outer],actual[j][4:])
        if side == 0:
            indices = (0,1,4,5)
        else:
            indices = (0,4) if side < 0 else (1,5)
        for v in actual[i][list(indices)]:
            x, y = [np.interp(v[2],rail[:,2],rail[:,k]) for k in (0,1)]
            rim_gap.append(float(np.linalg.norm(v - [np.copysign(x,v[0]),y,v[2]])))
    for a,b in WINGS:
        pair_interfaces.append(max_delta(actual[a][:4],actual[b][4:]))
    assert max(pair_interfaces) < .001
    assert max(rim_gap) < .001

    pedestal_faces = np.concatenate([actual[i][F] for i in transitions])
    seating = []
    for i in (8744, 12565, 12573):
        vertices, _ = mesh(parts[i])
        floor = vertices[:,1].min()
        face = vertices[np.isclose(vertices[:,1], floor, atol=1e-07)]
        for x,y,z in np.r_[face.mean(0)[None,:], .92*face + .08*face.mean(0)]:
            hits = ray_hits([x,y+0.07,z],[0,-1,0],pedestal_faces)
            assert len(hits), (i,x,z)
            seating.append(abs(0.07-hits[0]))
    assert max(seating) < .006, seating

    fittings = np.concatenate([mesh(parts[i])[0][mesh(parts[i])[1]] for i in (
        *transitions, *range(8744,8748), *range(12561,12577)
    ) if i in parts])
    free = 0
    for side in (-1,1):
        for y in np.linspace(9.42,9.73,5):
            for x in np.linspace(.402,.542,5):
                for z in np.linspace(142.76,143.11,9):
                    ray = ray_hits([side*x,y,z],[0,0,1],fittings)
                    assert not len(ray[ray<.15]), (x,y,z,ray)
                    free += 1

    report = {
        'input_sha256': hashlib.sha256(INPUT.read_bytes()).hexdigest(),
        'obj_sha256': hashlib.sha256((HERE.parent/'reference.obj').read_bytes()).hexdigest(),
        'obj_to_save': {'scale': 15, 'offset_xyz': [0,0,0], 'forward': '+Z'},
        'source_feature': 'gsb038_schlieffen_1944_bow_0',
        'study': 'Schlachtschiff H.na, open double lead with seated wing ramps and central head',
        'branch_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
        'part_count': len(parts),
        'changed': sorted(changed.difference(added)),
        'added': added,
        'removed': [],
        'max_shared_vertex_distance_m': max(pair_interfaces),
        'max_mount_distance_to_deck_edge_m': max(rim_gap),
        'max_hidden_round_head_overlap_m': max(seating),
        'positive_volume_min_m3': min(volumes.values()),
        'forward_701_min_separation_m': min(a for a,n in forward.values()),
        'slot_samples_clear': free,
    }
    (HERE/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    write_branch()
