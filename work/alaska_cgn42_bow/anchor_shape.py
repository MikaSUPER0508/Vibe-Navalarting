from itertools import permutations

from model import native, np

ORDERS = np.array(list(permutations(range(8))), dtype=np.int16)


def triangle_key(triangles):
    first = np.argmin(triangles, axis=-1)
    cyclic = np.stack([first,(first+1)%3,(first+2)%3],axis=-1)
    a,b,c = np.moveaxis(np.take_along_axis(triangles,cyclic,axis=-1),-1,0)
    return 64*a+8*b+c


def shank_vertices(triangles):
    """Keep the eight OBJ shank vertices in forward-facing 701 slots."""
    vertices, inverse = np.unique(triangles.reshape(-1,3),axis=0,return_inverse=True)
    faces = inverse.reshape(-1,3)
    assert len(vertices)==8
    if native.volume(vertices,faces)<0:
        faces = faces[:,::-1]
    target = triangle_key(faces)
    coords = vertices[ORDERS]
    front = coords[:,native.F[:2]]
    cross = np.cross(front[:,:,1]-front[:,:,0],front[:,:,2]-front[:,:,0])
    forward = ((cross[...,2]>1e-8).all(1)
               & (coords[:,:4,2].mean(1)>coords[:,4:,2].mean(1)))
    order = ORDERS[forward]
    tri = order[:,native.F]
    overlap = np.isin(triangle_key(tri),target).sum(1)
    reverse = np.isin(triangle_key(tri[:,:,::-1]),target).any(1)
    target_volume = native.volume(vertices,faces)
    best = None
    for i in np.argsort(-overlap,kind='stable'):
        if best is not None and overlap[i]<best[0][0]:
            break
        if reverse[i]:
            continue
        v = vertices[order[i]]
        volume = native.volume(v,native.F)
        if volume<=1e-8:
            continue
        rank = (overlap[i],-abs(volume-target_volume))
        if best is None or rank>best[0]:
            best = rank,v
    assert best is not None and abs(best[0][1])<.001
    return best[1]
