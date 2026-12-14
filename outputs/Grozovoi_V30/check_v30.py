from build_v30 import (BASE, MODEL, D, DESCRIPTION, MAIN, HULL_FITTINGS, BOLLARD, N, R, S, V,
                       ET, json, np, native_meshes, previous_build, deck_heights)
import check_v29 as previous_check
from build_v29 import A

report = json.loads((D/'Build.json').read_text('utf-8'))
before_ship, before, before_groups = R.read(BASE)
ship, parts, groups = R.read(MODEL)
S.STOCK.update(native_meshes())


def geometry():
    previous_check.report = report
    previous_check.parts = parts
    previous_check.groups = groups
    stock = {i for r in report['rails'] for i in r['ids']}
    previous_check.g0 = {k:[i for i in ids if i not in stock] for k,ids in groups.items()}
    stats = previous_check.report_geometry()
    assert .004 < min(stats['shoe_penetration_m']) <= max(stats['shoe_penetration_m']) < .055
    assert min(stats['centerline_inboard_m']) > .06
    assert min(stats['obstruction_centerline_clearance_m']) > .045
    assert min(stats['obstruction_sampled_mesh_clearance_m']) > .015
    assert max(stats['end_foot_gap_m']) < .001
    assert max(stats['end_tip_distance_m']) < .034
    assert max(stats['joint_rail_point_to_neighbor_surface_m']) < .011
    return {key: {'minimum':float(np.min(row)), 'maximum':float(np.max(row)), 'samples':len(row)}
            for key,row in stats.items()}


def bollard_geometry():
    floor = V.cat(parts,groups['Deck'])[:,:,[1,0,2]]
    local = S.STOCK[BOLLARD][0]
    base = np.abs(local[:,1]-local[:,1].min())<.0001
    results = []
    for item in report['bollards']:
        part = parts[item['id']]
        nodes, faces = S.actual(part)
        deck_contact = deck_heights(floor,nodes[base][:,[0,2]])-nodes[base,1]
        assert np.isfinite(deck_contact).all() and .008 < deck_contact.min() <= deck_contact.max() < .034
        sign = int(np.sign(item['original_station'][0]))
        run = next(r for r in report['updated_runs'] if r['side']==sign)
        nearby = [i for i in run['ids']
                  if previous_check.level_pair(parts[i],-1)[0,2] < nodes[:,2].max()+.12
                  and previous_check.level_pair(parts[i],1)[0,2] > nodes[:,2].min()-.12]
        rail = np.concatenate([v[f] for v,f in (S.actual(parts[i]) for i in nearby)])
        # Sample native surfaces, with a separate lateral bound based on the actual
        # rail geometry at these bollards' stations.
        probe = np.vstack([nodes,nodes[faces].mean(axis=1)])
        gap = float(A.H.distance(probe,rail).min())
        route = np.array(run['nodes'])
        lx = np.interp(probe[:,2],route[:,2],route[:,0])
        axis_separation = float(((lx-probe[:,0])*sign).min())
        assert gap > .024 and axis_separation > .05
        assert abs(previous_check.vector(part,'position')[2]-item['original_station'][2]) < 1e-6
        results.append({'id':item['id'],'native_id':part.get('id'),
                        'base_embed_min_m':float(deck_contact.min()),
                        'base_embed_max_m':float(deck_contact.max()),
                        'rail_mesh_sampled_clearance_m':gap, 'rail_axis_side_separation_m':axis_separation,
                        'inboard_shift_m':item['inboard_shift_m']})
    return results


def check():
    assert S.digest(BASE) == report['input_sha256'] and S.digest(MODEL) == report['sha256']
    removed, added = set(report['removed']), set(report['added'])
    assert before.keys()-parts.keys() == removed and parts.keys()-before.keys() == added
    removed_rails = {i for r in report['old_foredeck_runs'] for i in r['ids']}
    added_rails = {i for r in report['updated_runs'] for i in r['ids']}
    removed_bollards = {i for b in report['bollards'] for i in b['replaces']}
    added_bollards = {b['id'] for b in report['bollards']}
    assert removed == removed_rails | removed_bollards and added == added_rails | added_bollards
    assert len(removed_bollards)==20 and len(added_bollards)==4
    assert all(800 <= int(before[i].get('id')) <= 807 for i in removed_rails)
    assert all(800 <= int(parts[i].get('id')) <= 807 for i in added_rails)
    assert all(parts[i].get('id') == BOLLARD for i in added_bollards)
    for i in before.keys() & parts.keys():
        assert ET.tostring(before[i]) == ET.tostring(parts[i]), i
    additions = {MAIN:sorted(added_rails), HULL_FITTINGS:sorted(added_bollards)}
    for name, ids in before_groups.items():
        assert groups[name] == [i for i in ids if i not in removed] + additions.get(name,[])
    assert ship.attrib == dict(before_ship.attrib,description=DESCRIPTION)
    for node in ship:
        if node.tag not in ('part','partGroups'):
            assert ET.tostring(node) == ET.tostring(before_ship.find(node.tag))
    for old,new in zip(before_ship.findall('./partGroups/group'),ship.findall('./partGroups/group')):
        assert {k:v for k,v in old.attrib.items() if k != 'ids'} == {k:v for k,v in new.attrib.items() if k != 'ids'}
    for run in report['updated_runs']:
        ends = [[previous_check.level_pair(parts[i],s)[0,2] for s in (-1,1)] for i in run['ids']]
        assert np.all(np.diff(ends,axis=1) > 0)
        for r0,r1 in zip(ends,ends[1:]):
            assert abs(r0[1]-r1[0]) < 1e-6
        for a,b in report['closed_openings_on_both_sides']:
            assert ends[0][0] < a < b < ends[-1][1]
    native_701 = [p for p in parts.values() if p.get('id') == '701']
    for part in native_701:
        v,_ = N.mesh(part)
        assert v[:4,2].mean() > v[4:,2].mean()
        assert previous_check.B.normal(v[N.F[:2]]).sum(0)[2] > 0
    result = {'sha256':report['sha256'], 'input_sha256':report['input_sha256'],
              'total_parts':len(parts), 'native_rails':sum(len(r['ids']) for r in report['rails']),
              'parts_saved_vs_v29':len(removed)-len(added), 'filled_decor_openings':4,
              'retained_runs':len(report['rails']) - len(report['updated_runs']),
              'untouched_original_parts':len(before)-len(removed),
              'verified_701_abcd_toward_bow':len(native_701), 'modified_701_seams':0,
              'geometry':geometry(), 'bollards':bollard_geometry(), 'in_game_checked':False}
    (D/'Verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')


if __name__=='__main__':
    check()

