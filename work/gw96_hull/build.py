from collections import Counter, defaultdict, deque
from itertools import permutations, product
from pathlib import Path
import hashlib
import json
import sys
import xml.etree.ElementTree as ET

from preview import D, np
from survey import load_obj

SKILL_SCRIPTS = Path.home()/'.codex/skills/navalart-native-shipwright/scripts'
sys.path.insert(0, str(SKILL_SCRIPTS))
import native_geometry as native

SOURCE = D/'source/gw96hull.obj'
OUT = D/'output' if (D/'native_geometry.py').is_file() else D.parents[1]/'outputs/GW96_Hull'
MODEL = OUT/'GW96_Hull.na'
F = native.F
PAINT = {'Underwater shell': '673E38', 'Topsides': '65727B', 'Deck and aft platforms': '899195'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


GRID = np.array(list(product([1,0],repeat=3)))[:,[2,1,0]]


def jacobian_coefficients():
    samples = np.array(list(product([.025,.25,.5,.75,.975],repeat=3)))
    terms = np.where(GRID[None,:,:],samples[:,None,:],1-samples[:,None,:])
    signs = 2*GRID-1
    return np.stack([terms[:,:,[1,2]].prod(2)*signs[:,0],
                     terms[:,:,[0,2]].prod(2)*signs[:,1],
                     terms[:,:,[0,1]].prod(2)*signs[:,2]],axis=1)


JAC = jacobian_coefficients()
JAC_SIGN = np.sign(np.linalg.det(JAC[0] @ GRID))


def cube_rotations():
    index = {tuple(q): i for i,q in enumerate(GRID)}
    choices = []
    for axes in permutations(range(3)):
        for flips in product([0,1], repeat=3):
            order = [index[tuple(q)] for q in GRID[:,axes] ^ flips]
            if native.volume(GRID[order], F) > 0:
                choices.append(order)
    return np.array(choices)


ORDERS = cube_rotations()
CANDIDATE_FACES = ORDERS[:,F]
OUTER_MASK = np.all(CANDIDATE_FACES < 4, axis=2)
INNER_MASK = np.all(CANDIDATE_FACES >= 4, axis=2)
OUTER_TRIS = np.array([faces[mask] for faces,mask in zip(CANDIDATE_FACES,OUTER_MASK)])
INNER_TRIS = np.array([faces[mask] for faces,mask in zip(CANDIDATE_FACES,INNER_MASK)]) - 4


def face_edges(face):
    return zip(face, face[1:] + face[:1])


def outward_faces(vertices, faces):
    incidence = defaultdict(list)
    for i, face in enumerate(faces):
        for a,b in face_edges(face):
            incidence[tuple(sorted((a,b)))].append((i, a<b))
    neighbors = defaultdict(list)
    for owners in incidence.values():
        if len(owners) == 2:
            (i, sign_i), (j, sign_j) = owners
            neighbors[i].append((j, sign_i==sign_j))
            neighbors[j].append((i, sign_i==sign_j))
    flip = {}
    for seed in range(len(faces)):
        if seed in flip:
            continue
        flip[seed] = False
        pending = deque([seed])
        while pending:
            i = pending.popleft()
            for j, toggle in neighbors[i]:
                expected = flip[i] ^ toggle
                if j in flip:
                    assert flip[j] == expected
                    continue
                flip[j] = expected
                pending.append(j)
    oriented = [f[:1]+f[:0:-1] if flip[i] else f for i,f in enumerate(faces)]
    if native.volume(vertices, fan(oriented)) < 0:
        oriented = [f[:1]+f[:0:-1] for f in oriented]
    return oriented, incidence


def fan(faces):
    return np.array([(s[0],s[i],s[i+1]) for s in faces for i in range(1,len(s)-1)])


def normals(tris):
    return np.cross(tris[...,1,:]-tris[...,0,:], tris[...,2,:]-tris[...,0,:])


def unit(vec):
    return vec/np.maximum(1e-18, np.linalg.norm(vec,axis=-1)[...,None])


def split_pentagon(face, vertices):
    q = vertices[face]
    direction = unit(normals(q[fan([list(range(5))])]).sum(0))
    choices = []
    for i in range(5):
        ids = [(i+j)%5 for j in range(5)]
        triangle = ids[:3]
        quad = [ids[j] for j in [0,2,3,4]]
        areas = normals(q[fan([triangle,quad])]) @ direction
        choices.append((np.min(areas), triangle, quad))
    _, triangle, quad = max(choices)
    return [[face[i] for i in s] for s in (triangle,quad)]


def inward_offsets(vertices, faces):
    constraints = defaultdict(list)
    thickness = np.full(len(vertices), .21)
    for face in faces:
        q = vertices[face]
        n = unit(normals(q[fan([list(range(len(q)))])]).sum(0))
        for i in face:
            constraints[i].append(n)
        for a,b in face_edges(face):
            edge = np.linalg.norm(vertices[a]-vertices[b])
            thickness[[a,b]] = np.minimum(thickness[[a,b]], max(.008, .32*edge))
    offsets = np.zeros_like(vertices)
    for i, vectors in constraints.items():
        ns = np.array(vectors)
        desired = np.full(len(ns), -thickness[i])
        # Ridge penalties damp offsets at nearly parallel faces while retaining miters at creases.
        step = np.linalg.solve(ns.T@ns + np.eye(3)*.075, ns.T@desired)
        offsets[i] = step * min(1, 2.1*thickness[i]/max(1e-15, np.linalg.norm(step)))
    return offsets


def face_options(outer, inner):
    basis = np.r_[outer[[0,1,3,2]],inner[[0,1,3,2]]]
    if (np.linalg.det(JAC @ basis) * JAC_SIGN).min() <= 0:
        return []
    points = basis[ORDERS]
    triangle_normals = normals(points[:,F])
    cap = unit(triangle_normals[:,:2].sum(1))[:,2]
    dz = points[:,:4,2].mean(1)-points[:,4:,2].mean(1)
    local = points-points.mean(1)[:,None]
    cross_volume = (local[:,F[:,0]] * np.cross(local[:,F[:,1]],local[:,F[:,2]])).sum((1,2))/6
    expected = unit(normals(outer[[[0,1,2],[0,2,3]]]).sum(0))
    signed_outer = normals(basis[OUTER_TRIS]) @ expected
    signed_inner = -(normals(basis[4:][INNER_TRIS]) @ expected)
    outer_lengths = np.linalg.norm(normals(basis[OUTER_TRIS]),axis=2)
    inner_lengths = np.linalg.norm(normals(basis[4:][INNER_TRIS]),axis=2)
    thickness = (outer-inner) @ expected
    clear = (signed_outer.min(1)>1e-9) & (signed_inner.min(1)>1e-9)
    clear &= (np.linalg.norm(triangle_normals,axis=2).min(1)>1e-9) & (cross_volume>1e-9)
    clear &= (dz>1e-6) & (cap>1e-7) & (thickness.min()>1e-6)
    # Keep the OBJ fan diagonal when the native ABCD orientation allows it.
    keep_fan = (np.sum(np.any(OUTER_TRIS==0, axis=2) & np.any(OUTER_TRIS==3, axis=2),axis=1)==2)
    scores = 2.0*keep_fan + cap + .015*np.minimum(dz, 10)
    scores += .20*np.minimum(signed_outer/np.maximum(outer_lengths,1e-12),
                             signed_inner/np.maximum(inner_lengths,1e-12)).min(1)
    return [(float(scores[i]), points[i], ORDERS[i], OUTER_MASK[i], OUTER_TRIS[i])
            for i in np.flatnonzero(clear)]


def panel_candidates(face, vertices, offsets):
    outer = vertices[face]
    inner = outer + offsets[face]
    if len(face) == 4:
        return face_options(outer, inner)
    options = []
    for a in range(3):
        ids = [a,(a+1)%3,(a+2)%3]
        a,b,c = outer[ids]
        x,y,z = inner[ids]
        options.extend(face_options(np.array([a,(a+b)*.5,b,c]), np.array([x,(x+y)*.5,y,z])))
    return options


def split_quad(face, vertices):
    a,b,c,d = face
    p = vertices[face]
    direction = unit(normals(p[[[0,1,2],[0,2,3]]]).sum(0))
    options = [[[a,b,c],[a,c,d]], [[a,b,d],[b,c,d]]]
    if (normals(vertices[options[0]])@direction).min()>1e-9:
        return options[0]
    return options[1]


def serialize(part_id, v, color):
    part = native.make_vertex_hull(part_id, v, color=color, armor=12, decimals=7)
    pos = np.round(v.mean(0)*4)/4
    local = (v-pos).astype(np.float32)
    world = v.astype(np.float32)
    p32 = pos.astype(np.float32)
    for _ in range(3):
        reconstructed = local+p32
        better = np.nextafter(local, np.where(reconstructed<world,np.float32(np.inf),np.float32(-np.inf)))
        local = np.where(abs(better+p32-world)<abs(reconstructed-world),better,local)
    dat = part.find('vertexData')
    fmt = lambda n: format(float(n), '.9g') if n else '0'
    for j,key in enumerate(native.PRE):
        for i,axis in enumerate('xyz'):
            dat.set(key+axis,fmt(local[j,i]))
    for axis, value in zip('xyz',pos):
        part.find('position').set(axis,fmt(value))
    return part


def paint(q):
    n = unit(normals(q[fan([list(range(len(q)))])]).sum(0))
    if q[:,1].max() < 1e-4:
        return 'Underwater shell'
    if n[1] > .80 and q[:,1].min() > 2.0:
        return 'Deck and aft platforms'
    return 'Topsides'


def group(ship, parts):
    groups = ET.SubElement(ship, 'partGroups')
    for i,(name, ids) in enumerate(parts.items(),1):
        ET.SubElement(groups,'group',name=name,hotkey=str(i),primary=str(ids[0]),ids=','.join(map(str,ids)))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    vertices, original = load_obj(SOURCE)
    vertices = np.array(vertices)
    original, incidence = outward_faces(vertices, original)
    offsets = inward_offsets(vertices,original)
    faces = [(i,s) for i,f in enumerate(original) for s in (split_pentagon(f,vertices) if len(f)==5 else [f])]
    resolved = []
    for i, face in faces:
        if len(face)==4 and not panel_candidates(face,vertices,offsets):
            resolved.extend((i,t) for t in split_quad(face,vertices))
        else:
            resolved.append((i,face))
    faces = resolved
    for _ in range(8):
        failed = [f for _,f in faces if not panel_candidates(f, vertices, offsets)]
        if not failed:
            break
        print('initial invalid:',len(failed),flush=True)
        offsets[np.unique(np.concatenate(failed))] *= .55
    root = ET.Element('root')
    ship = ET.SubElement(root,'ship',author='11596',description='GW96 | Native hull from gw96hull.obj | +Z bow',
                         alwaysgeneratenewthumbnail='True',hornType='1',hornPitch='1',tracerCol='E53D4FFF')
    parts = defaultdict(list)
    records = []
    unusable = []
    for source_face, face in faces:
        options = panel_candidates(face,vertices,offsets)
        subpanels = [(face,options)]
        if not options and len(face)==4:
            subpanels = [(f,panel_candidates(f,vertices,offsets)) for f in split_quad(face,vertices)]
        for s,candidates in subpanels:
            if not candidates:
                unusable.append((source_face,s,vertices[s].round(5).tolist()))
                continue
            _, v, order, outer_mask, _ = max(candidates,key=lambda t:t[0])
            region = paint(vertices[face])
            part_id = len(records)+1
            ship.append(serialize(part_id,v,PAINT[region]))
            parts[region].append(part_id)
            records.append({'id':part_id,'source':source_face,'polygon':s,'group':region,
                            'outer_triangles':np.flatnonzero(outer_mask).tolist(),'order':order.tolist(),
                            'expected_world':v.tolist()})
    if unusable:
        raise ValueError(f'Could not construct {len(unusable)} panels: {unusable[:22]}')
    assert len(records) <= 1200
    group(ship, parts)
    ET.indent(root)
    ET.ElementTree(root).write(MODEL,encoding='utf-8',xml_declaration=True)
    report = {'source':SOURCE.name,'source_sha256':sha(SOURCE),'model_sha256':sha(MODEL),
              'source_transform':'XYZ unchanged, metres, +Z bow, y=0 design waterline',
              'source_faces':len(original),'source_open_edges':sum(len(v)==1 for v in incidence.values()),
              'parts':len(records),'counts':{k:len(v) for k,v in parts.items()},'records':records}
    (D/'build.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print({k:v for k,v in report.items() if k!='records'},flush=True)


if __name__ == '__main__':
    main()
