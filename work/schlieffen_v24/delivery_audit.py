"""Audit the assembled XML. Reuse branch proofs only for identical saved geometry."""
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from shapely import union_all
from shapely.geometry import MultiPoint, Polygon, box

from assemble import inspect, member, sha, signature
from finish_ship import curved_wall, envelope, xyz
from v24_common import mesh, volume, w
from native_geometry import rotation


def load_json(name):
    return json.loads((w/name).read_text(encoding='utf-8'))


def toolkit(name, script):
    spec = importlib.util.spec_from_file_location(name, script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def not_geometry(part):
    return (part.attrib, [signature(c) for c in part
                         if c.tag not in ('position','scale','rotation','vertexData','data')])


def same_mesh(saved, reference):
    if signature(saved) == signature(reference):
        return True
    if saved.get('id') not in ('0','701') or not_geometry(saved) != not_geometry(reference):
        return False
    va,fa = mesh(saved)
    vb,fb = mesh(reference)
    return np.array_equal(fa,fb) and np.max(np.linalg.norm(va-vb,axis=1)) < 1.e-8


def floor_shape(part):
    return MultiPoint(mesh(part)[0][:, [0,2]]).convex_hull


def measure(model):
    tr, ship, parts, groups = inspect(model)
    oldtr, original, base, oldgroups = inspect(w/'live_V23_e57be156349b.na')
    sha_model = sha(model)
    report = dict(sha256=sha_model, latest_input_sha256=sha(w/'live_V23_e57be156349b.na'),
                  count=len(parts), input_count=len(base), native_types=dict(Counter(p.get('id') for p in parts.values())),
                  game_load_verified=False)
    assert tr.getroot().attrib == oldtr.getroot().attrib and set(groups) == set(oldgroups)
    assert ship.attrib == dict(original.attrib, description=original.get('description').replace('V23','V24',1))
    protected = [3,40,1417,1418,42,12391]
    assert all(signature(parts[i]) == signature(base[i]) for i in protected)
    assert 12388 not in parts
    report['protected_instances'] = protected
    report['user_deletion_verified'] = 12388
    report['groups'] = {}
    for k, group in groups.items():
        mem = member(group)
        assert len(mem) == len(set(mem)) and set(mem) <= parts.keys()
        assert int(group.get('primary')) in mem and group.get('name') == oldgroups[k].get('name')
        report['groups'][k] = dict(name=group.get('name'), members=len(mem), primary=int(group.get('primary')))

    before_only = sorted(base.keys() - parts.keys())
    added = sorted(parts.keys() - base.keys())
    changed = sorted(i for i in parts.keys() & base.keys() if signature(parts[i]) != signature(base[i]))
    report['change_inventory'] = dict(added=added, removed=before_only, changed=changed)
    forward, separation, volume_min, degenerate = [], [], [], []
    for i,p in parts.items():
        if p.get('id') != '701':
            continue
        v,f = mesh(p)
        t = v[f[:2]]
        normals = np.cross(t[:,1]-t[:,0], t[:,2]-t[:,0])
        normal = normals.sum(0)
        signed_volume = volume(v,f)
        gap = v[:4,2].mean()-v[4:,2].mean()
        assert np.min(normals[:,2]) >= -1.e-14 and normal[2] > 0 and gap > 0 and signed_volume > 0, i
        forward.append(normal[2]/np.linalg.norm(normal))
        separation.append(gap)
        volume_min.append(signed_volume)
        if len(np.unique(v.round(7),axis=0))<8:
            degenerate.append(i)
            assert i in base and signature(p) == signature(base[i]), i
    report['all_701'] = dict(count=len(forward), minimum_unit_cap_normal_z=min(forward),
                             minimum_face_mean_dz_m=min(separation), minimum_signed_volume_m3=min(volume_min),
                             inherited_pieces_with_coincident_corners=sorted(degenerate), failures=[])

    upper = load_json('upper/report.json')
    upper_ref = inspect(w/'upper/upper_live.na')[2]
    floors = load_json('upper/floors_finish.json')
    floor_ref = inspect(w/'upper/floors_finish.na')[2]
    assert sha(w/'upper/floors_finish.na') == floors['output_sha256']
    for i in floors['edited_instances']:
        assert same_mesh(parts[i], floor_ref[i]), ('floor integration', i)
    assert not (set(floors['removed_instances']) & parts.keys())
    centred = [i for i in upper['centered'] if i in parts]
    for i in centred:
        assert float(parts[i].find('position').get('x')) == 0, ('pivot', i)
    joint = floors['sample_41']['replacement_join_instance']
    overlap = floor_shape(parts[41]).intersection(floor_shape(parts[joint])).area
    assert overlap < 1.e-10
    report['upper_floors'] = {k:floors[k] for k in ('wood_net','structural_plate_net','wood_levels_m',
                             'maximum_join_vertex_3d_gap_m','join_vertex_pairs_including_top_and_bottom','sample_41')}
    report['upper_floors'].update(centreline_reference_parts_at_zero=centred, final_41_overlap_m2=overlap,
                                  floor_branch_sha256=floors['output_sha256'])
    centred_spans = [i for i in member(groups['0']) if parts[i].get('id') == '701' and envelope(parts[i])]
    assert all(xyz(parts[i], 'position')[0] == 0 for i in centred_spans)
    report['upper_floors']['centreline_spanning_701_with_zero_pivot'] = centred_spans
    sys.path.insert(0, str(w/'upper'))
    from clearance import check as stair_clearance
    flights = stair_clearance(model)
    for i, row in flights.items():
        assert not row['clearance'] and all(row['landings'][key] for key in ('head','foot')), (i,row)
        assert signature(parts[i]) == signature(upper_ref[i]), i
    report['stairs'] = dict(types=dict(Counter(parts[i].get('id') for i in flights)), flights=flights,
                           sample_stations_per_flight=19, overhead_levels_per_station=4)
    roles = upper['roles']
    actual_seats = []
    for body, base_ids, clip in [
        (range(30090,30099), roles['蓝黑共边底座'], box(-10,31.695,10,40)),
        (range(12347,12350), roles['蓝黑共边塔面'], None)]:
        a=union_all([floor_shape(parts[i]) for i in body])
        b=union_all([floor_shape(parts[i]) for i in base_ids])
        if clip is not None:
            a=a.intersection(clip)
        difference=a.symmetric_difference(b).area
        assert difference < .00015, difference
        actual_seats.append(difference)
    round_ids=[r[1] for r in upper['round_parts']]
    assert all(parts[i].get('id') == '0' for i in round_ids)
    ribs = roles['原版穿孔加强筋']
    assert all(parts[i].get('id') in ('969','970','972') for i in ribs)
    report['tower'] = dict(mating_footprint_difference_m2=actual_seats, stock_stiffeners=len(ribs),
                           smooth_round_bases_and_floors=round_ids, top_rail_wall_parts=len(roles['顶部平台闭合围板']))
    gauge = toolkit('guard_gauge_v24', w/'bulwark/fit.py').verify(model)
    assert gauge['max_shared_corner_error_m'] <= .001 and gauge['max_target_error_m'] <= .001
    report['bulwark']={k:gauge[k] for k in ('gauge_m','skin_normal_ray_range_m','changed_701','shared_comparisons',
                                     'max_shared_corner_error_m','native_curved_guard_ids','groups')}
    with np.load(w.parent/'工作07_5000/funnels/stock.npz') as library:
        curved = {i:curved_wall(p,library)[1] for i,p in parts.items() if p.get('id') == '1557'}
    assert len(curved) == 12 and all(abs(x-gauge['gauge_m'])<.00005 for x in curved.values())
    report['bulwark']['all_stock_arc_normal_gauges_m'] = curved
    report['all_separate_stock_rails'] = dict(Counter(p.get('id') for p in parts.values()
                                              if 1293 <= int(p.get('id')) <= 1312))
    assert set(report['all_separate_stock_rails']) == {'1293','1294','1295'}

    funnel = load_json('funnels/validation.json')
    funnel_ref = inspect(w/'funnels/funnels.na')[2]
    assert sha(w/'funnels/funnels.na') == funnel['output_sha256']
    stock = np.load(w/'funnels/stock.npz')['1148'].reshape(-1,3)
    ring = stock[(stock[:,1]>.45)&(np.linalg.norm(stock[:,[0,2]],axis=1)<.47)]
    vents = {i for i,p in parts.items() if p.get('id') == '1148' and 43000<=i<=43328}
    affected = set(funnel['modified_cowl_ids']) | set(funnel['added_ids']) | vents
    assert all(same_mesh(parts[i],funnel_ref[i]) for i in affected)
    assert not set(funnel['removed_ids']) & parts.keys()
    lids = union_all([floor_shape(parts[i]) for i in funnel['modified_cowl_ids']],grid_size=.00001)
    bore_areas = []
    for i in vents:
        p=parts[i]
        vertices = (ring * xyz(p,'scale')) @ rotation(p.find('rotation')).T + xyz(p,'position')
        bore_areas.append(MultiPoint(vertices[:,[0,2]]).convex_hull.intersection(lids).area)
    assert len(vents) == 34 and max(bore_areas)<1.e-7
    report['funnels']=dict(verified_model_instances=len(affected), open_vents=len(vents), max_vent_overlap_m2=max(bore_areas),
                           edited_cowl_seam_m=funnel['edited_cowl_seam_m'], branch_sha256=funnel['output_sha256'])
    report['bow_branch'] = {k:v for k,v in load_json('bow/validation.json').items()
                            if k in ('old_green_region_parts','new_green_region_parts','lower_shell_added')}
    assert all(i in parts for i in range(41000,41008))

    deck = load_json('gun_deck/integration_verify.json')
    rims = load_json('gun_deck/integration_build.json')['rim_ids']
    sys.path.insert(0,str(w/'gun_deck'))
    platform = toolkit('casemate_final_geometry',w/'gun_deck/verify.py')
    shell = platform.support_surface(ship,parts)
    rim_vertices = {i:mesh(parts[i])[0] for i in rims}
    contact = {i:platform.support_check(v,shell) for i,v in rim_vertices.items()}
    assert len(contact) == 46
    for i, c in contact.items():
        assert parts[i].get('ignorePhysics') == 'true' and i in member(groups['5'])
        assert c['supporting_parts'] and c['outside_20um_xy_m2'] <= 1.e-12, (i,c)
    links = [np.linalg.norm(rim_vertices[q['first']][:4] - rim_vertices[q['second']][4:],axis=1).max()
             for q in deck['joint_details']]
    assert len(links) == 40 and max(links) <= .001
    deck_additions = []
    for key in ('3','4'):
        for i in member(groups[key]):
            g = mesh(parts[i])
            if g is None:
                continue
            lo,hi = g[0].min(0),g[0].max(0)
            for za,zb,ya,yb in [(49.93,87.06,5.38,5.51),(-116.7,-80.01,3.05,3.10)]:
                if min(hi[2],zb)-max(lo[2],za) > .00005 and lo[1]>=ya and hi[1]<=yb:
                    deck_additions.append(i)
    assert not deck_additions
    report['casemate_level_platforms'] = dict(rim_count=len(contact), actual_cap_links=len(links),
            max_cap_vertex_m=max(links), max_support_vertical_m=max(c['max_vertical_m'] for c in contact.values()),
            finish_panels=deck_additions)

    crane_dir = str(w/'crane')
    sys.path.insert(0, crane_dir)
    crane = toolkit('crane_final_check',w/'crane/build.py')
    # Check the original stage edit and use the actual final local scene as the collision context.
    crane_result,_ = crane.validate(w/'stage_core_gun.na',w/'stage_gun_cranes.na',model)
    crane_ref = inspect(w/'stage_gun_cranes.na')[2]
    assert all(signature(parts[i])==signature(crane_ref[i]) for i in crane.NEW)
    assert not set(crane.OLD) & parts.keys() and crane_result['context_sha256']==sha_model
    report['cranes'] = {k:crane_result[k] for k in ('stock_part','removed_ids','added_ids','cranes','minimum_transverse_separation_m')}
    return report


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('model',type=Path)
    ap.add_argument('out',type=Path)
    args=ap.parse_args()
    report=measure(args.model)
    args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(report['count'], report['all_701']['count'], report['tower'], report['all_separate_stock_rails'])
