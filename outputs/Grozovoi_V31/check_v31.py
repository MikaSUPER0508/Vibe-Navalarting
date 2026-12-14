from build_v31 import *
from build_v29 import B
from funnels_v28 import FLOOR, FLOOR_SLOPE


def check_crown(crown, parts):
    axis=crown['axis']
    center=np.array(crown['position_xu'])
    limit=crown['lip_level']
    wall=local(V.cat(parts,crown['base_wall_ids']),axis)
    baffles=V.cat(parts,crown['base_baffle_ids'])
    hub=crown['hub']
    branches=crown['radials']
    meshes={i:N.mesh(parts[i]) for i in hub+[r[k] for r in branches for k in ('radial','seat')]}
    assert len(hub)==8 and len(branches)==16 and len(meshes)==40
    max_gap=0.
    ring=np.array([rod_ends(parts[i]) for i in hub])
    ring_delta=np.linalg.norm(ring.reshape(-1,3)[:,None]-ring.reshape(-1,3)[None],axis=-1)
    assert np.all(np.sum(ring_delta < .001,axis=1)==2)
    for j in range(16):
        max_gap=max(max_gap,float(np.sort(ring_delta[j])[1]))
    seat_depth=[]
    covered_tip_points=0
    for r in branches:
        a,b=rod_ends(parts[r['radial']]),rod_ends(parts[r['seat']])
        distance=np.linalg.norm(a[:,None]-b[None],axis=-1)
        row,col=np.unravel_index(np.argmin(distance),distance.shape)
        max_gap=max(max_gap,float(distance[row,col]))
        root=a[1-row]
        edge=rod_ends(parts[r['hub_edge']])
        t=r['hub_fraction']
        max_gap=max(max_gap,min(float(np.linalg.norm(root-((1-t)*e[0]+t*e[1])))
                                for e in (edge,edge[::-1])))
        end_ring=local(meshes[r['seat']][0][(1-col)*24:(2-col)*24],axis)
        # Check every point on the end ring against both sides of the cowl.
        dep=[]
        for q in end_ring:
            delta=q[[0,2]]-center
            rad=float(np.linalg.norm(delta))
            inner,outer=shell_hits(wall,q[1],center,delta/rad)
            dep.append((rad-inner,outer-rad))
        dep=np.array(dep)
        assert np.min(dep[:,1])>.003,(r,dep.min(0))
        assert np.max(dep[:,0])>.010 and np.min(dep[:,0])>-.010,(r,dep.min(0))
        covered_tip_points+=int(np.sum(dep[:,0]>.001))
        seat_depth.extend(dep.tolist())
    assert max_gap<.001,max_gap

    min_exterior=float('inf')
    min_divider=float('inf')
    pieces=[]
    for i,(v,f) in meshes.items():
        assert parts[i].get('id')=='0' and parts[i].get('ignorePhysics')=='true'
        triangles=v[f]
        probes=np.concatenate([v,triangles.mean(1), (triangles+np.roll(triangles,-1,axis=1)).reshape(-1,3)*.5])
        coord=local(probes,axis)
        assert coord[:,1].max() < limit-.020
        for q in np.unique(coord.round(7),axis=0):
            delta=q[[0,2]]-center
            rad=float(np.linalg.norm(delta))
            _,outer=shell_hits(wall,q[1],center,delta/rad)
            min_exterior=min(min_exterior,outer-rad)
        min_divider=min(min_divider,float(A.H.distance(probes,baffles).min()))
        pieces.append(triangles)
    assert min_exterior > .003, min_exterior
    assert min_divider > .017,min_divider
    full=np.concatenate(pieces+[baffles,V.cat(parts,crown['base_wall_ids']+crown['base_floor_ids'])])
    shear=local(full,axis)
    shear[:,:,1]=full[:,:,1]-FLOOR_SLOPE*shear[:,:,2]
    open_seats=[]
    for side in (-1,1):
        for low,high in [(-1.63,-1.04),(-.57,.65),(1.14,1.66)]:
            hits=0
            for x in side*np.array([.35,.5,.68,.81]):
                for u in np.linspace(low,high,11):
                    z=N.ray_hits([x,13.22,u],[0,-1,0],shear)
                    hits+=abs(13.22-min(z,default=np.inf)-FLOOR)<=.002
            open_seats.append(int(hits))
    assert min(open_seats)>=27,open_seats
    return {'native_rods':len(meshes),'hub_and_elbow_max_join_error_m':max_gap,
            'minimum_wall_exterior_clearance_m':min_exterior,
            'minimum_divider_clearance_m':min_divider,'closed_flues':0,
            'floor_probes_by_cell':open_seats,'outer_end_ring_samples':len(seat_depth),
            'end_ring_points_embedded':covered_tip_points}


def check():
    report=json.loads((D/'Build.json').read_text('utf-8'))
    before_ship,before,old_groups=R.read(BASE)
    ship,parts,groups=R.read(MODEL)
    assert S.digest(BASE)==report['input_sha256'] and S.digest(MODEL)==report['sha256']
    assert S.digest(A.OBJ)==report['obj_sha256'] and S.digest(REF)==report['petro_sha256']
    removed,added=set(report['removed']),set(report['added'])
    assert before.keys()-parts.keys()==removed and parts.keys()-before.keys()==added
    assert removed=={i for c in report['crowns'].values() for i in c['old_bars']}
    assert len(removed)==16 and len(added)==80
    for i in before.keys() & parts.keys():
        assert ET.tostring(before[i])==ET.tostring(parts[i]),i
    for g,old in old_groups.items():
        assert groups[g]==[i for i in old if i not in removed]+(sorted(added) if g==GROUP else [])
    assert ship.attrib==dict(before_ship.attrib,description=DESCRIPTION)
    for node in ship:
        if node.tag not in ('part','partGroups'):
            assert ET.tostring(node)==ET.tostring(before_ship.find(node.tag))
    for old,new in zip(before_ship.findall('./partGroups/group'),ship.findall('./partGroups/group')):
        assert {k:v for k,v in old.attrib.items() if k!='ids'}=={k:v for k,v in new.attrib.items() if k!='ids'}
    native_701=[p for p in parts.values() if p.get('id')=='701']
    for p in native_701:
        v,_=N.mesh(p)
        assert v[:4,2].mean()>v[4:,2].mean() and B.normal(v[N.F[:2]]).sum(0)[2]>0
    results={'sha256':report['sha256'],'input_sha256':report['input_sha256'],
             'obj_sha256':report['obj_sha256'],'petro_sha256':report['petro_sha256'],
             'total_parts':len(parts),'front_and_aft':{},'in_game_checked':False,
             'changed_701_seams':0,'native_701_forward':len(native_701)}
    for name,crown in report['crowns'].items():
        results['front_and_aft'][name]=check_crown(crown,parts)
        print(name,results['front_and_aft'][name],flush=True)
    (D/'Verification.json').write_text(json.dumps(results,indent=2),encoding='utf-8')


if __name__=='__main__':
    check()

