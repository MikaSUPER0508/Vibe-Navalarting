from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED
import json
import os
import sys
import xml.etree.ElementTree as ET

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'work/los_angeles_v6_6'))
from trim import F, SAVES, curve, digest, map_parts, mesh, move_local_y, values, world_rotation, xyz
from heave_check import exercise

BASE = HERE / 'input_latest.na'
LIVE = SAVES / 'USS SSN-688 Los Angeles.na'
NAME = 'USS SSN-688 Los Angeles V6.8.na'
OUT = HERE / NAME
LEVEL = .80


def level_at(parts, ballast):
    position, volume, mass = values(parts)
    keys, displaced = curve(position, volume)
    return float(np.interp(mass.sum()+ballast*(volume.sum()-mass.sum()), displaced, keys))


def vertices32(part):
    v = part.find('vertexData')
    local = np.array([[float(v.get(s+a)) for a in 'xyz'] for s in ('a','b','c','d','i','ii','iii','iv')], dtype=np.float32)
    basis = world_rotation(xyz(part, 'rotation')).astype(np.float32)
    return (local * xyz(part, 'scale').astype(np.float32)) @ basis.T + xyz(part, 'position').astype(np.float32)


def choose_axis(parts, goal):
    position, volume, mass = values(parts)
    keys, displaced = curve(position, volume)
    low, high = keys[-2:]
    lo_capacity = displaced[-2]
    delta = mass.sum() + LEVEL*(volume.sum()-mass.sum()) - lo_capacity
    top = [(float(v), i) for i,y,v in zip(parts,position[:,1],volume,strict=True)
           if abs(y-high) < .0001 and parts[i].get('id') == '701']
    moved, total = [], 0.
    # Keep part of the existing highest group to retain the original full-ballast saturation depth.
    for v, i in sorted(top, reverse=True):
        total += v
        moved.append(i)
        if total > delta + 15:
            break
    new_key = low + (goal-low)*total/delta
    assert 0 < len(moved) < len(top) and low < goal < new_key < high
    for i in moved:
        move_local_y(parts[i], float(new_key))
    return moved, float(new_key)


def verify(before, after, moved, hover, axis):
    assert before.keys() == after.keys()
    assert all(ET.tostring(before[i])==ET.tostring(after[i]) for i in before if i not in moved)
    assert all(before[i].find('armor').attrib==after[i].find('armor').attrib for i in moved)
    errors = [float(np.linalg.norm(vertices32(after[i])-vertices32(before[i]),axis=1).max()) for i in moved]
    assert max(errors)*2 < .001
    for p in after.values():
        if p.get('id') == '701':
            v = mesh(p)[0]
            normal = np.cross(v[F[:2,1]]-v[F[:2,0]],v[F[:2,2]]-v[F[:2,0]])
            assert v[:4,2].mean()>v[4:,2].mean() and normal[:,2].sum()>0
    p0,v0,m0 = values(before)
    p1,v1,m1 = values(after)
    assert np.max(abs(v0-v1)) < 1e-7 and abs(m0.sum()-m1.sum()) < 1e-7
    assert round(m1.sum()) == 6900
    for w0,w1 in ((v0,v1),(m0,m1)):
        c0,c1 = np.average(p0,axis=0,weights=w0),np.average(p1,axis=0,weights=w1)
        assert np.max(abs((c0-c1)[[0,2]])) < 1.e-8
    k,c = curve(p1,v1)
    empty0,empty1 = level_at(before,0),level_at(after,0)
    assert abs(empty0-empty1) < 1.e-7
    exact_hover = level_at(after,LEVEL)
    full = level_at(after,1.)
    assert abs(hover-exact_hover) < 1.e-7
    assert abs(full-level_at(before,1.)) < 1.e-7
    r = c[-1]-m1.sum()
    def force(y,b):
        return float(9.81*(np.interp(y,k,c)-m1.sum()-b*r))

    tests = [force(hover-.4,LEVEL),force(hover+.4,LEVEL),force(hover,1.)]
    assert tests[0]<0 and tests[1]>0 and tests[2]<-3500
    bottom = min(mesh(p)[0][:,1].min() for p in after.values() if p.get('id')=='701')
    settle = exercise(k,c,bottom,m1.sum(),empty1,0.,LEVEL,150)
    dive = exercise(k,c,bottom,m1.sum(),hover,LEVEL,1.,30)
    assert abs(settle[-1]['water_plane_y']-hover) < .04 and abs(settle[-1]['downward_speed']) < .003
    assert dive[-1]['water_plane_y'] > full
    cg0 = np.average(p0,axis=0,weights=m0)
    cg1 = np.average(p1,axis=0,weights=m1)
    cb0 = np.average(p0,axis=0,weights=v0)
    cb1 = np.average(p1,axis=0,weights=v1)
    assert cg0[1] > .2 and cg1[1] > .2
    return dict(part_count=len(after), pivot_ids=moved, new_axis_y_m=axis, max_world_vertex_change_m=max(errors),
                mass_t=float(m1.sum()), empty_y_m=empty1, hydrostatic_hover_at_80_y_m=exact_hover,
                hydrostatic_full_saturation_y_m=full, force_near_hover_kN=tests,
                uncorrected_80_percent_y_m=level_at(before,LEVEL), vertical_nominal_cg_delta_m=float(cg1[1]-cg0[1]),
                vertical_buoyancy_center_delta_m=float(cb1[1]-cb0[1]),
                offline_flat_water_heave={'80pct_from_empty':settle,'full_from_hover':dive}, game_runtime_test=False)


def publish(expected, report):
    assert digest(LIVE) == expected
    target = SAVES / NAME
    if not target.exists():
        with NamedTemporaryFile(dir=SAVES,suffix='.tmp',delete=False) as handle:
            staged = Path(handle.name)
            handle.write(OUT.read_bytes())
        try:
            assert digest(staged) == digest(OUT) and digest(LIVE) == expected
            os.rename(staged,target)
        finally:
            staged.unlink(missing_ok=True)
    assert digest(target) == digest(OUT)
    folder = ROOT / 'outputs/Los_Angeles_I_V6_8'
    folder.mkdir(parents=True,exist_ok=True)
    details = folder/'verification.json'
    details.write_text(json.dumps(report,indent=2),encoding='utf-8')
    archive=folder/'Los_Angeles_I_V6_8_Delivery.zip'
    payload={NAME:target,'Original/'+LIVE.name:BASE,'verification.json':details,'Build/hover80.py':Path(__file__)}
    hashes={k:digest(v) for k,v in payload.items()}
    with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=7) as pack:
        for k,v in payload.items():
            pack.write(v,k)
        pack.writestr('manifest.json',json.dumps({'installed':str(target),'source':str(LIVE),'sha256':hashes},indent=2))
    with ZipFile(archive) as pack:
        assert pack.testzip() is None and all(sha256(pack.read(k)).hexdigest()==v for k,v in hashes.items())
    print(target, digest(target), archive, sep='\n')


def main():
    expected=digest(BASE)
    assert expected==digest(LIVE)
    doc=ET.parse(BASE)
    original_ship=ET.parse(BASE).find('ship')
    before=map_parts(original_ship)
    ship=doc.find('ship')
    goal=level_at(before,.75)
    moved,axis=choose_axis(map_parts(ship),goal)
    ET.indent(doc.getroot(),space='  ')
    doc.write(OUT,encoding='utf-8',xml_declaration=True)
    result=ET.parse(OUT).find('ship')
    assert ET.tostring(original_ship.find('partGroups'))==ET.tostring(result.find('partGroups'))
    report=verify(before,map_parts(result),moved,goal,axis)
    report.update(input_sha256=expected, output_sha256=digest(OUT))
    print(json.dumps({k:v for k,v in report.items() if k!='offline_flat_water_heave'},indent=2))
    publish(expected,report)


if __name__=='__main__':
    main()
