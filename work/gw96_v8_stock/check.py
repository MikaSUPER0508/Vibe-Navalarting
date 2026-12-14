import json
from itertools import product

from build import D, MODEL, PAINT, WOOD, color, native, np, read, sha, ET
from bow import intersections
from deck import bary
from fair_bow import twist
from scipy.spatial import cKDTree


def tris(g, ids):
    return np.asarray([g[i] for i in ids])[:,native.F].reshape(-1,3,3)


def external_side(v, starboard=True):
    return v[native.F[6:8] if starboard else native.F[4:6]]


def edge_distance(pts, ab):
    d = ab[1]-ab[0]
    f = np.clip((pts-ab[0])@d/(d@d),0,1)
    return np.linalg.norm(pts-(ab[0]+f[:,None]*d),axis=1)


def local_orientation(vertices):
    cube = np.array(list(product([1.,0.],repeat=3)))[:,[2,1,0]]
    locations = np.array(list(product([.025,.25,.5,.75,.975],repeat=3)))
    terms = np.where(cube[None],locations[:,None],1.-locations[:,None])
    d = np.stack([terms[:,:,[j for j in range(3) if j!=i]].prod(axis=2)*(2*cube[:,i]-1.)
                  for i in range(3)],axis=1)
    sign = np.sign(np.linalg.det(d[0]@cube))
    return np.linalg.det(d@vertices[:,None])*sign


def verify():
    status = json.loads((D/'Build.json').read_text(encoding='utf8'))
    root, p, g = read(MODEL)
    orig, old, w = read(D/'input.na')
    _, ref_parts, ref = read(D/'stock_reference.na')
    assert sha(MODEL)==status['candidate_sha256'] and sha(D/'input.na')==status['input_sha256']
    expected_removed = set(status['removed'])
    expected_changed = set(status['recolored'])
    assert set(old)-set(p)==expected_removed
    assert len(p)==len(root.findall('./ship/part'))==len(g)==status['parts']
    assert {elem.get('id') for elem in p.values()}=={'701'}
    assert all(e.find('advancedHullDesign') is None for e in p.values())
    assert all(color(e) not in ('FF0000','6F6F6F') for e in p.values())
    for i in set(old)&set(p):
        if i not in expected_changed:
            assert ET.tostring(old[i])==ET.tostring(p[i]),i
        else:
            assert (g[i]==w[i]).all() and color(p[i])==PAINT
    actual_groups = root.findall('./ship/partGroups/group')
    old_groups = orig.findall('./ship/partGroups/group')
    assert [(q.get('name'),q.get('hotkey')) for q in actual_groups]==[(q.get('name'),q.get('hotkey')) for q in old_groups]
    seen = set()
    for a,b in zip(actual_groups,old_groups):
        ids = set(map(int,a.get('ids').split(',')))
        assert ids&set(old)==set(map(int,b.get('ids').split(',')))-expected_removed
        assert ids<=p.keys() and int(a.get('primary')) in ids and not(ids&seen)
        seen.update(ids)
    assert seen==p.keys()

    points = np.array(list(g.values()))
    assert np.isfinite(points).all()
    volumes = np.array([native.volume(v,native.F) for v in points])
    assert volumes.min()>0
    f = points[:,native.F[:2]]
    face_normal = np.cross(f[:,:,1]-f[:,:,0],f[:,:,2]-f[:,:,0]).sum(1)
    assert np.min(face_normal[:,2])>0
    assert np.min(points[:,:4,2].mean(1)-points[:,4:,2].mean(1))>0

    bays = status['cap_bays']
    inside_error = 0.
    flatness_error = 0.
    depth_min = float('inf')
    new_ids = []
    full_center = []
    for j,bay in enumerate(bays):
        ids = [item['id'] for item in bay]
        new_ids += ids
        centers = [item['id'] for item in bay if item['role']=='center']
        assert len(centers)==(2 if j==0 else 0 if j==len(bays)-1 else 1)
        for k in centers:
            assert p[k].find('color').get('deckType')=='Wooden'
            v = g[k]
            depth_min = min(depth_min,float(np.min(v[[0,1,4,5],1]-v[[2,3,6,7],1])))
            if j>0:
                full_center.append(k)
                assert v[0,0]>0 and v[1,0]<0 and v[4,0]>0 and v[5,0]<0
                flatness_error = max(flatness_error,abs(v[0,1]-v[1,1]),abs(v[4,1]-v[5,1]))
        for i,i2 in zip(ids,ids[1:]):
            v, w2 = g[i],g[i2]
            face0,face1 = v[[0,2,4,6]], w2[[1,3,5,7]]
            if j==len(bays)-2:
                # Independent longitudinal wood/metal break against an unsplit rim.
                rim,current = (face0,face1) if i==ids[0] else (face1,face0)
                stem = g[bays[-1][0]['id']]
                stem_edge = stem[[1,3,5,7] if i==ids[0] else [0,2,4,6]]
                n = np.cross(rim[1]-rim[0],rim[2]-rim[0]); n /= np.linalg.norm(n)
                c = np.r_[rim,current,stem_edge]
                inside_error=max(inside_error,float(abs((c-rim[0])@n).max()))
                continue
            inside_error=max(inside_error,float(np.linalg.norm(face0-face1,axis=1).max()))
    assert flatness_error<.0001 and inside_error<.001 and depth_min>.10
    # Sound six-faced solids with external metal and interior wood share structure.
    for i in new_ids:
        assert not(p[i].get('ignorePhysics')=='true')
        assert color(p[i]) in (PAINT,WOOD) and p[i].find('armor').get('value')=='12'
    for i in actual_groups[3].get('ids').split(','):
        n=int(i)
        if n not in new_ids:
            assert p[n].get('ignorePhysics')=='true'

    seam_error = []
    for a,b in zip(bays[:-2],bays[1:-1]):
        fore = np.vstack([g[q['id']][:4] for q in a])
        aft = np.vstack([g[q['id']][4:] for q in b])
        # Some adjacent bays change the number of pieces across the beam. Test
        # all their top and bottom T-junctions against the straight common rails.
        for indices in ([0,1],[2,3]):
            each = len(indices)
            fs = fore[np.tile(indices,len(a))+np.repeat(np.arange(len(a))*4,each)]
            bs = aft[np.tile(indices,len(b))+np.repeat(np.arange(len(b))*4,each)]
            l0 = fs[fs[:,0].argsort()]
            l1 = bs[bs[:,0].argsort()]
            for src,line in [(fs,l1),(bs,l0)]:
                error = np.min([edge_distance(src,np.array([q,t])) for q,t in zip(line,line[1:]) if np.linalg.norm(q-t)>.005],axis=0).max()
                seam_error.append(float(error))
    seam_error.append(float(np.linalg.norm(g[bays[-2][1]['id']][:4]-g[bays[-1][0]['id']][4:],axis=1).max()))
    assert max(seam_error)<.001,max(seam_error)

    # Compare both external metal faces with the original conventional shell,
    # using points over the surfaces, not distances to the wooden edge.
    ext_a = np.r_[np.arange(1086,1136,4),2364,2384,2404,2424,2444,2749,2751]
    ext_b = np.r_[np.arange(1087,1136,4),2365,2385,2405,2425,2445,2750,2752]
    err = dict(port=[],starboard=[])
    for j,bay in enumerate(bays[:-1]):
        for sign,name,record,rid in [(1,'starboard',bay[-1],ext_a[j]),(-1,'port',bay[0],ext_b[j])]:
            ref_tri = external_side(ref[rid],sign==1)*[sign,1,1]
            panel = external_side(g[record['id']],sign==1)*[sign,1,1]
            samples = (bary(16)@panel).reshape(-1,3)
            x_reference = intersections(ref_tri,samples[:,[1,2]],(1,2),0)
            inside = np.isfinite(x_reference)
            assert inside.sum()>=len(samples)*.80,(j,name,inside.sum(),len(samples))
            offset = samples[inside,0]-x_reference[inside]
            err[name].append([float(offset.min()),float(offset.max())])
    max_fit = max(abs(a) for side in err.values() for limits in side for a in limits)
    assert max_fit<.001,(max_fit,err)
    underlying = [i for i,q in g.items() if color(p[i])==PAINT and q[:,1].max()<=7.25001
                  and q[:,1].max()>7.24999 and q[:,2].max()>=-60.]
    lower_triangles = tris(g,underlying)
    hull_join = []
    for bay in bays[:-1]:
        for s,record,edge in [(1,bay[-1],[2,6]),(-1,bay[0],[3,7])]:
            a,b = g[record['id']][edge]
            u = np.linspace(0.,1.,41)[:,None]
            samples = (a+(b-a)*u)*[s,1,1]
            target_x = intersections(lower_triangles*[s,1,1],samples[:,[1,2]],(1,2),0)
            assert np.isfinite(target_x).all(),record
            hull_join.append(float(abs(target_x-samples[:,0]).max()))
    assert max(hull_join)<.001,max(hull_join)

    # Main deck aft connection to the preserved platform. Compare the actual
    # V7 exposed endpoints, plus the deck edge in the screenshot's bay.
    a = np.array([w[i][:2] for i in (2847,2848,2849,2850)]).reshape(-1,3)
    b = np.array([g[q['id']][4:6] for q in bays[0][1:-1]]).reshape(-1,3)
    aft = float(cKDTree(b).query(a)[0].max())
    assert aft<.001,aft
    marked_center = g[bays[3][2]['id']]
    assert [float(marked_center[:,2].min()),float(marked_center[:,2].max())]==[-30.,-20.]
    assert np.allclose(marked_center[[0,1,4,5],1],8.25,atol=.0001)

    lower = [i for i in status['restored'] if color(p[i])=='673E38']
    before,after = np.array([ref[i] for i in lower]),np.array([g[i] for i in lower])
    changed = np.linalg.norm(before-after,axis=2).max()
    assert changed<.03501
    assert np.max(abs(before[:,:,1:]-after[:,:,1:]))<.00002
    protected = (abs(before[:,:,1])<.00001)|(abs(before[:,:,2]-70)<.00001)|(abs(before[:,:,0])<.002)
    lower_pinned = float(np.linalg.norm(before[protected]-after[protected],axis=1).max())
    assert lower_pinned<.001
    cusp = set(status['lower_bow_refit']['adjusted'])
    orientation = float(local_orientation(np.array([g[i] for i in new_ids+sorted(cusp)])).min())
    assert orientation>0,orientation
    for i in set(status['restored'])-cusp:
        assert ET.tostring(p[i])==ET.tostring(ref_parts[i])
    # Shared vertices on the actual restored and neighboring native hull.
    compared = set(status['restored'])|set(new_ids)
    points = np.concatenate([g[i] for i in compared])
    pairs = cKDTree(points).query_pairs(.00035,output_type='ndarray')
    near_corner = float(np.linalg.norm(points[pairs[:,0]]-points[pairs[:,1]],axis=1).max())
    assert near_corner<.001
    result = dict(input_parts=len(old),output_parts=len(p),stock_701_count=len(g),freeform_count=0,ABCD_forward=len(g),
                  minimum_signed_volume_m3=float(volumes.min()), full_width_center_count=len(full_center),
                  changed_solids_min_sampled_jacobian=orientation,
                  center_flatness_max_m=flatness_error, center_min_depth_m=depth_min,
                  central_deck_extra_parts_at_aft_blend=1,
                  physical_rim_pair_count=len(bays)-1, max_outside_rim_deviation_m=max_fit,
                  max_rim_to_hull_join_m=max(hull_join),
                  port_rim_offsets_m=err['port'],starboard_rim_offsets_m=err['starboard'],
                  max_deck_cap_joint_m=max(inside_error,aft,max(seam_error)),
                  max_matching_bow_corners_m=near_corner,lower_bow_fixed_boundary_max_m=lower_pinned,
                  lower_bow_max_contour_control_adjustment_m=float(changed),
                  lower_bow_diagonal_normal_max_deg=[float(twist(before).max()),float(twist(after).max())],
                  candidate_sha256=sha(MODEL), in_game_editor_verified=False)
    (D/'Verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if 'offsets' not in k},indent=2))


if __name__=='__main__':
    verify()
