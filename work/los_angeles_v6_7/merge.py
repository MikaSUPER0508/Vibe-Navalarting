from copy import deepcopy
from pathlib import Path
import importlib.util
from hashlib import sha256
import json
import sys
import xml.etree.ElementTree as ET

import numpy as np

from sail_mesh import BASE, HERE, F, geometry_error, load, mesh, volume


ROOT = HERE.parents[1]
SAVES = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
LIVE = SAVES / 'USS SSN-688 Los Angeles V6.6.na'
NAME = 'USS SSN-688 Los Angeles V6.7.na'
OUT = HERE / NAME
LOWER = np.array([0, 1, 4, 5])
UPPER = np.array([2, 3, 6, 7])
VERTICES = ('a', 'b', 'c', 'd', 'i', 'ii', 'iii', 'iv')
AXES = 'xyz'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def vector(node):
    return np.array([float(node.get(axis)) for axis in AXES])


def game_volume(p):
    vd = p.find('vertexData')
    v = np.array([[float(vd.get(name + axis)) for axis in AXES] for name in VERTICES])
    return max(.01, np.prod(np.ptp(v, axis=0))) * abs(np.prod(vector(p.find('scale'))))


def float32_vertices(p):
    vertex = p.find('vertexData')
    local = np.array([[float(vertex.get(v + a)) for a in AXES] for v in VERTICES], dtype=np.float32)
    return local * vector(p.find('scale')).astype(np.float32) + vector(p.find('position')).astype(np.float32)


def encoded(template, vertices, pivot, effective_volume):
    part = deepcopy(template)
    scale = 1.
    unscaled = np.prod(np.ptp(vertices, axis=0))
    if unscaled < .01 or effective_volume - unscaled > 2e-10:
        # The game applies its 0.01 m³ floor in local coordinates before scaling.
        scale = (effective_volume / .01) ** (1/3)
    assert unscaled <= effective_volume + 1.e-9
    for key, target in [('position', pivot), ('scale', [scale] * 3)]:
        part.find(key).attrib.update(zip(AXES, (format(v, '.13g') for v in target)))
    detail = part.find('vertexData')
    local = (vertices - pivot) / scale
    for index, prefix in enumerate(VERTICES):
        for axis, value in zip(AXES, local[index]):
            detail.set(prefix+axis, format(value, '.13g'))
    assert abs(game_volume(part)-effective_volume) < 2e-9
    return part


def vertical_exterior(sequence):
    return np.concatenate([v[F[[*range(8), *([8,9] if i == 0 else []),
                                 *([10,11] if i == len(sequence)-1 else [])]]]
                           for i,v in enumerate(sequence)])


def common_attributes(p):
    return ({k:v for k,v in p.attrib.items() if k != 'instanceId'},
            [(child.tag, child.attrib) for child in p if child.tag not in ('position','rotation','scale','vertexData')])


def rebuild_core(parts, rows):
    selected = rows[:6, 2:]
    original = np.array([[mesh(parts[i])[0] for i in row] for row in selected])
    capacity = np.array([[game_volume(parts[i]) for i in row] for row in selected])
    positions = np.array([[vector(parts[i].find('position')) for i in row] for row in selected])
    assert np.max(np.ptp(positions[:, :, 1], axis=1)) == 0
    assert np.all(original[:, :, LOWER, 1] == original[:, :, LOWER[:1], 1])
    assert np.all(original[:, :, UPPER, 1] == original[:, :, UPPER[:1], 1])
    assert np.max(abs(original[:,:,:,[0,2]]-original[0:1,:,:,[0,2]])) <= 1e-9
    src_snap = np.max(np.linalg.norm(original[:-1,:,UPPER]-original[1:,:,LOWER],axis=3))
    assert src_snap < .001
    raw = [parts[i] for i in selected.ravel()]
    assert all(common_attributes(p) == common_attributes(raw[0]) for p in raw)
    assert all(p.find('vertexData').get('sym') == 'None' and np.all(vector(p.find('rotation'))==0) for p in raw)
    assert raw[0].get('ignorePhysics') == 'true'

    # Pack the identical vertical extrusions into the original six displacement-height budgets.
    budgets = capacity.sum(axis=1)
    anchors = (positions * capacity[:,:,None]).sum(axis=1) / budgets[:,None]
    anchors[:, 1] = positions[:, 0, 1]
    column_max = capacity.sum(axis=0)
    col_lo = original[0, :, LOWER[0], 1]
    col_hi = original[-1, :, UPPER[0], 1]
    left = 0.
    slots = np.r_[0., np.cumsum(budgets)]
    built = {}
    mappings = {}
    after_shapes = []
    max_snap = 0.
    for j, col in enumerate(selected.T):
        last = left + column_max[j]
        candidates = set(map(int, col))
        series = []
        for k, (start, stop) in enumerate(zip(slots[:-1], slots[1:])):
            a, b = max(start, left), min(stop, last)
            if b-a < 1.e-9:
                continue
            y0, y1 = col_lo[j] + (np.array([a,b]) - left) / column_max[j] * (col_hi[j] - col_lo[j])
            v = original[0,j].copy()
            v[LOWER,1] = y0
            v[UPPER,1] = y1
            overlapping = {}
            for old in col:
                src = mesh(parts[old])[0]
                amount = min(y1, src[:,1].max()) - max(y0, src[:,1].min())
                if amount > 1.e-7:
                    overlapping[int(old)] = float(amount)
            chosen = max(sorted(candidates), key=lambda i: overlapping.get(i, -1))
            candidates.remove(chosen)
            built[chosen] = encoded(parts[chosen], v, anchors[k], b-a)
            mappings[chosen] = sorted(overlapping)
            series.append(mesh(built[chosen])[0])
        for a, b in zip(series, series[1:]):
            max_snap = max(max_snap, np.linalg.norm(a[UPPER]-b[LOWER],axis=1).max())
        after_shapes.append(series)
        left = last
    assert max_snap <= .001
    return selected, built, mappings, original, after_shapes, float(max_snap)


def compare_physics(before, after):
    prior_tool = ROOT / 'work/los_angeles_v6_6/trim.py'
    source = importlib.util.spec_from_file_location('sail_prior_trim', prior_tool)
    old = importlib.util.module_from_spec(source)
    source.loader.exec_module(old)
    pos0, vol0, mass0 = old.values(before)
    pos1, vol1, mass1 = old.values(after)
    h0, v0 = old.curve(pos0,vol0)
    h1, v1 = old.curve(pos1,vol1)
    assert np.array_equal(h0,h1)
    curve_diff = float(np.max(abs(v1-v0)))
    assert curve_diff < 1.e-6
    mass = float(mass1.sum()-mass0.sum())
    cb = np.average(pos1,weights=vol1,axis=0)-np.average(pos0,weights=vol0,axis=0)
    cg = np.average(pos1,weights=mass1,axis=0)-np.average(pos0,weights=mass0,axis=0)
    assert abs(mass) < 1e-6 and max(np.linalg.norm(cg),np.linalg.norm(cb)) < 1e-8
    def level(p, v, m, b):
        h, c = old.curve(p,v)
        return float(np.interp(m.sum()+b*(v.sum()-m.sum()),c,h))

    # Replicate single-precision accumulation as well. Different piece counts may change rounding.
    h32old, v32old = old.curve(pos0.astype(np.float32), vol0.astype(np.float32))
    h32new, v32new = old.curve(pos1.astype(np.float32), vol1.astype(np.float32))
    m32old, m32new = [np.cumsum(m.astype(np.float32),dtype=np.float32)[-1] for m in (mass0,mass1)]
    line32 = np.interp(m32new,v32new,h32new)-np.interp(m32old,v32old,h32old)
    assert abs(m32old - m32new) < .1 and abs(line32) < .001
    levels = {name: [level(pos0,vol0,mass0,b),level(pos1,vol1,mass1,b)]
              for name,b in [('empty',0.),('75pct',.75),('100pct',1.)]}
    assert all(abs(a-b) < 1.e-6 for a,b in levels.values())
    # Check both the mesh envelope and the ordinary BoxCollider aggregation path.
    for shape_bounds in (lambda p: mesh(p)[0], collider_center_assumption):
        bounds = []
        for inventory in (before, after):
            verts = np.concatenate([shape_bounds(part) for part in inventory.values() if part.get('id') == '701'])
            bounds.append([verts.min(0), verts.max(0)])
        assert np.allclose(bounds[0],bounds[1],atol=1e-8,rtol=0)
    return dict(displacement_t=float(mass1.sum()), mass_delta_t=mass, displacement_single_precision_delta_t=float(m32new-m32old),
                complete_capacity_curve_max_difference_m3=curve_diff,
                cg_difference_m=cg.tolist(), cb_difference_m=cb.tolist(), empty_waterline_single_precision_delta_m=float(line32),
                same_draft_levels_m=levels)


def collider_center_assumption(p):
    from native_geometry import rotation
    vertex = p.find('vertexData')
    local = np.array([[float(vertex.get(v + a)) for a in AXES] for v in VERTICES])
    size = np.ptp(local,axis=0)*vector(p.find('scale'))
    half = abs(rotation(p.find('rotation')) @ size) / 2
    anchor = vector(p.find('position'))
    return np.array([anchor-half,anchor+half])


def main():
    snapshot = digest(BASE)
    assert snapshot == digest(LIVE)
    doc, group, parts, ids = load()
    ship=doc.find('ship')
    before = {i:deepcopy(p) for i,p in parts.items()}
    groups_before = {g.get('name'):tuple(g.attrib.items()) for g in ship.findall('partGroups/group')}
    rows=np.array(ids).reshape(10,11)
    changed, built, map_ids, src, updated, internal_snap = rebuild_core(parts,rows)
    for i in changed.ravel():
        p = parts[i]
        if i in built:
            ship.insert(list(ship).index(p),built[i])
        ship.remove(p)
    remove = set(changed.ravel())-set(built)
    still = [i for i in ids if i not in remove]
    assert int(group.get('primary')) in still
    group.set('ids',','.join(map(str,still)))
    ET.indent(doc.getroot(),space='  ')
    doc.write(OUT,encoding='utf-8',xml_declaration=True)
    final = ET.parse(OUT).find('ship')
    after = {int(p.get('instanceId')):p for p in final.findall('part')}
    assert len(after) == len(final.findall('part')) and set(before)-set(after) == remove and not(set(after)-set(before))
    assert all(ET.tostring(before[i]) == ET.tostring(after[i]) for i in after if i not in built)
    assert all(common_attributes(before[i])==common_attributes(after[i]) for i in built)
    for g in final.findall('partGroups/group'):
        if g.get('name') != 'Sail':
            assert tuple(g.attrib.items()) == groups_before[g.get('name')]
    orientations=[]
    for p in after.values():
        if p.get('id') == '701':
            vs = mesh(p)[0]
            faces=vs[F[:2]]
            orientations.append(vs[:4,2].mean()-vs[4:,2].mean())
            assert np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])[:,2].sum() > 0
    assert min(orientations) > 0
    saved_vs={i:mesh(after[i])[0] for i in built}
    actual=[]
    single_precision=[]
    for j in range(src.shape[1]):
        merged = [i for i in saved_vs if set(map_ids[i]).intersection(changed[:,j])]
        merged.sort(key=lambda i:saved_vs[i][:,1].min())
        members = [saved_vs[i] for i in merged]
        deviation=geometry_error(vertical_exterior(src[:,j]),vertical_exterior(members))
        source32 = [float32_vertices(before[i]).astype(float) for i in changed[:,j]]
        result32 = [float32_vertices(after[i]).astype(float) for i in merged]
        gap32 = geometry_error(vertical_exterior(source32),vertical_exterior(result32))
        assert deviation < .00003, (j,deviation)
        assert gap32 < .001, (j,gap32)
        assert abs(sum(volume(v,F) for v in members)-sum(volume(v,F) for v in src[:,j])) < 1.e-7
        actual.append(float(deviation))
        single_precision.append(float(gap32))
    vals=compare_physics(before,after)
    report=dict(input_sha256=snapshot,sha256=digest(OUT),parts_before=len(before),parts_after=len(after),
                sail_before=len(ids),sail_after=len(still),removed=sorted(map(int,remove)),replacements=map_ids,
                original_cross_section_orientation_checks=len(orientations),
                max_surface_difference_m=max(actual),max_replacement_seam_gap_m=internal_snap,
                max_world_surface_difference_float32_m=max(single_precision),
                physics=vals,game_runtime_test=False)
    (HERE/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('removed','replacements')},indent=2))


if __name__ == '__main__':
    main()
