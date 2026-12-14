from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts'))
from native_geometry import mesh, F, volume

BASE = HERE / 'input_v6_6.na'


def load():
    doc = ET.parse(BASE)
    ship = doc.find('ship')
    group = next(g for g in ship.findall('partGroups/group') if g.get('name') == 'Sail')
    ids = list(map(int, group.get('ids').split(',')))
    parts = {int(p.get('instanceId')): p for p in ship.findall('part')}
    return doc, group, parts, ids


def segment_distance(points, starts, ends):
    d = ends-starts
    denom = np.sum(d*d, axis=1)
    rel = points[:, None] - starts[None]
    t = np.clip(np.einsum('pij,ij->pi', rel, d) / np.maximum(denom, 1e-20), 0, 1)
    return np.linalg.norm(rel-t[:, :, None]*d[None], axis=2)


def triangle_distance(points, triangles):
    a, b, c = triangles.transpose(1, 0, 2)
    ab, ac = b-a, c-a
    normal = np.cross(ab, ac)
    normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-20)[:, None]
    offset = points[:, None] - a[None]
    height = np.einsum('pij,ij->pi', offset, normal)
    in_plane = offset-height[:, :, None]*normal[None]
    denom = np.sum(ab*ab,1)*np.sum(ac*ac,1)-np.sum(ab*ac,1)**2
    d_ab = np.einsum('pij,ij->pi', in_plane, ab)
    d_ac = np.einsum('pij,ij->pi', in_plane, ac)
    u=(d_ab*np.sum(ac*ac,1)-d_ac*np.sum(ab*ac,1))/np.maximum(denom,1e-20)
    v=(d_ac*np.sum(ab*ab,1)-d_ab*np.sum(ab*ac,1))/np.maximum(denom,1e-20)
    in_face = (u>=-1e-10) & (v>=-1e-10) & (u+v<=1+1e-10) & (denom>1e-20)
    dist=np.minimum.reduce((segment_distance(points,a,b),segment_distance(points,b,c),segment_distance(points,c,a),
                            np.where(in_face,abs(height),np.inf)))
    return dist.min(axis=1)


def sample_faces(tris, steps=5):
    grid=np.array([(i/steps,j/steps,1-(i+j)/steps) for i in range(steps+1) for j in range(steps+1-i)])
    return np.einsum('ki,tij->tkj',grid,tris).reshape(-1,3)


def geometry_error(a, b):
    return max(triangle_distance(sample_faces(a), b).max(), triangle_distance(sample_faces(b), a).max())


def weld_error(vs):
    return max(np.linalg.norm(a[:4]-b[4:],axis=1).max() for a,b in zip(vs, vs[1:]))


def exterior(vs):
    return np.concatenate([v[F[[*([0,1] if i == len(vs)-1 else []), *([2,3] if i==0 else []), *range(4,12)]]]
                           for i, v in enumerate(vs)])


def tight_box(vertices):
    tri = vertices[F]
    edges = (tri - np.roll(tri, 1, axis=1)).reshape(-1, 3)
    lengths = np.linalg.norm(edges, axis=1)
    directions = edges[lengths > 1e-10] / lengths[lengths > 1e-10, None]
    n = np.cross(tri[:,1]-tri[:,0], tri[:,2]-tri[:,0])
    mag = np.linalg.norm(n, axis=1)
    normals = np.vstack((np.eye(3), n[mag > 1e-9] / mag[mag > 1e-9, None]))
    projected = directions[None] - (normals @ directions.T)[:, :, None] * normals[:, None, :]
    lens = np.linalg.norm(projected, axis=2)
    u = projected[lens > 1e-8] / lens[lens > 1e-8, None]
    w = np.repeat(normals, len(directions), axis=0)[lens.ravel() > 1e-8]
    bases = np.concatenate(([np.eye(3)], np.stack((u,np.cross(w,u),w),axis=-1)))
    # Align the box axes with the original coordinates where the box allows it.
    if len(bases) > 1:
        order = np.argmax(abs(bases), axis=1)
        good = np.apply_along_axis(lambda a: len(set(a))==3,1,order)
        bases = bases[good]
        axis_order = np.argsort(order[good], axis=1)
        bases = np.take_along_axis(bases,axis_order[:,None,:],axis=2)
        bases *= np.sign(np.diagonal(bases,axis1=1,axis2=2))[:,None,:]
        reverse=np.linalg.det(bases)<0
        bases[reverse,:,0] *= -1
    costs = np.prod(np.ptp(np.einsum('vc,bcd->bvd',vertices,bases),axis=1),axis=1)
    best = int(np.argmin(costs+1e-9*np.linalg.norm(bases-np.eye(3),axis=(1,2))))
    return float(costs[best]), bases[best]


def study():
    _, _, parts, ids=load()
    g={i:mesh(parts[i])[0] for i in ids}
    for first in range(0,len(ids),11):
        row=ids[first:first+11]
        vertices=[g[i] for i in row]
        aa=np.array([max(.01, np.prod(np.ptp(v,axis=0))) for v in vertices])
        tight=np.array([tight_box(v)[0] for v in vertices])
        r=[]
        for k,(a,b) in enumerate(zip(vertices,vertices[1:])):
            patch=np.vstack((b[:4],a[4:]))
            errs=geometry_error(exterior([a,b]), patch[F]); tin=tight_box(patch)[0]
            r.append((round(errs*1000,2), round((tin-aa[k:k+2].sum())*1000,2)))
        print(row[0], 'Y',parts[row[0]].find('position').get('y'),'spare',round(sum(aa-tight),4),'pairs err_mm,dV_l',r)
    print('vertical pairs err_mm,dV_l')
    vs=np.array([g[i] for i in ids]).reshape(10,11,8,3)
    idxa=[0,1,4,5]
    idxb=[2,3,6,7]
    for k in range(len(vs)-1):
        rr=[]
        for a,b in zip(vs[k],vs[k+1]):
            v=a.copy(); v[idxb]=b[idxb]
            of=np.concatenate((a[F[:10]],b[F[[*range(8),10,11]]]))
            rr.append((round(1000*geometry_error(of,v[F]),2),round(1000*(tight_box(v)[0]-max(.01,np.prod(np.ptp(a,axis=0)))-max(.01,np.prod(np.ptp(b,axis=0)))),2)))
        print(k,rr)


if __name__=='__main__':
    study()
