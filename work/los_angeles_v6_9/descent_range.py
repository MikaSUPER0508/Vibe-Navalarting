from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile
import json
import os
import sys
import xml.etree.ElementTree as ET

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'work/los_angeles_v6_8'))
from hover80 import F, SAVES, curve, digest, exercise, level_at, map_parts, mesh, move_local_y, values, vertices32

LIVE = SAVES / 'USS SSN-688 Los Angeles V6.8.na'
INPUT = HERE / 'input_latest_v6_8.na'
NAME = 'USS SSN-688 Los Angeles V6.9.na'
OUTPUT = HERE / NAME
MORE_DEPTH_FROM_HOVER = 14.0


def retune(document, before):
    ship = document.find('ship')
    parts = map_parts(ship)
    hover = level_at(before, .8)
    prior_saturation = level_at(before, 1.)
    goal = hover + MORE_DEPTH_FROM_HOVER
    anchors = [i for i, p in parts.items() if p.get('id')=='701'
               and abs(float(p.find('position').get('y'))-prior_saturation) < .0001]
    assert len(anchors) == 5
    for i in anchors:
        move_local_y(parts[i], goal)
    ET.indent(document.getroot(), space='  ')
    document.write(OUTPUT, encoding='utf-8', xml_declaration=True)
    return anchors, hover, prior_saturation, goal


def check(before_ship, final_ship, moved, hover, previous, goal):
    before, after = map_parts(before_ship), map_parts(final_ship)
    assert before.keys() == after.keys()
    assert ET.tostring(before_ship.find('partGroups')) == ET.tostring(final_ship.find('partGroups'))
    assert all(ET.tostring(before[i]) == ET.tostring(after[i]) for i in before if i not in moved)
    shifts = [float(np.linalg.norm(vertices32(before[i])-vertices32(after[i]),axis=1).max()) for i in moved]
    assert 2*max(shifts) < .001
    for p in after.values():
        if p.get('id') != '701':
            continue
        v = mesh(p)[0]
        tips = v[F[:2]]
        normal = np.cross(tips[:,1]-tips[:,0],tips[:,2]-tips[:,0])
        assert v[:4,2].mean()>v[4:,2].mean() and normal[:,2].sum()>0
    old_position, old_v, old_m = values(before)
    position, volume, masses = values(after)
    assert np.array_equal(position[:,[0,2]],old_position[:,[0,2]])
    assert max(abs(volume-old_v)) < 1e-8 and max(abs(masses-old_m)) < 1e-8
    old_y, old_displacement = curve(old_position,old_v)
    y, displacement = curve(position,volume)
    assert np.array_equal(old_y[:-1],y[:-1]) and max(abs(old_displacement-displacement)) < 1e-8
    mass, reserve = masses.sum(), displacement[-1]-masses.sum()
    surface = level_at(after,0.)
    assert abs(level_at(before,0.)-surface) < 1e-9
    assert abs(level_at(after,.8)-hover) < 1e-9 and abs(level_at(after,1.)-goal) < 1e-8

    def upwards_force(depth, command):
        return float(9.81*(np.interp(depth,y,displacement)-mass-command*reserve))

    at_old_limit = upwards_force(previous,1.)
    assert at_old_limit < -2500 and upwards_force(hover+10,1.) < -800
    assert abs(upwards_force(goal,1.)) < 1e-5
    bottom = min(mesh(p)[0][:,1].min() for p in after.values() if p.get('id')=='701')
    hover_test = exercise(y,displacement,bottom,mass,surface,0.,.8,150)
    from_hover = exercise(y,displacement,bottom,mass,hover,.8,1.,30)
    deeper_test = exercise(y,displacement,bottom,mass,previous,.9992,1.,20)
    assert abs(hover_test[-1]['water_plane_y']-hover)<.04 and abs(hover_test[-1]['downward_speed'])<.003
    assert from_hover[2]['water_plane_y']>previous+3
    assert deeper_test[1]['water_plane_y']>previous+3
    return dict(part_count=len(after), moved_pivots=moved, max_world_vertex_change_m=max(shifts), mass_t=float(mass),
                waterline_y_m=surface, hover_80_y_m=hover, previous_full_saturation_y_m=previous,
                new_full_saturation_y_m=goal, prior_hud_range_from_hover_m=2*(previous-hover),
                calibrated_hud_range_from_hover_m=2*(goal-hover),
                force_up_at_previous_full_depth_kN=at_old_limit,
                buoyancy_center_y_delta_m=float(np.average(position[:,1],weights=volume)-
                                                np.average(old_position[:,1],weights=old_v)),
                offline_flat_water_results={'80_from_surface':hover_test,'100_from_80':from_hover,
                                            '100_from_old_saturation_depth':deeper_test}, game_runtime_test=False)


def install(original_hash, report):
    assert digest(LIVE) == original_hash
    target = SAVES / NAME
    if not target.exists():
        with NamedTemporaryFile(dir=SAVES, prefix='ssn688_', suffix='.tmp', delete=False) as f:
            staging = Path(f.name)
            f.write(OUTPUT.read_bytes())
        try:
            assert digest(staging) == digest(OUTPUT) and digest(LIVE) == original_hash
            os.rename(staging,target)
        finally:
            staging.unlink(missing_ok=True)
    assert digest(target)==digest(OUTPUT)
    folder = ROOT/'outputs/Los_Angeles_I_V6_9'
    folder.mkdir(exist_ok=True,parents=True)
    verification = folder/'verification.json'
    verification.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    archive = folder/'Los_Angeles_I_V6_9_Delivery.zip'
    members = {NAME:target,'Original/'+LIVE.name:INPUT,'verification.json':verification,
               'Build/'+Path(__file__).name:Path(__file__)}
    hashes = {k:digest(v) for k,v in members.items()}
    with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=7) as pack:
        for name, path in members.items():
            pack.write(path,name)
        pack.writestr('manifest.json',json.dumps({'source':str(LIVE),'installed':str(target),'hashes':hashes},indent=2))
    with ZipFile(archive) as pack:
        assert pack.testzip() is None and all(sha256(pack.read(k)).hexdigest()==v for k,v in hashes.items())
    print(target, digest(target), archive, sep='\n')


def main():
    initial_hash=digest(INPUT)
    assert digest(LIVE) == initial_hash
    before=ET.parse(INPUT).find('ship')
    moved, hover, previous, goal = retune(ET.parse(INPUT),map_parts(before))
    report=check(before,ET.parse(OUTPUT).find('ship'),moved,hover,previous,goal)
    report.update(input_sha256=initial_hash,output_sha256=digest(OUTPUT))
    print(json.dumps({k:v for k,v in report.items() if k!='offline_flat_water_results'},indent=2))
    install(initial_hash,report)


if __name__=='__main__':
    main()
