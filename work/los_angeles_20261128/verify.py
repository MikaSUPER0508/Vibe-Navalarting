from collections import defaultdict
import hashlib
import itertools
import json
import sys
import xml.etree.ElementTree as ET

import numpy as np

from build import HERE, OUT, DIVISIONS, F, mesh, volume


def jacobians(parts):
    corners = np.array([(u,v,w) for w in (1,0) for v in (0,1) for u in (0,1)])
    checks = list(itertools.product((.04,.25,.5,.75,.96),repeat=3))
    matrices = []
    for point in np.asarray(checks):
        factors = np.where(corners,point,1-point)
        grad = np.empty_like(factors)
        for dim in range(3):
            other = [i for i in range(3) if i != dim]
            grad[:,dim] = (2*corners[:,dim]-1)*np.prod(factors[:,other],axis=1)
        matrices.append(grad)
    result = np.linalg.det(np.einsum('pai,taj->ptij',parts,np.array(matrices)))
    # Native F has this outward convention for the front/back cube layout.
    return result


def main():
    p = OUT/'Los_Angeles_I.na'
    ship = ET.parse(p).getroot().find('ship')
    parts = ship.findall('part')
    data = np.load(HERE/'build_data.npz')
    targets = data['targets']
    zs = data['stations']
    assert len(parts) == len(targets) <= 1500
    assert {x.get('id') for x in parts} == {'701'}
    world = np.array([mesh(x)[0] for x in parts])
    # Unity reads each serialized local coordinate and translation as float32.
    pivots = np.array([[float(x.find('position').get(a)) for a in 'xyz'] for x in parts],dtype=np.float32)
    local = np.array([[[float(x.find('vertexData').get(k+a)) for a in 'xyz']
                       for k in ('a','b','c','d','i','ii','iii','iv')] for x in parts],dtype=np.float32)
    world32 = (local + pivots[:,None,:]).astype(float)
    assert np.isfinite(world32).all() and np.max(abs(world32-world)) < .00001
    forward = world32[:,:4,2].mean(1)-world32[:,4:,2].mean(1)
    volumes = np.array([volume(v,F) for v in world32])
    tri = world32[:,F]
    face_areas = np.linalg.norm(np.cross(tri[:,:,1]-tri[:,:,0],tri[:,:,2]-tri[:,:,0]),axis=2)/2
    assert np.all(forward>0) and np.all(volumes>0) and np.all(face_areas>0)

    maps = defaultdict(list)
    for original,real in zip(targets.reshape(-1,3),world32.reshape(-1,3)):
        maps[tuple(np.round(original,7))].append(real)
    shared = [np.asarray(v) for v in maps.values() if len(v)>1]
    distances = [np.linalg.norm(v[None,:,:]-v[:,None,:],axis=-1).max() for v in shared]
    assert max(distances) <= .001

    # Interior interfaces between stored parts must choose the same 701 diagonal.
    # Cap joins have a filled face on one side and an annulus on the other.
    sides = defaultdict(list)
    for i, verts in enumerate(targets):
        for j in range(0,12,2):
            a,b = F[j:j+2]
            vertex_set = tuple(sorted(tuple(np.round(verts[k],7)) for k in set(a)|set(b)))
            diagonal = tuple(sorted(tuple(np.round(verts[k],7)) for k in set(a)&set(b)))
            sides[vertex_set].append((i+1,diagonal))
    paired = [v for v in sides.values() if len(v)==2]
    non_matching = [tuple(n for n,_ in v) for v in paired if v[0][1]!=v[1][1]]
    multiplets = [v for v in sides.values() if len(v)>2]
    assert not multiplets

    group_names = {}
    for g in ship.findall('./partGroups/group'):
        group_names.update({int(k):g.get('name') for k in g.get('ids').split(',')})
    assert len(group_names)==len(parts)
    signed = jacobians(world32)
    bad = np.flatnonzero(signed.min(axis=1)<=0)
    assert not non_matching and not len(bad)
    # Measure the longitudinal fit of common exterior nodes with the source.
    angles = 2*DIVISIONS
    computed = np.empty((len(zs),angles,2))
    for i in range(len(zs)-1):
        batch = world32[i*angles:(i+1)*angles]
        if i==0:
            computed[0] = batch[:,4,:2]
        computed[i+1] = batch[:,0,:2]
    dense_z, dense_source = data['refz'], data['refpts']
    dense_estimated = np.array([np.interp(dense_z,zs,computed[:,i,j])
                                for i in range(angles) for j in range(2)]).T.reshape(-1,angles,2)
    error = np.linalg.norm(dense_estimated-dense_source,axis=2)
    report = {
        'sha256': hashlib.sha256(p.read_bytes()).hexdigest(),
        'parts': len(parts),'forward': '+Z','forward_701_count': int((forward>0).sum()),
        'minimum_forward_separation_m': float(forward.min()),
        'minimum_part_volume_m3': float(volumes.min()),
        'minimum_triangle_area_m2': float(face_areas.min()),
        'shared_vertex_sites': len(shared), 'snap_max_m': float(max(distances)), 'snap_tolerance_m': .001,
        'paired_native_faces': len(paired),
        'alternate_diagonals': non_matching,
        'alternate_diagonal_groups': sorted({group_names[a] for a,b in non_matching}),
        'jacobian_samples_per_part': signed.shape[1],
        'nonpositive_jacobians': [(int(i)+1,group_names[i+1],float(signed[i].min())) for i in bad],
        'longitudinal_ring_nodes_approximation_m': {
            'p95': float(np.quantile(error,.95)), 'maximum': float(error.max()),
        },
        'extents_m': [world32.reshape(-1,3).min(0).tolist(),world32.reshape(-1,3).max(0).tolist()],
        'game_runtime_test': False,
    }
    (HERE/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    compact = dict(report)
    compact['nonpositive_jacobians'] = [len(bad),report['nonpositive_jacobians'][:10]]
    compact['alternate_diagonals'] = [len(non_matching),non_matching[:10]]
    print(json.dumps(compact,indent=2))


if __name__ == '__main__':
    main()
