from build_v29 import *
from collections import defaultdict

report = json.loads((D / 'Build.json').read_text('utf-8'))
_, before, g0 = R.read(BASE)
_, parts, groups = R.read(MODEL)
S.STOCK.update(read_prefabs())


def vector(part, tag):
    return np.array([float(part.find(tag).get(c)) for c in 'xyz'])


def rail_world(part, q):
    return (np.asarray(q) * vector(part, 'scale')) @ N.rotation(part.find('rotation')).T + vector(part, 'position')


def level_pair(part, side):
    code = int(part.get('id'))
    low = code >= 808
    half = NOMINAL[(code-800)%8]/2
    return rail_world(part, [(0.,y,side*half) for y in ((0.,.3,.65,.7) if low else (0.,.3,.65,1.,1.05))])


def report_geometry():
    floors = {MAIN: V.cat(parts, groups['Deck']), UPPER: V.cat(parts, T.v26['aft']['floor'])}
    obstacles = V.cat(parts, [i for i in g0[UPPER] + g0['Hull Fittings'] if i in parts])
    stats = defaultdict(list)
    for run in report['rails']:
        name = run['support']
        upper = name == UPPER
        deck = floors[name]
        nominal_stations, actual_stations = run['span'], []
        rail_meshes = []
        heights = []
        for i in run['ids']:
            part = parts[i]
            assert part.get('ignorePhysics') == 'true' and part.find('armor').get('value') == '5'
            code = int(part.get('id'))
            assert 800 <= code < 816 and (code >= 808) == upper and i in groups[name]
            local = S.STOCK[part.get('id')][0]
            feet = np.unique(local[np.abs(local[:,1])<1e-5].round(6),axis=0)
            foot_world = rail_world(part, feet)
            foot_top = exterior(foot_world[:,[0,2]],deck[:,:,[1,0,2]],1.)
            heights.extend(foot_top - foot_world[:,1])
            code_index = (code-800)%8
            half = NOMINAL[code_index]/2
            z_probe = np.linspace(-half,half,max(5,int(np.ceil(2*half/.10))+1))
            # Center points along the longitudinal members and all posts.
            levels = [.3,.65] if upper else [.3,.65,1.]
            members = np.array([(0,y,z) for y in levels for z in z_probe])
            n = BAYS[code_index] + 1
            posts = np.array([(0,y,z) for y in np.linspace(.07,.7 if upper else 1.05,15)
                              for z in np.linspace(-half,half,n)])
            probes = rail_world(part, np.vstack((members,posts)))
            v,f = S.actual(part)
            rail_meshes.append((v,f))
            rails_top = exterior(probes[:,[0,2]],deck[:,:,[1,0,2]],1.)
            assert np.min(probes[:,1]-rails_top)>.024
            p0,p1=level_pair(part,-1)[0],level_pair(part,1)[0]
            actual_stations.extend([p0[2],p1[2]])
            edge = np.array([seat_func(deck,run['side'],0.)(z)[0]
                               for z in np.linspace(p0[2],p1[2],max(5,int(np.ceil((p1[2]-p0[2])/.12))+1))])
            actual = np.linspace(p0[0],p1[0],len(edge))
            stats['centerline_inboard_m'].append(float(((edge-actual)*run['side']).min()))
            lo, hi = v.min(0)-.35, v.max(0)+.35
            spot = obstacles[np.all((obstacles.min(1) <= hi) & (obstacles.max(1) >= lo),axis=1)]
            if len(spot):
                live = probes[probes[:,1]>(5.989 if upper else -np.inf)]
                gap = min((float(A.H.distance(live[j:j+128],spot).min()) for j in range(0,len(live),128)),default=1.)
                stats['obstruction_centerline_clearance_m'].append(gap)
                # Inspect the stock profiles as well as their axes. The short
                # aft parts are on the floor above its side wrap.
                surfaces = np.vstack([v, v[f].mean(axis=1)])
                deck_height = exterior(surfaces[:,[0,2]],deck[:,:,[1,0,2]],1.)
                limit = 5.989 if upper else -np.inf
                visible = surfaces[(surfaces[:,1] > limit) & (surfaces[:,1] > deck_height+.021)]
                mesh_gap = min((float(A.H.distance(visible[j:j+128],spot).min())
                               for j in range(0,len(visible),128)),default=1.)
                stats['obstruction_sampled_mesh_clearance_m'].append(mesh_gap)
        # Neighboring native parts meet at an end post. Check each crossbar center
        # against the neighboring end post envelope, including different pitch.
        joint_bottom, joint_tip, paired = [], [], []
        for a,b in zip(run['ids'],run['ids'][1:]):
            pa,pb=parts[a],parts[b]
            left,right=level_pair(pa,1),level_pair(pb,-1)
            joint_bottom.append(float(np.linalg.norm(left[0]-right[0])))
            joint_tip.append(float(np.linalg.norm(left[-1]-right[-1])))
            lv,lf=S.actual(pa)
            rv,rf=S.actual(pb)
            paired.extend(A.H.distance(left[1:-1],rv[rf]).tolist())
            paired.extend(A.H.distance(right[1:-1],lv[lf]).tolist())
        print(name,run['side'],nominal_stations,'feet',np.round([min(heights),max(heights)],5),
              'joint',np.round([max(joint_bottom,default=0),max(joint_tip,default=0),max(paired,default=0)],5),flush=True)
        assert np.max(np.abs(np.array([min(actual_stations),max(actual_stations)])-nominal_stations))<1e-5
        stats['shoe_penetration_m'].extend(heights)
        stats['end_foot_gap_m'].extend(joint_bottom)
        stats['end_tip_distance_m'].extend(joint_tip)
        stats['joint_rail_point_to_neighbor_surface_m'].extend(paired)
    for k,row in stats.items():
        print(k,len(row),np.min(row),np.max(row),flush=True)
    return stats


def check():
    assert S.digest(BASE) == report['input_sha256'] and S.digest(MODEL) == report['sha256']
    removed, added = set(report['removed']), set(report['added'])
    assert before.keys()-parts.keys() == removed and parts.keys()-before.keys() == added
    assert {i for run in report['rails'] for i in run['ids']} == added
    assert {i for run in rail_source() for i in run['post_ids'] + run['rails']} == removed
    assert len(before)-len(parts) == len(removed)-len(added)
    for i in before.keys() & parts.keys():
        assert ET.tostring(before[i]) == ET.tostring(parts[i]), i
    for name, ids in g0.items():
        extra = [i for run in report['rails'] if run['support'] == name for i in run['ids']]
        assert groups[name] == [i for i in ids if i not in removed] + extra, name
    old_root, new_root = (ET.parse(p).getroot() for p in (BASE,MODEL))
    old_ship, new_ship = (p.find('ship') for p in (old_root,new_root))
    attrs=dict(old_ship.attrib)
    attrs['description']=DESCRIPTION
    assert new_ship.attrib == attrs
    for node in new_ship:
        if node.tag not in ('part','partGroups'):
            assert ET.tostring(node) == ET.tostring(old_ship.find(node.tag))
    for group_before, group_after in zip(old_ship.findall('./partGroups/group'),new_ship.findall('./partGroups/group')):
        assert {k:v for k,v in group_before.attrib.items() if k not in ('ids','primary')} == {
            k:v for k,v in group_after.attrib.items() if k not in ('ids','primary')}
        assert int(group_after.get('primary')) in groups[group_after.get('name')]
    native_701 = [p for p in parts.values() if p.get('id') == '701']
    for part in native_701:
        v, f = N.mesh(part)
        assert v[:4,2].mean() > v[4:,2].mean() and B.normal(v[N.F[:2]]).sum(0)[2] > 0, part.get('instanceId')
    stats = report_geometry()
    assert min(stats['shoe_penetration_m']) > .004
    assert max(stats['shoe_penetration_m']) < .055
    assert min(stats['centerline_inboard_m']) > .06
    assert min(stats['obstruction_centerline_clearance_m']) > .045
    assert min(stats['obstruction_sampled_mesh_clearance_m']) > .015
    assert max(stats['end_foot_gap_m']) < .001
    assert max(stats['end_tip_distance_m']) < .032
    assert max(stats['joint_rail_point_to_neighbor_surface_m']) < .010
    results = {'sha256': S.digest(MODEL), 'input_sha256': S.digest(BASE),
               'total_parts': len(parts), 'original_rails': len(removed),
               'native_rails': len(added), 'parts_saved': len(removed)-len(added),
               'unchanged_parts': len(parts)-len(added), 'preserved_breaks': len(report['rails']),
               'native_701_abcd_toward_bow': len(native_701), 'modified_701_seams': 0,
               'geometry': {key: {'min': float(np.min(values)), 'max': float(np.max(values)), 'samples': len(values)} for key,values in stats.items()},
               'in_game_checked': False}
    (D / 'Verification.json').write_text(json.dumps(results,indent=2),encoding='utf-8')


if __name__=='__main__':
    check()

