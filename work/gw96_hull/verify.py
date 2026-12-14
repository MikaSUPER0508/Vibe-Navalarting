from collections import Counter, defaultdict
from itertools import combinations
import json
import math
import xml.etree.ElementTree as ET

from build import D, F, JAC, JAC_SIGN, MODEL, OUT, SOURCE, fan, native, normals, outward_faces, sha, unit
from preview import montage, np
from survey import load_obj
import trimesh


def f32_world(part):
    assert np.array_equal(native.rotation(part.find('rotation')),np.eye(3))
    assert all(float(part.find('scale').get(k))==1 for k in 'xyz')
    data = part.find('vertexData')
    local = np.array([[float(data.get(k+a)) for a in 'xyz'] for k in native.PRE],np.float32)
    pos = np.array([float(part.find('position').get(a)) for a in 'xyz'],np.float32)
    return (local+pos).astype(float)


def samples(triangles):
    barycentric = np.array([(i/8,j/8,(8-i-j)/8) for i in range(9) for j in range(9-i)])
    return (barycentric @ triangles).reshape(-1,3)


def surface_nearest(reference,sample):
    mesh = trimesh.Trimesh(reference.reshape(-1,3), np.arange(reference.size//3).reshape(-1,3),process=False)
    distances = np.concatenate([trimesh.proximity.closest_point(mesh,sample[i:i+2000])[1]
                                for i in range(0,len(sample),2000)])
    return {'samples':len(distances),'p95_m':float(np.percentile(distances,95)),
            'p99_m':float(np.percentile(distances,99)),'max_m':float(distances.max()),
            'worst_world_xyz':sample[distances.argmax()].tolist()}


def seam_readback(records, worlds, source_vertices, oriented, incidence):
    observed = defaultdict(list)
    inner_observed = defaultdict(list)
    faces_by_source = defaultdict(list)
    for record, v in zip(records,worlds):
        mapped = F[record['outer_triangles']]
        index = np.unique(mapped)
        source = record['source']
        q = source_vertices[oriented[source]]
        order = record['order']
        for pt in q:
            dist = np.linalg.norm(v[index]-pt,axis=1)
            if dist.min()<1e-4:
                j = index[dist.argmin()]
                observed[tuple(pt)].append(v[j])
                inner_observed[tuple(pt)].append(v[order.index(order[j]^4)])
        faces_by_source[source].append(v[mapped])
    pair_distances = [math.dist(a,b) for pts in observed.values() for a,b in combinations(pts,2)]
    inner_distances = [math.dist(a,b) for pts in inner_observed.values() for a,b in combinations(pts,2)]
    edge_diffs = []
    for (a,b),owners in incidence.items():
        if len(owners)!=2:
            continue
        A,B=source_vertices[[a,b]]
        stations=np.linspace(A,B,9)
        projected = []
        for owner,_ in owners:
            tris=np.concatenate(faces_by_source[owner])
            points = np.repeat(stations,len(tris),axis=0)
            q = trimesh.triangles.closest_point(np.tile(tris,(len(stations),1,1)),points)
            idx=np.argmin(np.linalg.norm(q-points,axis=1).reshape(len(stations),len(tris)),1)
            projected.append(q.reshape(len(stations),len(tris),3)[np.arange(len(stations)),idx])
        edge_diffs.extend(np.linalg.norm(projected[0]-projected[1],axis=1))
    return {'shared_corner_pairs':len(pair_distances),'max_corner_gap_m':max(pair_distances),
            'max_inner_corner_gap_m':max(inner_distances),
            'shared_edge_samples':len(edge_diffs),'max_edge_gap_m':max(edge_diffs),
            'corner_tolerance_m':.001}


def main():
    info = json.loads((D/'build.json').read_text(encoding='utf-8'))
    assert info['model_sha256']==sha(MODEL)
    ship = ET.parse(MODEL).getroot().find('ship')
    parts = ship.findall('part')
    ids = [int(p.get('instanceId')) for p in parts]
    assert 0 < len(ids) == len(set(ids)) == len(info['records']) <= 1200
    assert Counter(p.get('id') for p in parts)=={'701':len(parts)}
    memberships = [g.get('ids').split(',') for g in ship.findall('partGroups/group')]
    assert sorted(int(x) for m in memberships for x in m)==sorted(ids)
    assert all(g.get('primary') in members for g,members in zip(ship.findall('partGroups/group'),memberships))
    world = np.array([f32_world(p) for p in parts])
    decoded = np.array([native.mesh(p)[0] for p in parts])
    assert np.isfinite(world).all() and np.isfinite(decoded).all()
    readback_diff = np.linalg.norm(world-decoded,axis=2).max()
    assert readback_diff < .001
    outward = unit(normals(world[:,F[:2]]).sum(1))[:,2]
    dz = world[:,:4,2].mean(1)-world[:,4:,2].mean(1)
    assert (outward>0).all() and (dz>0).all()
    det = np.linalg.det(JAC @ world[:,None,:,:]) * JAC_SIGN
    suspect=np.where(det.min(1)<=0)[0]
    print('jacobian suspect',[(ids[i],float(det[i].min()),info['records'][i]['source']) for i in suspect[:40]],flush=True)
    assert len(suspect)==0
    volume = [native.volume(v,F) for v in world]
    assert min(volume)>1e-9
    area = np.linalg.norm(normals(world[:,F]),axis=2)/2
    assert area.min()>1e-9
    source_v, source_f = load_obj(SOURCE)
    source_v = np.array(source_v)
    oriented, incidence = outward_faces(source_v,source_f)
    src_tri = source_v[fan(oriented)]
    destination = np.concatenate([v[F[r['outer_triangles']]] for r,v in zip(info['records'],world)])
    seams = seam_readback(info['records'],world,source_v,oriented,incidence)
    assert max(seams['max_corner_gap_m'], seams['max_inner_corner_gap_m'], seams['max_edge_gap_m'])<=.001
    colors=np.repeat([[int(p.find('color').get('hex')[i:i+2],16) for i in (0,2,4)] for p in parts],len(F),axis=0)
    report = {'model':MODEL.name,'model_sha256':sha(MODEL),'source':SOURCE.name,'source_sha256':sha(SOURCE),
              'source_transform':info['source_transform'],'source_polygon_count':len(oriented),
              'source_open_edges':info['source_open_edges'],
              'total_parts':len(parts),'counts_by_group':info['counts'],'invalid_part_ids':0,
              'world_bounds_xyz_m':np.array([world.min((0,1)),world.max((0,1))]).tolist(),
              'source_bounds_xyz_m':np.array([source_v.min(0),source_v.max(0)]).tolist(),
              'min_forward_component_of_abcd_normal':float(outward.min()),
              'min_abcd_minus_i_iv_fore_mean_m':float(dz.min()),
              'min_701_volume_m3':min(volume),'min_701_triangle_area_m2':float(area.min()),
              'min_sampled_jacobian':float(det.min()),'nonpositive_sampled_jacobians_parts':[ids[i] for i in suspect],
              'max_single_vs_double_precision_decode_m':float(readback_diff),'seams':seams,
              'obj_to_final_outer_3d_sample':surface_nearest(destination,samples(src_tri)),
              'final_outer_to_obj_3d_sample':surface_nearest(src_tri,samples(destination)),
              'game_load_test':'not performed','game_physics_test':'not performed'}
    report['silhouette_intersection_over_union'] = montage([
        ('Source OBJ',src_tri,np.tile([141,155,162],(len(src_tri),1))),
        ('Final NA',world[:,F].reshape(-1,3,3),colors)],OUT/'GW96_Hull_Comparison.png')
    (OUT/'GW96_Hull_Verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True)


if __name__ == '__main__':
    main()
