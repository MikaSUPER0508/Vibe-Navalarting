from copy import deepcopy

from bow import D, PAINT, intersections, np, native, color
from scipy.optimize import linprog
from scipy.sparse import coo_matrix, hstack, vstack

START = -60.
WOOD = '675B4A'


def cap_triangles(triangles, minimum=.94):
    n = np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0])
    return triangles[n[:,1]>minimum*np.linalg.norm(n,axis=1)]


def frame(group, front):
    corners = np.array([group[0][[1,0]] if front else group[0][[5,4]],
                        group[2][[1,0]] if front else group[2][[5,4]]])
    edge, shoulder, ridge = corners[1,1], corners[1,0], corners[0,0]
    foot = group[2][2 if front else 6]
    return foot,edge,shoulder,ridge


def span_stacks(geometry):
    def row(top,bottom):
        return np.array([top, top*[-1,1,1], bottom, bottom*[-1,1,1]])

    records, edges, shoulders = [], [], []
    for first in range(1084,1136,4):
        members = list(range(first, first+4))
        old = [geometry[i] for i in members]
        aft, fore = frame(old,False), frame(old,True)
        # Three continuous full-width lifts, in the same order as the demo.
        # Reuse the existing structural IDs and their material and armor.
        values = {i: np.r_[row(fore[k+1],fore[k]),row(aft[k+1],aft[k])]
                  for k,i in enumerate(members[:3])}
        records.append((members,values))
        if not edges:
            edges.append(aft[1]); shoulders.append(aft[2])
        edges.append(fore[1]); shoulders.append(fore[2])
    return records,np.array(edges),np.array(shoulders)


def sections(roof, z):
    edges = np.array([[0,1],[1,2],[2,0]])
    a, b = roof[:,edges[:,0]], roof[:,edges[:,1]]
    crossing = (np.minimum(a[:,:,2],b[:,:,2])<=z)&(z<=np.maximum(a[:,:,2],b[:,:,2]))
    crossing &= abs(b[:,:,2]-a[:,:,2])>1e-9
    a,b = a[crossing],b[crossing]
    return a + ((z-a[:,2])/(b[:,2]-a[:,2]))[:,None]*(b-a)


def grids(aft_wood_ids, g, edges, shoulders, bow_roof, bow_right):
    # Main-deck stations are tied to the structural bays. Deck stations on the
    # bow follow broad changes of curvature instead of every spline station.
    end_zs = [76.,80.573,85.,89.403,93.,96.5,99.191,102.,104.55,106.65]
    for z in end_zs:
        s = sections(bow_roof,z)
        q = s[np.argmax(s[:,0])]
        edges = np.r_[edges,q[None]]
        sx = np.interp(z,bow_right[:,1,2],bow_right[:,1,0])
        shoulders = np.r_[shoulders,[[sx,0,z]]]
    widths = edges[:,0]-np.minimum(.20,.20*edges[:,0])
    widths[0] = max(abs(g[i][:,0]).max() for i in aft_wood_ids)
    shoulders[:,0] = np.minimum(shoulders[:,0],.85*widths)
    rings = np.stack([-widths,-shoulders[:,0],np.zeros(len(widths)),shoulders[:,0],widths],axis=1)
    # Keep the last two bays full-width where the crown is practically flat.
    nose = len(edges)-3
    xz = np.array([(x,z) for j,(xs,z) in enumerate(zip(rings,edges[:,2]))
                   for x in (xs if j<=nose else xs[[0,-1]])])
    tiles = []
    for s in range(nose):
        for k in range(4):
            l,h=s*5+k,(s+1)*5+k
            tiles.append([h+1,h,l+1,l])
    for s in range(nose,len(edges)-1):
        aft = [nose*5,nose*5+4] if s==nose else [nose*5+5+2*(s-nose-1),nose*5+6+2*(s-nose-1)]
        fore = [nose*5+5+2*(s-nose),nose*5+6+2*(s-nose)]
        tiles.append([fore[1],fore[0],aft[1],aft[0]])
    return xz,np.array(tiles),edges,nose


def bary(n):
    return np.array([(i/n,j/n,(n-i-j)/n) for i in range(n+1) for j in range(n-i+1)])


def samples(xz, tiles, support, density, sky=None):
    triangles = tiles[:,[[1,0,3],[3,0,2]]].reshape(-1,3)
    b = bary(density)
    xzq = (b @ xz[triangles]).reshape(-1,2)
    ys = intersections(support, xzq, (0,2), 1)
    if sky is None:
        assert np.isfinite(ys).all(), xzq[~np.isfinite(ys)][:10]
        active = np.isfinite(ys)
    else:
        cover = intersections(sky,xzq,(0,2),1)
        active = np.isfinite(ys) & (cover <= ys+.40)
    columns = np.repeat(triangles, len(b), axis=0)
    weights = np.tile(b,(len(triangles),1))
    n = active.sum()
    a = coo_matrix((weights[active].ravel(),(np.repeat(np.arange(n),3),columns[active].ravel())),
                   shape=(n,len(xz))).tocsr()
    return a,xzq[active],ys[active]


def solve_deck(a, roof_y, relief, limits, straight=None, min_thickness=.024):
    rows,cols = a.shape
    one = np.ones((rows,1))
    inequalities = vstack([hstack([-a,one*0]),hstack([a,-one])]).tocsr()
    bounds = np.r_[-roof_y-relief,roof_y-.0002]
    common = {} if straight is None else dict(A_eq=straight,b_eq=np.zeros(len(straight)))
    v = np.r_[np.zeros(cols),1.]
    sol = linprog(v,A_ub=inequalities,b_ub=bounds,bounds=limits+[(min_thickness,None)],method='highs',**common)
    if not sol.success:
        raise ValueError(sol.message)
    thickness = float(sol.x[-1]+.0006)
    weights = np.asarray(a.sum(0)).ravel()
    sol2 = linprog(np.r_[weights,0],A_ub=inequalities,b_ub=bounds,
                   bounds=limits+[(thickness,thickness)],method='highs',**common)
    return (sol2.x if sol2.success else sol.x)[:-1],thickness


def boards(xz, y, tiles, thickness):
    result = []
    points=np.c_[xz[:,0],y,xz[:,1]]
    depth = np.broadcast_to(thickness,(len(xz),))
    for tile in tiles:
        q=points[tile]
        bottom = q.copy()
        bottom[:,1] -= depth[tile]
        v=np.concatenate([q[:2],bottom[:2],q[2:],bottom[2:]])
        result.append(v)
    return result


def main_deck(old_panels, g, edges, shoulders, steel, bow_roof, bow_right):
    xz,tiles,edges,nose = grids(old_panels,g,edges,shoulders,bow_roof,bow_right)
    side = {round(x,5): y for i in old_panels for x,y,z in g[i][[0,1]] if abs(z-START)<1e-5}
    limits = [(None,None)]*len(xz)
    for j,(x,z) in enumerate(xz[:5]):
        p = min(side,key=lambda a: abs(x-a))
        assert abs(x-p)<.0001
        limits[j] = (side[p],side[p])
    roof = np.r_[steel,bow_roof]
    a,query,heights = samples(xz,tiles,roof,16)
    relief = .004 + .009*np.clip((query[:,1]-START)/10,0,1)
    relief[query[:,1] < START+.01] = .0008
    start = 5*nose
    straight = np.zeros((3,len(xz)+1))
    for j in range(1,4):
        frac = (xz[start+j,0]-xz[start,0])/(xz[start+4,0]-xz[start,0])
        straight[j-1,[start,start+j,start+4]] = [frac-1,1,-frac]
    y, thickness = solve_deck(a,heights,relief,limits,straight)
    panel_relief = a@y-heights
    depth = np.full(len(xz),.024)
    rows_per_panel = 2*len(bary(16))
    for tile,values in zip(tiles,panel_relief.reshape(-1,rows_per_panel)):
        needed = max(values)+.002
        # Share bottom depth across each full station, including bow panels
        # that meet a wider subdivided former at the last shoulder.
        for z in np.unique(xz[tile,1]):
            at = xz[:,1]==z
            depth[at] = np.maximum(depth[at],needed)
    aft_depth = {round(g[i][k,0],5):g[i][k,1]-g[i][k+2,1] for i in old_panels for k in (0,1)}
    depth[:5] = [aft_depth[min(aft_depth,key=lambda a:abs(a-x))] for x in xz[:5,0]]
    return boards(xz,y,tiles,depth),edges,(float(depth.min()),float(depth.max()))


def quarterdeck(g, support, sky):
    ids = [2871,2872,2873,2874]
    v = np.array([g[i] for i in ids])
    # Each 701 was written positive-X corner first. Sort both end rings
    # left to right and match aft heights to the already-saved shared edge.
    points = [np.r_[v[0,k+1][None],v[:,k]] for k in [4,0]]
    xz = np.r_[points[0][:,[0,2]], points[1][:,[0,2]]]
    assert xz.shape==(10,2)
    tiles = np.array([[k+6,k+5,k+1,k] for k in range(4)])
    a,query,ys = samples(xz,tiles,support,28,sky)
    limits = [(y,y) for y in points[0][:,1]] + [(5.020,5.040),(5.443,5.443),(5.50,5.50),
                                                (5.443,5.443),(5.020,5.040)]
    y, thickness = solve_deck(a,ys,np.full(len(ys),.001),limits,min_thickness=.052238)
    assert thickness<.10,thickness
    result = boards(xz,y,tiles,thickness)
    # Preserve the saved bottom edge at the boundary with the previous bay.
    for q in result:
        q[6:,1] = q[4:6,1]-.052238
    return dict(zip(ids,result))


def narrow_edges(edges):
    end = np.searchsorted(edges[:,2],80.)
    nodes = edges[:end+1].copy()
    trim = []
    for sign in [1,-1]:
        frames = []
        for x,y,z in nodes:
            rise = .11 * min(1.,(z+60)/10,(nodes[-1,2]-z)/10)
            outer_x,inner_x = x-.025,x-.080
            outer_y = y+.001
            inner_y = y+.006
            frame = [[outer_x,outer_y+rise,z],[inner_x,inner_y+rise,z],
                     [outer_x,outer_y-.025,z],[inner_x,inner_y-.025,z]]
            frames.append(np.array(frame)*[sign,1,1])
        for a,b in zip(frames,frames[1:]):
            q = np.r_[b,a]
            trim.append(q if sign==1 else q[[1,0,3,2,5,4,7,6]])
    return trim


def vertex_part(template, ident, world):
    result = deepcopy(template)
    result.set('instanceId',str(ident))
    origin = np.round(world.mean(0)*16)/16
    def fmt(value):
        return format(float(np.float32(value)),'.9g')
    for label,xyz in zip(native.PRE,world-origin):
        for key,val in zip('xyz',xyz):
            result.find('vertexData').set(label+key,fmt(val))
    for key,val in zip('xyz',origin):
        result.find('position').set(key,fmt(val))
        result.find('scale').set(key,'1')
        result.find('rotation').set(key,'0')
    return result
