from collections import Counter, defaultdict
from copy import deepcopy
from itertools import permutations, product
from pathlib import Path
import json
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V45'))
import build_v45 as fittings
from build_v45 import B, ET, N, OBJ, LIVE, check_forward, digest, group_ids, np, read, same_xml, write_json
from build_v45 import bearing_data, floor_surface, height, obj, stock
from build_v38 import PAIRS, write_vertices
from check_v41 import point_distances
from scipy.spatial import ConvexHull, QhullError
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

BASE = D/'input_user_V44.na'
MODEL = D/'Grozovoi_V46.na'
GEOMETRY = D/'Native_Fittings.npz'
SOURCE_HASH = '0d0e51ad35e0a55d8e302e281202897a9b4bc339ef93eb43e7a25bde922b09b3'
PART_LIMIT = 4600
RED_STERN = {11656,11657,11680,11681,11753,11754,11757,11758,11761,11762,11769,11770}
GREEN = {1376,1377,1386,1388,1390,1392,1395,1406}
COLOR_STEEL = '657580'
COLOR_DARK = '374048'
COLOR_TRACK = '41525E'

def prefab_meshes():
    with np.load(GEOMETRY) as z:
        return fittings.prefabs() | {k[1:]:(z[k],z['f'+k[1:]]) for k in z.files if k.startswith('v')}


def split(tris):
    v,ind=np.unique(tris.reshape(-1,3).round(5),axis=0,return_inverse=True)
    faces=ind.reshape(-1,3)
    graph=coo_matrix((np.ones(faces.size),(faces.flatten(),np.roll(faces,1,axis=1).flatten())),
                     shape=(len(v),len(v))).tocsr()
    _,label=connected_components(graph,directed=False)
    labels=label[faces[:,0]]
    return [tris[labels==i] for i in np.unique(labels)]


class Edit:
    def __init__(self):
        self.root,self.ship,self.parts=read(BASE)
        self.groups=group_ids(self.ship)
        self.group_elements={g.get('name'):g for g in self.ship.findall('partGroups/group')}
        self.next_id=max(self.parts)+1
        self.added={}
        self.removed={}
        self.changed={}

    def drop(self,i,reason):
        self.ship.remove(self.parts.pop(i))
        for members in self.groups.values():
            if i in members:
                members.remove(i)
        self.removed[i]=reason

    def put(self,part,group,reason):
        i=self.next_id
        self.next_id+=1
        part.set('instanceId',str(i))
        self.ship.insert(0,part)
        self.parts[i]=part
        self.groups[group].append(i)
        self.added[i]=reason
        return i

    def remember(self,i,reason):
        self.changed.setdefault(i,[]).append(reason)

    def export(self):
        for group,members in self.groups.items():
            self.group_elements[group].set('ids',','.join(map(str,members)))
        self.ship.set('description','Grozovoi V46 | Stern closure, tracks and boat handling')
        ET.indent(self.root,space='  ')
        ET.ElementTree(self.root).write(MODEL,encoding='utf-8',xml_declaration=True)


def forward(v):
    t=v[N.F[:2]]
    return v[:4,2].mean()>v[4:,2].mean()+1e-9 and np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,2].sum()>1e-10


def cube_permutations():
    std=np.array(list(product((0,1),repeat=3)))
    for axes in permutations(range(3)):
        for flip in std:
            yield (np.bitwise_xor(std[:,axes],flip)@[4,2,1]).astype(int)

CUBE_ORDERS=list(cube_permutations())


def points_close(points,tri):
    return float(point_distances(points,tri).max())


def surface_samples(t):
    return np.r_[t.reshape(-1,3),t.mean(1),(t+np.roll(t,1,axis=1)).reshape(-1,3)*.5]


def repair_user_indices(edit):
    fixed={}
    for i,p in edit.parts.items():
        if p.get('id')!='701':
            continue
        v,f=N.mesh(p)
        if forward(v):
            continue
        original=v[f]
        for path in CUBE_ORDERS:
            q=v[path]
            if not forward(q) or N.volume(q,f)<=0:
                continue
            revised=q[f]
            change=max(points_close(surface_samples(revised),original),points_close(surface_samples(original),revised))
            if change <= 1e-6:
                write_vertices(p,q)
                edit.remember(i,'701 重新编号')
                fixed[i]=change
                break
        else:
            raise ValueError(('Cannot preserve 701 boundary',i))
    return fixed


# The inward lip tops are real, existing shell vertices. Move all deck users of
# those corners together; this keeps the drop into the two original recesses.
STERN_JOINTS = (
    ([1.8476,3.7245,-67.226],[1.839,3.7185,-67.2315]),
    ([2.7435,3.708,-67.101],[2.7405,3.702,-67.1085]),
    ([4.102,3.6515,-66.783],[4.1115,3.651,-66.789]),
    ([5.4675,3.569,-66.329],[5.475,3.5625,-66.339]),
    ([5.5155,3.5655,-64.9995],[5.5215,3.558,-64.998]),
)


def stern(edit):
    _,_,ref=read(fittings.PREVIOUS/'Grozovoi_V44.na')
    repaired={}
    repl=[(np.array(a)*sign,np.array(b)*sign) for a,b in STERN_JOINTS
          for sign in ([1,1,1],[-1,1,1])]
    for i in (11695,40,11753,11754,11761,11762):
        v,f=N.mesh(edit.parts[i])
        pairs = ((1,0),(3,2),(5,4),(7,6)) if i==40 else PAIRS[i]
        for top,bottom in pairs:
            for a,b in repl:
                if np.linalg.norm(v[top]-a)<.00012:
                    v[top]=b
                    v[bottom]=b-[0,.024,0]
                    break
        assert forward(v) and N.volume(v,f)>0
        write_vertices(edit.parts[i],v)
        repaired[i]=v
        edit.remember(i,'艉甲板闭合至艉板里缘')
    for i in RED_STERN:
        assert edit.parts[i].find('color').get('hex')=='FF0000'
        edit.parts[i].find('color').set('hex',ref[i].find('color').get('hex'))
        edit.remember(i,'恢复标记前配色')
    shell_pairs=((11753,11560),(11754,11559),(11761,11550),(11762,11549))
    return repaired,shell_pairs


def cap(points,deck):
    # Input contains two measured lateral locations with bottom/top vertices.
    q=np.array(points,float)
    for k in (0,1):
        a,b=k,k+2
        x,z=q[a,[0,2]]
        target=q[a,1]
        patch=deck[(deck[:,:,1].max(1)>=target-.18)&(deck[:,:,1].min(1)<=target+.2)]
        h=height(patch,[[x,z]])[0]
        if np.isfinite(h) and abs(h-target)<.14:
            q[[a,b],1]+=h-target-.008
    return q


def ship_floor(parts,groups):
    # Instance 40 is the port wood deck moved out of the group by the user.
    extra = [40] if 40 not in groups['Deck'] else []
    return floor_surface(parts,groups|{'Deck':groups['Deck']+extra})


def wave(x1,z1,x2,z2,base,top):
    return [[x1,base,z1],[x2,base,z2],[x1,top,z1],[x2,top,z2]]


INNER_RUN = (
    (4.4565,-45.4995,4.476,-45.4995,3.5355,3.6015),
    (4.4565,-47.2335,4.476,-47.2335,3.5355,3.6015),
    (4.362,-49.116,4.3815,-49.1175,3.540,3.606),
    (4.167,-50.676,4.1865,-50.6805,3.552,3.618),
    (3.8595,-52.275,3.8775,-52.281,3.570,3.636),
    (3.189,-54.486,3.207,-54.495,3.6135,3.6795),
    (2.874,-54.8655,2.8875,-54.882,3.630,3.696),
    (2.4765,-55.041,2.481,-55.0605,3.6435,3.711),
    (1.7475,-55.0485,1.7475,-55.068,3.669,3.735),
    (.831,-55.0485,.831,-55.068,3.702,3.768),
    (0.,-55.0485,0.,-55.068,3.717,3.789),
)

OUTER_RUN = (
    (5.118,-45.4995,5.139,-45.4995,3.489,3.5565),
    (5.118,-47.2335,5.139,-47.2335,3.4905,3.5565),
    (5.0235,-49.116,5.0445,-49.1175,3.4965,3.5625),
    (4.830,-50.676,4.8495,-50.6805,3.507,3.573),
    (4.521,-52.275,4.5405,-52.281,3.5235,3.591),
    (2.6295,-58.4985,2.649,-58.5045,3.6405,3.7065),
    (2.0445,-60.393,2.064,-60.399,3.642,3.708),
    (1.743,-61.671,1.7625,-61.674,3.642,3.708),
    (1.5765,-63.0855,1.596,-63.087,3.6405,3.7065),
    (1.5765,-64.9965,1.596,-64.9965,3.630,3.7005),
    (1.5765,-66.8505,1.596,-66.8505,2.6115,2.679),
)


def vertex_part(points, color, physics=False):
    v=np.asarray(points,float)
    for order in CUBE_ORDERS:
        p=v[order]
        if forward(p) and N.volume(p,N.F)>1e-8:
            return N.make_vertex_hull(0,p,color=color,armor=8,physics=physics,decimals=9),p
    raise ValueError(('no forward 701',v))


def tracks(edit,source):
    remove=[1376,1377,1378,1379,1380,1381,1382,1383,1384,1385,1386,1387,
            1388,1389,1390,1391,1392,1393,1395,1400,1403,1404,1406]
    for i in edit.groups['Deck Edges']:
        q=edit.parts[i]
        if q.get('id')!='701' or q.find('color').get('hex')!='5B3832':
            continue
        v,_=N.mesh(q)
        l,h=v.min(0),v.max(0)
        if -52.2 <= l[2] < -45 and h[2]<-45 and -5.15<l[0] and h[0]<-4.5 and h[1]<3.68:
            if i not in remove:
                remove.append(i)
    assert GREEN<=set(remove)
    for i in remove:
        edit.drop(i,'原导轨断续段')
    deck=ship_floor(edit.parts,edit.groups)
    all_rails=[]
    components=split(source['stern_34'])
    for family,refs,sequence in (('内侧',(96,96),INNER_RUN),('外侧',(242,56),OUTER_RUN)):
        for sign in (1,-1):
            src=components[refs[0 if sign==1 else 1]]
            measured=[np.array(wave(*spec))*[sign,1,1] for spec in sequence]
            if family=='外侧':
                measured[-2][2:,2]-=.009
                measured[-1][2:,2]-=.0285
            close=points_close(np.concatenate(measured),src)
            assert close<=.004, (family,sign,close)
            stations=[cap(q,deck) for q in measured]
            ids=[]
            for a,b in zip(stations,stations[1:]):
                part,v=vertex_part(np.r_[a,b],COLOR_TRACK)
                i=edit.put(part,'Deck Edges',f'{family}导轨')
                ids.append(i)
            all_rails.append({'type':family,'side':sign,'ids':ids,'stations':np.array(stations).tolist(),
                              'source_corner_m':close})
    return all_rails


def part_signature(part,groups):
    excluded={'instanceId'}
    return (tuple(sorted((k,v) for k,v in part.attrib.items() if k not in excluded)),
            tuple((n.tag,tuple(sorted(n.attrib.items()))) for n in part
                  if n.tag not in ('position','rotation','scale','vertexData')),groups)


def hull_equations(v):
    try:
        return ConvexHull(v).equations,ConvexHull(v).volume
    except QhullError:
        return None,None


def merge_shell(edit):
    hull_groups = {'Hull Midbody','Bow Hull','Stern Hull'}
    belonging=defaultdict(list)
    for group,ids in edit.groups.items():
        for i in ids:
            belonging[i].append(group)
    referenced=set()
    for q in edit.ship.iter():
        for k,v in q.attrib.items():
            if (k.lower().endswith('id') or k.lower() in ('primary','part')) and k not in ('id','instanceId') and v.isdecimal():
                referenced.add(int(v))
    candidates={}
    for i,q in edit.parts.items():
        if (q.get('id')!='701' or not hull_groups.intersection(belonging[i]) or i in referenced
            or not set(q.attrib)<= {'id','instanceId','ignorePhysics'} or i in RED_STERN or i in edit.changed):
            continue
        v=N.mesh(q)[0]
        if not forward(v):
            continue
        candidates[i]=(v,part_signature(q,tuple(belonging[i])))
    output=[]
    # Reuse shared forward/back faces. Rebuild the candidate index after each pass
    # so a newly joined bay can join its next genuinely coplanar neighbour.
    for _ in range(3):
        indexed=defaultdict(list)
        for i,(v,sig) in candidates.items():
            key=tuple(sorted(tuple(k) for k in v[:4].round(4)))
            indexed[(key,sig)].append(i)
        for i in list(candidates):
            if i not in candidates:
                continue
            a,sig=candidates[i]
            key=tuple(sorted(tuple(k) for k in a[4:].round(4)))
            for j in indexed.get((key,sig),()):
                if i==j or j not in candidates:
                    continue
                b,_=candidates[j]
                d=np.linalg.norm(a[4:,None]-b[None,:4],axis=2)
                ordering=d.argmin(axis=1)
                seam=d.min(axis=1).max()
                if len(set(ordering))!=4 or seam>.00025:
                    continue
                v=np.r_[a[:4],b[4:][ordering]]
                if not forward(v):
                    continue
                av,bv,vv=(N.volume(m,N.F) for m in (a,b,v))
                if abs(vv-av-bv)>max(2e-7,1e-4*vv) or min(av,bv,vv)<1e-7:
                    continue
                geometries=[hull_equations(m) for m in (a,b,v)]
                if any(planes is None or abs(real-q)>max(3e-7,1.e-4*q)
                       for (planes,real),q in zip(geometries,(av,bv,vv),strict=True)):
                    continue
                equations=geometries[-1][0]
                inside=(np.r_[a,b]@equations[:,:3].T+equations[:,3]).max()
                if inside>.00035:
                    continue
                err=points_close(surface_samples(v[N.F]),np.r_[a[N.F],b[N.F]])
                if err>.00045:
                    continue
                write_vertices(edit.parts[i],v)
                edit.remember(i,'同属性连续壳段并体')
                edit.drop(j,'同属性相邻壳段并入 '+str(i))
                candidates[i]=v,sig
                del candidates[j]
                output.append({'removed':j,'kept':i,'seam_m':float(seam),'exterior_sample_m':err,
                               'relative_volume_change':float((vv-av-bv)/vv)})
                break
    return output


def hull_qa(parts,stern_geom,sets):
    out=[]
    pairs=[*sets,(11656,11680),(11657,11681),(11680,11769),(11681,11770),
           (11769,11758),(11770,11757),(11758,11766),(11757,11765),
           (11761,11636),(11762,11635),(40,11762),(11695,11761),(40,11754),(11695,11753)]
    for deck_id,shell_id in pairs:
        v,_=N.mesh(parts[deck_id]); shell,_=N.mesh(parts[shell_id])
        candidates=np.linalg.norm(v[:,None]-shell[None,:],axis=2)
        a,b=np.nonzero(candidates<.001)
        assert len(set(a))>=2,(deck_id,shell_id,candidates.min(1))
        distances=points_close(np.linspace(v[a[0]],v[a[1]],61),shell[N.F])
        assert distances<=.001,(deck_id,shell_id,distances)
        out.append({'deck':deck_id,'hull':shell_id,'seam_m':distances})
    for i in stern_geom:
        actual,f=N.mesh(parts[i])
        assert np.max(abs(actual-stern_geom[i]))<.0001 and N.volume(actual,f)>0
    return out


def rail_qa(parts,rails):
    out=[]
    for row in rails:
        stations=np.array(row['stations'])
        widths=np.linalg.norm(stations[:,0]-stations[:,1],axis=1)
        nodes=[N.mesh(parts[i])[0] for i in row['ids']]
        distances=[]
        for j,(a,b) in enumerate(zip(nodes,nodes[1:])):
            edge=stations[j+1]
            for p in edge:
                dx=min(np.linalg.norm(a-p,axis=1))
                dy=min(np.linalg.norm(b-p,axis=1))
                distances.append(dx+dy)
        gap=max(distances,default=0.)
        assert gap<.001 and widths.min()>.01
        out.append({'type':row['type'],'side':row['side'],'parts':row['ids'],
                    'max_seam_m':float(gap),'source_corner_m':row['source_corner_m']})
    return out

