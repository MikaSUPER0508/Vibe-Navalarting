from copy import deepcopy
from hashlib import sha256
from localize import B, by, D, E, inp, mb, ng, np, root, ship, vec

OUTPUT = B.parent/'outputs'/'V18_AA_Bulwarks_and_Bridge.na'
RINGS = {
    31: list(range(15319, 15330)),
    56: list(range(15304, 15315)),
    69: list(range(15331, 15342)),
    57: list(range(15292, 15303)),
    70: [478, 479, 480, 15256, 482, *range(15258, 15265)],
    71: [*range(15279, 15290), 16195, 16196, 16197, 16198],
}
BRIDGE_BODY = [16151, 16152, *range(17540, 17545)]
WINDOWS = list(range(17545, 17552))
FRAGMENTS = [16195, 16196, 16197, 16198]
LOWER_CABIN = [16152, 17540]
OLD = {i: deepcopy(by[i]) for i in [*sum(RINGS.values(), []), *BRIDGE_BODY, *WINDOWS]}


def mesh(i, parts=by):
    return ng.mesh(parts[i])[0]


def set_world_vertices(element, vertices):
    local = (vertices-vec(element)) @ ng.rotation(element.find('rotation')) / vec(element, 'scale')
    data = element.find('vertexData')
    for prefix, point in zip(ng.PRE, local):
        for axis, value in zip('xyz', point):
            data.set(prefix+axis, ng.fmt(value, 8))
    actual, faces = ng.mesh(element)
    assert np.allclose(actual, vertices, atol=2e-8, rtol=0)
    assert ng.volume(actual, faces)>1e-6
    assert ng.convex_error(actual, faces)<4e-5


def prism(y0, y1, ring):
    a = np.array([[x, y0, z] for x,z in ring])
    b = np.array([[x, y1, z] for x,z in ring])
    points = np.vstack((a[[0, 1, 3, 2]], b[[0, 1, 3, 2]]))
    if ng.volume(points, ng.F)<0:
        points = points[[1, 0, 3, 2, 5, 4, 7, 6]]
    return points


def nearest_corner(i, x, z):
    vertices = mesh(i, OLD)[:,[0,2]]
    return vertices[np.argmin(np.linalg.norm(vertices-[x,z], axis=1))]


def modify_rings():
    for gun, panels in RINGS.items():
        assert by[gun].get('id')=='35419'
        for i in panels:
            assert by[i].get('id')=='701'
            if i in FRAGMENTS:
                continue
            vertices = mesh(i)
            y = vertices[:,1]
            assert np.max(abs(y-(np.where(y<7, y.min(), y.max()))))<.00005
            vertices[y<7, 1] -= .25
            set_world_vertices(by[i],vertices)

    # Match the existing two face planes and the common miter with 15289.
    # Join the two surviving tip corners with one cut across the end.
    outer_joint = nearest_corner(15289,5.27,-36.7935)
    inner_joint = nearest_corner(15289,5.24091,-36.8897)
    outer_tip = nearest_corner(16198,4.63816,-36.66955)
    inner_tip = nearest_corner(16196,4.59519,-36.76304)
    y0 = mesh(16195,OLD)[:,1].min()-.25
    y1 = mesh(16195,OLD)[:,1].max()
    one = prism(y0,y1,[outer_joint, outer_tip, inner_tip, inner_joint])
    set_world_vertices(by[16195],one)
    for i in FRAGMENTS[1:]:
        ship.remove(by.pop(i))
    for group in ship.findall('./partGroups/group'):
        ids = group.get('ids','').split(',')
        keep = [i for i in ids if int(i) not in FRAGMENTS[1:]]
        if keep!=ids:
            group.set('ids',','.join(keep))
            if int(group.get('primary','0')) in FRAGMENTS[1:]:
                group.set('primary','16195')


def modify_bridge():
    for i in [*BRIDGE_BODY, *WINDOWS]:
        vertices = mesh(i)
        vertices[:,0] *= 1.02
        if i in LOWER_CABIN:
            # Original OBJ's lower windshield plane leans aft towards the upper belt.
            # Its foremost line closes at Z=18.1455 near the base of this tier.
            nose = np.interp(vertices[:,1], [13.0255,14.3255], [18.1455,18.0700])
            forward = vertices[:,2]>13.006
            vertices[forward,2] += nose[forward]-17.9445
        elif i!=16151:
            vertices[:,2] = 13.005 + (vertices[:,2]-13.005)*1.015
        set_world_vertices(by[i],vertices)


def saved_bytes():
    E.indent(root, space='  ')
    return E.tostring(root.getroot(), encoding='utf-8', xml_declaration=True)


def main():
    data_before = inp.read_bytes()
    assert sha256(data_before).hexdigest()=='2842fe5516323ad4c2f0a383ac6369e913d49067cee6d52411607935d13840cb'
    modify_rings()
    modify_bridge()
    data_after = saved_bytes()
    assert inp.read_bytes()==data_before
    if OUTPUT.exists():
        assert OUTPUT.read_bytes()==data_after, OUTPUT
    else:
        with OUTPUT.open('xb') as stream:
            stream.write(data_after)
    print(len(by), sha256(data_after).hexdigest(), OUTPUT)

if __name__=='__main__':
    main()
