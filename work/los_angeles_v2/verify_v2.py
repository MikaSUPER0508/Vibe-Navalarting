from collections import defaultdict
import json
import sys
import xml.etree.ElementTree as ET

import numpy as np

from build_v2 import HERE, OUT, BASELINE, digest, F, mesh, volume
from verify import jacobians


def decode(p):
    vertices, faces = mesh(p)
    def vec(node):
        return np.array([float(p.find(node).get(k)) for k in 'xyz'],dtype=np.float32)
    r,s = vec('rotation'),vec('scale')
    assert (r==0).all() and (s==1).all()
    coordinates = p.find('vertexData')
    local = np.array([[float(coordinates.get(prefix+axis)) for axis in 'xyz']
                      for prefix in ('a','b','c','d','i','ii','iii','iv')],dtype=np.float32)
    world = (local+vec('position')).astype(float)
    assert np.isfinite(world).all() and np.abs(world-vertices).max()<.000012
    return world


def shared_interfaces(targets, readback):
    corners = defaultdict(list)
    quads = defaultdict(list)
    for i,(pre,world) in enumerate(zip(targets,readback)):
        keys = [tuple(np.round(p,7)) for p in pre]
        for j,p in enumerate(keys):
            corners[p].append(world[j])
        for face in F.reshape(-1,2,3):
            a,b = map(set,face)
            ids = tuple(sorted(keys[j] for j in a|b))
            diag = tuple(sorted(keys[j] for j in a&b))
            cell = world[list(a|b)]
            n = np.cross(cell[1]-cell[0],cell[2]-cell[0])
            warp = abs(float(np.dot(cell[-1]-cell[0],n)))/max(np.linalg.norm(n),1e-12)
            quads[ids].append((i+1,diag,warp))
    distances = []
    for vertices in corners.values():
        if len(vertices)>1:
            a = np.array(vertices)
            distances.append(np.linalg.norm(a[:,None,:]-a[None,:,:],axis=2).max())
    paired = [a for a in quads.values() if len(a)==2]
    alternate = [(a[0],b[0],max(a[2],b[2])) for a,b in paired if a[1]!=b[1]]
    return dict(count=len(distances),max_snap_m=max(distances),paired_faces=len(paired),
                unequal_diagonal_faces=alternate,
                coincident_multi_faces=sum(len(x)>2 for x in quads.values()))


def mirror_check(world, pairs):
    expected_faces = {tuple(sorted(t)) for t in F}
    report = {}
    for name,(port,starboard) in pairs.items():
        err,winding_mismatch = 0.,0
        for a,b in zip(port,starboard):
            original = world[a-1]*[-1,1,1]
            other = world[b-1]
            distances = np.linalg.norm(original[:,None,:]-other[None,:,:],axis=2)
            mapping = distances.argmin(axis=1)
            assert len(np.unique(mapping))==8
            err = max(err,float(distances.min(axis=1).max()))
            winding_mismatch += ({tuple(sorted(mapping[t])) for t in F} != expected_faces)
        report[name] = dict(pair_count=len(port),max_mirror_distance_m=err,
                            mismatched_triangle_parts=winding_mismatch)
    return report


def main():
    result = OUT/'Los_Angeles_I_V2.na'
    build = json.loads((HERE/'build_v2.json').read_text())
    data = np.load(HERE/'v2_design.npz')
    ship = ET.parse(result).getroot().find('ship')
    parts = ship.findall('part')
    count = len(parts)
    assert 0<count<=1500 and count==build['count']==len(data['targets'])
    assert len({p.get('instanceId') for p in parts})==count and {p.get('id') for p in parts}=={'701'}
    world = np.array([decode(p) for p in parts])
    forward = world[:,:4,2].mean(1)-world[:,4:,2].mean(1)
    volumes = np.array([volume(p,F) for p in world])
    tri = world[:,F]
    area = np.linalg.norm(np.cross(tri[:,:,1]-tri[:,:,0],tri[:,:,2]-tri[:,:,0]),axis=2)/2
    jac = jacobians(world)
    assert np.all(forward>0) and np.all(volumes>0) and np.all(area>0)
    min_jac = jac.min(1)
    bad = np.where(min_jac<=0)[0].tolist()
    join = shared_interfaces(data['targets'],world)
    assert join['max_snap_m']<=.001
    h = build['hull_count']
    rings,stations = data['rings'],data['stations']
    # Each hull cell consists of two full-width, monotone stacked slabs.
    assert h == (len(rings)-1)*(len(rings[0])-1)
    hull = world[:h].reshape((len(rings)-1,len(rings[0])-1,8,3))
    sections = hull[:,:, [[2,3,0,1],[6,7,4,5]], :]
    assert np.max(abs(sections[...,0,0]+sections[...,1,0]))<.00001
    assert np.max(abs(sections[...,2,0]+sections[...,3,0]))<.00001
    assert np.max(abs(sections[:,:-1,:,-2:,:]-sections[:,1:,:,:2,:]))<.00001
    assert np.max(abs(sections[:-1,:,0,:,:]-sections[1:,:,1,:,:]))<.00001
    assert np.all(sections[...,2,1]>sections[...,0,1]) and np.all(sections[...,0,0]>0)
    assert not any(a<=h or b<=h for a,b,_ in join['unequal_diagonal_faces'])
    near_mirror = mirror_check(world,build['paired_leaves'])
    assert all(a['max_mirror_distance_m']<.001 and a['mismatched_triangle_parts']==0
               for a in near_mirror.values())
    delta = np.zeros_like(data['sample_points'])
    for j in range(rings.shape[1]):
        for axis in range(2):
            delta[:,j,axis] = np.interp(data['sample_z'],stations,rings[:,j,axis])-data['sample_points'][:,j,axis]
    errors = np.linalg.norm(delta,axis=2)
    old_hull_parts = ET.parse(BASELINE).getroot().find('ship').findall('part')[:864]
    old_hull_volume = sum(volume(decode(p),F) for p in old_hull_parts)
    result_hash = digest(result)
    assert result_hash==build['na_sha256'] and digest(BASELINE)==build['baseline_sha256']
    groups = {int(i):g.get('name') for g in ship.findall('partGroups/group')
              for i in g.get('ids').split(',')}
    report = {
        'sha256': result_hash, 'parts':count,'forward_701':int(sum(forward>0)),
        'native_triangles_positive_area':int((area>0).sum()),'minimum_701_volume_m3':volumes.min(),
        'min_forward_abcd_separation_m':forward.min(),'jacobian_checks_per_part':jac.shape[1],
        'nonpositive_sampled_jacobians':[(i+1,groups[i+1],float(min_jac[i])) for i in bad],
        'joins':join,'mirrored_leaf_surfaces':near_mirror,
        'solid_hull':{'intervals':len(stations)-1,'layers':len(rings[0])-1,'parts':h,
                      'partition_has_no_internal_gap_at_station_or_layer_interfaces':True,
                      'sum_native_part_volume_m3':float(volumes[:h].sum()),
                      'baseline_shell_part_volume_m3':old_hull_volume},
        'solid_section_fit_against_prepared_obj_profiles_m': {
            'p95':float(np.percentile(errors,95)),'max':float(errors.max())},
        'game_runtime_test':False
    }
    output = HERE/'verification_v2.json'
    output.write_text(json.dumps(report,indent=2),encoding='utf-8')
    compact = dict(report)
    compact['joins'] = dict(join,unequal_diagonal_faces=join['unequal_diagonal_faces'][:18],
                            unequal_diagonal_count=len(join['unequal_diagonal_faces']))
    print(json.dumps(compact,indent=2))


if __name__=='__main__':
    main()
