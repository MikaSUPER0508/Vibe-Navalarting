from copy import deepcopy
import json

from survey import D, ET, Path, color, native, np, read
from scipy.ndimage import gaussian_filter

START = 70.0
LOW = .75
PAINT = '65727B'
MIRROR = np.array([-1, 1, 1])


def intersections(triangles, query, axes, direction):
    """First outer-surface hit along the remaining coordinate."""
    triangles = np.asarray(triangles)
    points = triangles[:, :, axes]
    lower, upper = points.min(1) - 2e-7, points.max(1) + 2e-7
    a = points[:, 0]
    b, c = points[:, 1] - a, points[:, 2] - a
    denominator = b[:, 0]*c[:, 1] - b[:, 1]*c[:, 0]
    result = np.full(len(query), -np.inf)
    for j in np.flatnonzero(abs(denominator) > 1e-12):
        i = np.flatnonzero(np.all((query >= lower[j]) & (query <= upper[j]), axis=1))
        if len(i) == 0:
            continue
        p = query[i] - a[j]
        u = (p[:, 0]*c[j, 1] - p[:, 1]*c[j, 0])/denominator[j]
        v = (b[j, 0]*p[:, 1] - b[j, 1]*p[:, 0])/denominator[j]
        ok = (u >= -2e-7) & (v >= -2e-7) & (u+v <= 1.0000002)
        t = triangles[j, :, direction]
        x = t[0] + u[ok]*(t[1]-t[0]) + v[ok]*(t[2]-t[0])
        result[i[ok]] = np.maximum(result[i[ok]], x)
    return result


def rails(points, level, selector=1):
    candidates = points[(abs(points[:, 1]-level) < 5e-6) & (points[:, 2] >= START-1e-6)]
    zs = np.unique(np.round(candidates[:, 2], 4))
    rail = []
    for z in zs:
        on = candidates[abs(candidates[:, 2]-z) < 5.1e-5]
        rail.append(on[np.argmax(selector*on[:, 0])])
    return np.asarray(rail)


def interpolate(rail, z):
    return np.stack([np.interp(z, rail[:, 2], rail[:, k]) for k in range(3)], axis=-1)


def roof_rails(vertices):
    triangles = vertices[:, native.F].reshape(-1, 3, 3)
    n = np.cross(triangles[:, 1]-triangles[:, 0], triangles[:, 2]-triangles[:, 0])
    top = triangles[(n[:, 1] > .96*np.linalg.norm(n, axis=1)) & (triangles[:, :, 1].min(1) > 8.4)]
    points = top.reshape(-1, 3)
    zs = np.unique(np.round(points[:, 2], 4))
    ridge, shoulder, edge = [], [], []
    for z in zs:
        on = points[(abs(points[:, 2]-z) < .00008) & (points[:, 0] >= 0)]
        if len(on) == 0:
            continue
        lo, hi = on[np.argmin(on[:, 0])], on[np.argmax(on[:, 0])]
        if hi[0] < .002 and lo[0] != 0:
            continue  # Bevel at the stem's last two millimetres.
        mid = on[(on[:, 0] > lo[0]+.005) & (on[:, 0] < hi[0]-.005)]
        ridge.append(lo)
        shoulder.append(mid[0] if len(mid) else (lo+hi)/2)
        edge.append(hi)
    ridge, shoulder, edge = map(np.asarray, (ridge, shoulder, edge))
    edge[-1, 0] = .0015
    shoulder[-1, 0] = .00075
    return ridge, shoulder, edge


def profile(part_vertices, parts, remove):
    gray = np.array([part_vertices[i] for i in remove])
    state = np.array([v for i,v in part_vertices.items() if color(parts[i])=='101112' and v[:,2].max() > START])
    bottom = rails(state.reshape(-1, 3), LOW)
    ridge, shoulder, edge = roof_rails(gray)
    assert abs(edge[0, 2]-START) < 1e-5

    # Station parameters run from the old transverse former to the raked stem.
    # The lower rail uses the original black belt's exact polygonal edge.
    t_belt = (bottom[:, 2] - START)/(bottom[-1, 2] - START)
    t_deck = (edge[:, 2] - START)/(edge[-1, 2] - START)
    ts = np.unique(np.r_[t_belt, t_deck, .16, .40, .53, .68, .81, .875, .949, .978])
    rz = START + ts*(edge[-1, 2]-START)
    forward = interpolate(edge, rz)
    inner = interpolate(shoulder, rz)
    center = interpolate(ridge, rz)
    for row in (center, inner):
        row[:, 2] = rz
    lower = interpolate(bottom, START + ts*(bottom[-1, 2]-START))

    tris = gray[:, native.F].reshape(-1, 3, 3)
    # Use the exact lower step and the retained fore-deck profile at both ends.
    # In between, fit the visible side in the coordinates of the sloping stem.
    old_points = gray.reshape(-1, 3)
    aft = old_points[(abs(old_points[:, 2]-START)<5e-6) & (old_points[:, 0] > .001)]
    ys = np.unique(np.round(aft[:, 1], 6))
    ys = ys[(ys >= LOW) & (ys < forward[0,1]-1e-5)]
    frac = (ys-LOW)/(forward[0,1]-LOW)
    frac = np.r_[frac, 1.]
    stem = old_points[(old_points[:,0]>.0009) & (old_points[:,0]<.002) & (old_points[:,2]>102)]
    sy = np.unique(np.round(stem[:,1],5))
    sy = sy[(sy >= LOW-1e-6) & (sy < forward[-1, 1]-1e-5)]
    sz = np.array([stem[abs(stem[:, 1]-y)<6e-6,2].max() for y in sy])
    sy, sz = np.r_[sy, forward[-1,1]], np.r_[sz, forward[-1,2]]
    spans = np.linspace(0., 1., 201)
    dd = np.linspace(0., 1., 121)

    def query(t, f):
        z_low = START + t*(bottom[-1, 2]-START)
        z_top = START + t*(edge[-1, 2]-START)
        y_top = np.interp(z_top, edge[:,2], edge[:,1])
        z_stem = np.interp(LOW + f*(edge[-1,1]-LOW), sy, sz)
        return np.stack([LOW + f*(y_top-LOW), START + t*(z_stem-START)], axis=-1)

    dense = query(spans[:,None], dd[None,:])
    sample = dense.copy()
    sample[:, -1, 0] -= .00001
    sample[-1, :, 1] -= .0001
    raw = intersections(tris, sample.reshape(-1, 2), (1, 2), 0).reshape(dense.shape[:2])
    assert np.isfinite(raw).all(), sample[np.where(~np.isfinite(raw))].tolist()[:10]
    smooth = gaussian_filter(raw, (2.4, 2.5), mode='nearest')
    weight = np.minimum(1., spans/.13)[:, None] * np.minimum(1., (1.-spans)/.08)[:, None]
    weight = weight * np.minimum(1., dd/.11)[None,:] * np.minimum(1., (1.-dd)/.11)[None,:]
    blended = raw + (smooth-raw)*weight
    from scipy.interpolate import RegularGridInterpolator
    yz = query(ts[:, None], frac[None, :])
    x = RegularGridInterpolator((spans, dd), blended)(np.array(np.meshgrid(ts, frac, indexing='ij')).transpose(1,2,0))
    x[0, :-1] = np.array([aft[abs(aft[:,1]-y)<4e-6,0].max() for y in ys])
    x[-1] = .0015
    side = np.concatenate([x[:,:,None], yz], axis=2)[:, ::-1, :]
    side[:,0] = forward
    side[:,-1] = lower
    center[:,0] = 0.
    right = np.concatenate([center[:,None], inner[:,None], side], axis=1)
    # The last ring lies on the original stem, and the aft ring lies on Z=70.
    return right, ts, t_belt


def make_part(instance, right, ts, t_belt, paint_hex=PAINT, inverted_seam=False):
    rings = np.concatenate([right, right[:, ::-1] * MIRROR], axis=1)
    p = (rings.max(axis=(0,1))+rings.min(axis=(0,1)))/2
    scale = np.ptp(rings, axis=(0,1))
    local = (rings-p)/scale
    count, width, _ = rings.shape
    half = width//2
    ends = {0:'RightDeckEdge', half-1:'RightBottomEdge', half:'LeftBottomEdge', width-1:'LeftDeckEdge'}
    columns = [dict(id=j+1, mirrorColumnId=width-j, semantic=ends.get(j,'None')) for j in range(width)]
    items = []
    sharp = {0, half-1, half, width-1}
    if not inverted_seam:
        sharp |= {1,2,width-3,width-2}
    belt_columns = (0,width-1) if inverted_seam else (half-1,half)
    for i, row in enumerate(local):
        end = i in (0,count-1)
        belt_knot = np.min(abs(ts[i]-t_belt)) < 1e-8
        points = [dict(id=i*width+j+1, modelPosition=dict(zip('xyz', q)),
                       longitudinalCorner=bool(end or (belt_knot and j in belt_columns)),
                       circumferentialCorner=j in sharp or end, isFixed=False)
                  for j,q in enumerate(row.tolist())]
        items.append(dict(id=i+1,points=points))
    c = [int(paint_hex[j:j+2], 16)/255 for j in (0,2,4)]
    paint = dict(color=dict(zip('rgba',c+[1])),specularLevel=1,isLight=False,deckType='None')
    data = dict(formatVersion=5, shape=dict(axisScale=dict(zip('xyz',scale.tolist())),columns=columns,rings=items,
                nextPointId=count*width+1,nextRingId=count+1,nextColumnId=width+1), edit=dict(mirrorEnabled=True),
                appearance={kind+'Paint':deepcopy(paint) for kind in ('deck','side','waterline','bottom')},
                collision=dict(zSegments=12,yLayers=5,mergeAdjacent=True),
                armor=dict(baseMillimetres=12.,nextRegionId=1,deckPresetRoleId=-1,beltPresetRoleId=-1,regions=[]))
    data['appearance'].update(waterlineLowerY=-.5, waterlineUpperY=-.5)
    part = ET.Element('part',id='1669',instanceId=str(instance))
    design = ET.SubElement(part,'advancedHullDesign',formatVersion='5')
    ET.SubElement(design,'payload').text=json.dumps(data,separators=(',',':'))
    ET.SubElement(part,'position',**dict(zip('xyz',(format(x,'.9g') for x in p))))
    ET.SubElement(part,'rotation',x='0',y='0',z='0')
    ET.SubElement(part,'scale',x='1',y='1',z='1')
    ET.SubElement(part,'color',hex=paint_hex,gloss='0')
    ET.SubElement(part,'armor',value='12')
    return part


def build_bow(parts, geometry, instance):
    remove = {i for i,v in geometry.items() if color(parts[i]) == PAINT and v[:,2].min()>=START-5e-6}
    assert all(parts[i].find('armor').get('value')=='12' and not parts[i].get('ignorePhysics') for i in remove)
    right, ts, t_belt = profile(geometry, parts, sorted(remove))
    # The inner deck bridge has the same width as 0.1 mm of the original roof.
    right[:,0,0] = .00005
    return make_part(instance, right, ts, t_belt), remove, right


def build_lower(parts, geometry, instance):
    red = '673E38'
    remove = {i for i,v in geometry.items() if color(parts[i]) == red and v[:,2].min()>=START-5e-6 and v[:,2].max()>START}
    assert all(parts[i].find('armor').get('value')=='12' and not parts[i].get('ignorePhysics') for i in remove)
    old = np.array([geometry[i] for i in sorted(remove)])
    points = old.reshape(-1,3)
    pos = points[points[:,0]>=0]
    upper = rails(pos, 0.)
    aft = pos[abs(pos[:,2]-START)<5e-6]
    ys = np.unique(aft[:,1].round(6))[::-1]
    candidates = [aft[abs(aft[:,1]-y)<.000001] for y in ys]
    aft = np.array([row[row[:,0].argmax()] for row in candidates])
    keel = pos[(pos[:,0]==0) & (pos[:,1]<-6.7)]
    stem = pos[(pos[:,0]>.001) & (pos[:,0]<.002) & (pos[:,2]>100.4)]
    keel = np.unique(np.r_[keel, stem[np.argmin(stem[:,1])][None]],axis=0)
    keel = keel[np.argsort(keel[:,2])]
    stem = np.unique(stem,axis=0)
    stem = stem[np.argsort(stem[:,1])]
    t_upper = (upper[:,2]-START)/(upper[-1,2]-START)
    t_keel = (keel[:,2]-START)/(keel[-1,2]-START)
    ts = np.unique(np.r_[t_upper,t_keel,.16,.4,.6,.75,.87,.945,.977])
    fraction = aft[:,1]/aft[-1,1]
    if len(aft)==len(stem):
        end_y, end_z = stem[::-1,1:].T
    else:
        end_y = fraction*stem[0,1]
        end_z = np.interp(end_y,stem[:,1],stem[:,2])
    tris = old[:,native.F].reshape(-1,3,3)
    dense_t,dense_f = np.linspace(0,1,201),np.linspace(0,1,141)

    def yz(t,f):
        kz = START + t*(keel[-1,2]-START)
        keel_y = interpolate(keel,kz)[:,:,1]
        stem_y = np.interp(f, fraction, end_y)
        stem_z = np.interp(f, fraction, end_z)
        y = keel_y*f + t*(stem_y - keel[-1,1]*f)
        z = START + t*(stem_z-START)
        return np.stack([y,z],axis=-1)

    grid = yz(dense_t[:,None],dense_f[None,:])
    sample = grid.copy()
    sample[:, -1, 0] += .00001
    sample[-1,:,1] -= .00005
    x = intersections(tris,sample.reshape(-1,2),(1,2),0).reshape(grid.shape[:2])
    assert np.isfinite(x).all(),sample[np.where(~np.isfinite(x))][:12]
    filtered = gaussian_filter(x,(2.8,2.3),mode='nearest')
    weight = np.minimum(1., dense_t/.13)[:,None]*np.minimum(1.,(1.-dense_t)/.08)[:,None]
    weight = weight*np.minimum(1.,dense_f/.12)[None,:]*np.minimum(1.,(1.-dense_f)/.11)[None,:]
    from scipy.interpolate import RegularGridInterpolator
    fitted = RegularGridInterpolator((dense_t,dense_f),x+(filtered-x)*weight)
    q = yz(ts[:,None],fraction[None,:])
    xx = fitted(np.array(np.meshgrid(ts,fraction,indexing='ij')).transpose(1,2,0))
    right = np.concatenate([xx[:,:,None],q],axis=2)
    right[:,0] = interpolate(upper,START+ts*(upper[-1,2]-START))
    right[:,-1] = interpolate(keel,START+ts*(keel[-1,2]-START))
    right[0] = aft
    right[-1] = np.c_[np.full(len(end_y),.0015),end_y,end_z]
    right[:,-1,0] = np.maximum(.00005,right[:,-1,0])
    return make_part(instance,right,ts,t_upper,red,inverted_seam=True),remove,right


def evaluated_meshes(filename, parts):
    result = {}
    with filename.open(encoding='utf-8-sig') as data:
        for line in data:
            _, ident, n_vertices, n_faces = line.split()
            v = np.array([list(map(float, data.readline().split()[1:])) for _ in range(int(n_vertices))])
            f = np.array([list(map(int, data.readline().split()[1:])) for _ in range(int(n_faces))])
            part = parts[int(ident)]
            center = np.array([float(part.find('position').get(k)) for k in 'xyz'])
            result[int(ident)] = (v + center, f[:, :3], f[:, 3])
    return result


if __name__ == '__main__':
    _, p, g = read(D/'input.na')
    out = ET.Element('root')
    ship = ET.SubElement(out,'ship')
    for j, build in enumerate((build_bow,build_lower),1):
        part, remove, right = build(p,g,max(p)+j)
        print(len(remove), right.shape)
        ship.append(part)
    ET.ElementTree(out).write(D/'bow.na',encoding='utf-8',xml_declaration=True)
