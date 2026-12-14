from pathlib import Path
from collections import Counter, defaultdict
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
import copy

import numpy as np

D = Path(__file__).resolve().parent
PROJECT = D.parents[1]
sys.path[:0] = [str(D.parent / 'thunder_hull_rebuild'), str(D.parent / 'thunder_stage1')]
from build import N, HULL, DECK, label_hull
from survey import T, V, C, cut
from meshops import compact, normal, unit, pair_faces, simplify, merge_straight_strips, jacobian_min
from orientation import orient
import verify as preview

LIVE = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/雷暴_船体_重制.na'
INPUT = D / 'Marked Input.na'
OUT = PROJECT / 'OUTPUT'
OUT.mkdir(exist_ok=True)
MODEL = OUT / 'Grozovoi_V2.na'
SAVED = np.load(D.parent / 'thunder_hull_rebuild/build_sections.npz')
AFT = -28.0
CAP = -64.24
BOW = 56.7
BOW_RAW = 58.25
BOW_BAND = 2.6
MARK = {'FF0000', 'FFFF00', '00FF00', 'FF00FF', '0000FF'}
ANCHOR = '22282B'
GROUPS = ['Hull Midbody', 'Deck', 'Stern Hull', 'Bow Hull', 'Anchor Recesses',
          'Upper Screens', 'Hull Fittings', 'Bow Anchors', 'Deck Edges', 'Shafts and Rudder']
GROUP_MAP = dict(zip(['船壳放样', '甲板', '反曲艉底与艉封口', '艏柱与锚窝', '舷侧锚窝',
                      '甲板舷墙', '船体附属件', '左舷铁锚', '甲板凸起', '右舷铁锚'],
                     GROUPS[:9] + ['Bow Anchors']))

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def clip(poly, axis, bound, sign):
    if not len(poly):
        return poly
    da = (poly[:, axis] - bound) * sign
    result = []
    for i, b in enumerate(poly):
        a = poly[i-1]
        a_in, b_in = da[i-1] >= -1.e-10, da[i] >= -1.e-10
        if a_in != b_in:
            p = a + (b-a) * (da[i-1] / (da[i-1] - da[i]))
            p[axis] = bound
            result.append(p)
        if b_in:
            result.append(b)
    return np.array(result)

def polygon_mesh(triangles, bounds):
    result = []
    for t in triangles:
        p = t
        for axis, bound, sign in bounds:
            p = clip(p, axis, bound, sign)
        result.extend(p[[0,i,i+1]] for i in range(1, len(p)-1))
    xyz = np.array(result).round(8).reshape(-1,3)
    p, f, _ = compact(xyz, np.arange(len(xyz)).reshape(-1,3))
    return p, f

def cross_values(seg, axis, where, value):
    u = seg[:, :, axis]
    q = seg[:, :, value]
    hit = (u.min(1) <= where+1e-8) & (u.max(1) >= where-1e-8)
    u, q = u[hit], q[hit]
    d = np.diff(u,axis=1)[:,0]
    valid = abs(d)>1e-8
    fraction = (where-u[valid,0])/d[valid]
    return np.r_[q[valid,0]+fraction*(q[valid,1]-q[valid,0]), q[~valid].ravel()]

def interp_polyline(row, coord, value, column):
    return float(np.interp(value, row[:,coord], row[:,column]))

def top_cut(z):
    seg, ix = cut(T, z)
    n = normal(T[ix])
    deck = seg[(n[:,1]>abs(n[:,0])*1.18)&(n[:,1]>1e-8)&(seg[:,:,1].mean(1)>2.48)]
    p = deck.reshape(-1,3)
    p = p[p[:,1]<4.0] if z < 0 else p
    rim = p[np.argmax(p[:,0])]
    return seg, deck, rim

def pair_outline(a, b):
    sa = np.r_[0,np.cumsum(np.linalg.norm(np.diff(a,axis=0),axis=1))]
    sb = np.r_[0,np.cumsum(np.linalg.norm(np.diff(b,axis=0),axis=1))]
    sa /= sa[-1]
    sb /= sb[-1]
    i = j = 0
    while i < len(a)-1 or j < len(b)-1:
        at = sa[i+1] if i+1 < len(a) else np.inf
        bt = sb[j+1] if j+1 < len(b) else np.inf
        if abs(at-bt) <= .046:
            yield np.array([a[i],b[j],b[j+1],a[i+1]])
            i += 1
            j += 1
        elif at < bt:
            yield np.array([a[i],b[j],a[i+1]])
            i += 1
        else:
            yield np.array([a[i],b[j],b[j+1]])
            j += 1

class Model:
    def __init__(self):
        self.root = ET.parse(INPUT).getroot()
        self.ship = self.root.find('ship')
        self.old = {int(p.get('instanceId')):p for p in self.ship.findall('part')}
        self.ids = defaultdict(list)
        self.properties = {}
        self.outer = defaultdict(list)
        self.next_id = max(self.old)+1
        self.stations = {}
        self.baseline_groups = {}
        self.deck_edge_offsets = []
        for g in self.ship.findall('./partGroups/group'):
            for i in g.get('ids').split(','):
                self.baseline_groups[int(i)] = g.get('name')
        self.ship.remove(self.ship.find('partGroups'))
        for p in self.old.values():
            self.ship.remove(p)

    def add(self, p, group):
        i = int(p.get('instanceId'))
        self.ids[group].append(i)
        self.ship.append(p)
        return i

    def vertex(self, points, group, color, valid=True, ignore=False, armor='12'):
        v = np.asarray(points)
        if N.volume(v,N.F) < 0:
            v = v[[1,0,3,2,5,4,7,6]]
        if N.volume(v,N.F) <= 1e-9:
            raise ValueError(('Zero volume', group, v.round(5).tolist()))
        v = orient(v)
        if valid and jacobian_min(v[:4], v[4:]) < -3e-9:
            raise ValueError(('Folded hull',group,v.round(5).tolist()))
        p = ET.Element('part',id='701',instanceId=str(self.next_id))
        if ignore:
            p.set('ignorePhysics','true')
        fmt = lambda x: format(float(np.float32(x)),'.9g') if abs(x)>1e-10 else '0'
        pivot = np.round(v.mean(0)*4)/4
        ET.SubElement(p,'vertexData',**{k+a:fmt(v[j,i]-pivot[i]) for j,k in enumerate(N.PRE) for i,a in enumerate('xyz')},sym='None')
        ET.SubElement(p,'position',**dict(zip('xyz',map(fmt,pivot))))
        ET.SubElement(p,'rotation',x='0',y='0',z='0')
        ET.SubElement(p,'scale',x='1',y='1',z='1')
        ET.SubElement(p,'color',hex=color,gloss='0')
        ET.SubElement(p,'armor',value=str(armor))
        self.next_id += 1
        return self.add(p,group)

    def patch(self, ext, inner, group, color):
        ext, inner = np.asarray(ext), np.asarray(inner)
        if len(ext)==3:
            a,b,c = ext
            i,j,k = inner
            ext = np.array([a,b,(a+c)/2,c])
            inner = np.array([i,j,(i+k)/2,k])
        else:
            ext,inner = ext[[0,1,3,2]],inner[[0,1,3,2]]
        i = self.vertex(np.r_[ext,inner],group,color)
        self.outer[group].extend((i,t) for t in ext[[[0,1,2],[2,1,3]]])
        return i

    def round(self, a, b, ra, rb, group, color=HULL):
        p = N.make_round_hull(self.next_id,a,ra,b,rb,color=color,armor=12,decimals=7)
        self.next_id += 1
        return self.add(p,group)

    def freeform_shaft(self, sign):
        petro = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/USSR Petropavlovsk.na'
        source = ET.parse(petro).find("./ship/part[@id='1669']")
        payload = json.loads(source.findtext('./advancedHullDesign/payload'))
        stations = np.array([-33.7, -35.2, -38.5, -44.0, -49.0, -53.5, -55.96, -56.19])
        source_z = np.array([-33.7, -38.5, -55.96, -56.19])
        source_r = np.array([.14, .354, .409, .328])
        radii = np.interp(stations, source_z[::-1], source_r[::-1])
        centers = np.array([[sign*(3.416-.0424*(z+40.0)), -2.603-.0197*(-z-40.0), z]
                            for z in stations])
        points = []
        for center, radius in zip(centers, radii):
            half = np.linspace(np.pi/2, -np.pi/2, 16)
            right = np.column_stack([radius*np.cos(half), radius*np.sin(half), np.zeros(16)])
            right += center
            left = right[::-1].copy()
            left[:, 0] = 2*center[0] - left[:, 0]
            points.append(np.concatenate([right, left]))
        points = np.asarray(points)
        center = (points.max(axis=(0, 1)) + points.min(axis=(0, 1))) / 2
        axis_scale = np.maximum(np.ptp(points.reshape(-1, 3), axis=0), .1)
        width = points.shape[1]
        semantics = ['None'] * width
        semantics[0], semantics[width//2-1], semantics[width//2], semantics[-1] = [
            'RightDeckEdge', 'RightBottomEdge', 'LeftBottomEdge', 'LeftDeckEdge']
        shape = {
            'axisScale': dict(zip('xyz', axis_scale.tolist())),
            'columns': [{'id': k+1, 'mirrorColumnId': width-k, 'semantic': semantics[k]}
                        for k in range(width)],
            'rings': [], 'nextPointId': len(points)*width+1,
            'nextRingId': len(points)+1, 'nextColumnId': width+1,
        }
        for ri, ring in enumerate(points):
            ring_points = []
            for ci, point in enumerate((ring-center)/axis_scale):
                ring_points.append({
                    'id': ri*width+ci+1,
                    'modelPosition': dict(zip('xyz', np.round(point, 8).tolist())),
                    'longitudinalCorner': ri in (0, len(points)-1),
                    'circumferentialCorner': ci in (0, width//2-1, width//2, width-1),
                    'isFixed': False,
                })
            shape['rings'].append({'id': ri+1, 'points': ring_points})
        payload['shape'] = shape
        payload['edit']['mirrorEnabled'] = True
        payload['collision'] = {'zSegments': 6, 'yLayers': 4, 'mergeAdjacent': True}
        payload['armor'] = {'baseMillimetres': 12., 'nextRegionId': 1,
                            'deckPresetRoleId': -1, 'beltPresetRoleId': -1, 'regions': []}
        part = ET.Element('part', id='1669', instanceId=str(self.next_id), ignorePhysics='true')
        design = ET.SubElement(part, 'advancedHullDesign', formatVersion='5')
        ET.SubElement(design, 'payload').text = json.dumps(payload, separators=(',', ':'))
        fmt = lambda value: format(float(np.float32(value)), '.9g')
        ET.SubElement(part, 'position', **{axis: fmt(value) for axis, value in zip('xyz', center)})
        ET.SubElement(part, 'rotation', x='0', y='0', z='0')
        ET.SubElement(part, 'scale', x='1', y='1', z='1')
        ET.SubElement(part, 'color', hex=HULL, gloss='0')
        ET.SubElement(part, 'armor', value='12')
        self.next_id += 1
        return self.add(part, 'Shafts and Rudder')

    def finish(self):
        self.ship.set('description','Grozovoi V2 | Smoothed V1 bow and stern, surfaced bow anchors, 1669 propeller shafts')
        self.ship.set('alwaysgeneratenewthumbnail','True')
        g = ET.SubElement(self.ship,'partGroups')
        for j,name in enumerate(GROUPS,1):
            ids = self.ids[name]
            if ids:
                ET.SubElement(g,'group',name=name,hotkey=str(j%10),primary=str(ids[0]),ids=','.join(map(str,ids)))
        ET.indent(self.root)
        ET.ElementTree(self.root).write(MODEL,encoding='utf-8',xml_declaration=True)

def source_patch(m, bounds, region):
    p, f = polygon_mesh(T,bounds)
    labels = label_hull(p,f)
    lock = np.zeros(len(p),bool)
    for axis,value,_ in bounds:
        lock |= abs(p[:,axis]-value)<1e-7
    if region=='Bow Hull':
        lock |= ((p[:,2]>58.55)&(p[:,2]<63.45)&(p[:,1]>2.65))
        lock |= p[:,2]>67.85
    else:
        lock |= p[:,2]<-66.45
    f, labels = simplify(p,f,labels,lock,.065 if region=='Bow Hull' else .032,0,14)
    units = merge_straight_strips(p,pair_faces(p,f,labels),.00045)
    for raw,label,i in units:
        q = p[raw]
        if len(q)==4:
            q = q[[0,1,3,2]]
        c = q.mean(0)
        group = 'Deck' if label=='甲板' else region
        if group==region=='Bow Hull' and 58.65<c[2]<63.3 and c[1]>2.65 and abs(c[0])>.75:
            group = 'Anchor Recesses'
        n = normal(q[:3])
        if len(q)==4:
            n += normal(q[[0,2,3]])
        d = -.08*unit(n)
        inner=q+d
        for axis,value,_ in bounds:
            on=abs(q[:,axis]-value)<1e-7
            inner[on,axis]=value
        try:
            m.patch(q,inner,group,DECK if group=='Deck' else HULL)
        except ValueError:
            for t in [q] if len(q)==3 else [q[[0,1,3]],q[[3,1,2]]]:
                m.patch(t,t-.052*unit(normal(t)),group,DECK if group=='Deck' else HULL)

def sym_side(m, a, b, group, solid=False, steering_plane=False):
    cells = pair_outline(a,b) if len(a)!=len(b) else (
        np.array([a[k],b[k],b[k+1],a[k+1]]) for k in range(len(a)-1))
    for k,q in enumerate(cells):
        cell_group = 'Shafts and Rudder' if steering_plane and k == 0 else group
        if solid and len(q)==4:
            ext=q[[0,1,3,2]]
            try:
                ident=m.vertex(np.r_[ext,ext*[-1,1,1]],cell_group,HULL)
            except ValueError:
                pass
            else:
                for sign in [-1,1]:
                    m.outer[cell_group].extend((ident,t) for t in (ext*[sign,1,1])[[[0,1,2],[2,1,3]]])
                continue
        for s in [-1,1]:
            qq = q*np.array([s,1,1])
            face = normal(qq[:3])
            if len(qq)==4:
                face += normal(qq[[0,2,3]])
            radial = np.array([s, -.65 if face[1]*face[0]*s<0 else 0,0])
            if face@radial < 0:
                qq = qq[::-1]
                face = -face
            # Thin native shell on the bilge and side, capped individually.
            d = -.15*unit(face)
            if abs(d[0])>.012:
                d[0] *= min(1,max(float(np.min(abs(qq[:,0])))-.00001,.00003)/abs(d[0]))
            try:
                m.patch(qq,qq+d,cell_group,HULL)
            except ValueError:
                if len(qq)!=4:
                    raise
                for idx in ([0,1,3],[3,1,2]):
                    t = qq[idx]
                    n = unit(normal(t))
                    if n@radial<0:
                        t,n=t[::-1],-n
                    m.patch(t,t-.10*n,cell_group,HULL)

def bottom_bridge(m,a,b,group):
    q = np.array([a[0]*[-1,1,1], a[0],b[0],b[0]*[-1,1,1]])
    if normal(q[:3])[1]>0:
        q=q[::-1]
    m.patch(q,q+[0,.15,0],group,HULL)

def old_deck_row(m,z):
    pts = []
    for i in range(254,481):
        p = m.old.get(i)
        if p is None:
            continue
        v, _ = N.mesh(p)
        if v[:,2].min() - 1e-5 <= z <= v[:,2].max() + 1e-5:
            pts.extend(v[abs(v[:,2]-z)<.00001])
    q = np.asarray(pts)
    result = []
    for x in np.unique(np.round(q[:,0],5)):
        ext = q[abs(q[:,0]-x)<.000006]
        result.append(ext[np.argmax(ext[:,1])])
    width = max(abs(np.array(result)[:,0]))
    result = [p for p in result if abs(p[0])>.03 and (abs(abs(p[0])-width)<.0001 or abs(p[0])<.85*width)]
    result=np.array(result)
    # Each deck strip shares its two top corners with the adjoining strip.
    result = result[np.r_[True,np.diff(result[:,0])>.01]]
    return result

def deck_between(m,a,b,under_a,under_b):
    for q in pair_outline(a,b) if len(a)!=len(b) else (
        np.array([a[i],b[i],b[i+1],a[i+1]]) for i in range(len(a)-1)):
        inner = q.copy()
        if normal(q[:3])[1]<0:
            q=q[::-1]
            inner=inner[::-1]
        for j,(x,y,z) in enumerate(q):
            base = under_a if abs(z-a[0,2])<1e-5 else under_b
            inner[j,0] = np.clip(x,-base[0],base[0])
            inner[j,1] = min(y-.025,base[1])
        try:
            m.patch(q,inner,'Deck',DECK)
        except ValueError:
            if len(q)==4:
                for idx in ([0,1,3],[3,1,2]):
                    t=q[idx]
                    m.patch(t,t-[0,.065,0],'Deck',DECK)
            else:
                m.patch(q,q-[0,.065,0],'Deck',DECK)

def fair_stern_row(z, fractions, top_fractions):
    seg, deck, rim = top_cut(z)
    x_top = float(rim[0])
    y_top = float(rim[1])-.062
    y_turn = float(np.interp(z,[CAP,-60,-54,-45,-36,AFT],[.32,.02,-.36,-.68,-1.12,-1.51]))
    width = max(cross_values(seg,1,y_turn,0))
    floor = float(min(cross_values(seg,0,.15,1)))
    keel_width = max(cross_values(seg,1,floor+1e-7,0))
    core = seg.reshape(-1,3)
    same = core[(core[:,0]>.12)&(core[:,0]<.55)&(abs(core[:,1]-floor)<.004),0]
    keel_width = float(max(same)) if len(same) else float(np.clip(keel_width,.09,.30))
    shoulder_x = float(np.interp(z,[-64.5,-60,-54,-48,-42,-36,-28],[.82,.92,1.03,1.20,1.38,1.52,1.57]))
    xs = np.r_[keel_width, keel_width+(.50 if z>-46 else .22)*(shoulder_x-keel_width),
               shoulder_x, (shoulder_x+width)/2-.43, (shoulder_x+width)/2+.20,
               shoulder_x+.78*(width-shoulder_x), width]
    if z>-43:
        t=np.clip((z+43)/15,0,1)
        t=t*t*(3-2*t)
        xs = (1-t)*xs+t*fractions*width
    drop = []
    for i,x in enumerate(xs):
        if i==0:
            y = floor
        else:
            hits = cross_values(seg,0,x,1)
            hits = hits[hits<=y_turn+.001]
            y = float(np.max(hits)) if len(hits) else y_turn
            # Bridge the integrated shaft bulge on the base shell.
            if -63.55<z<-34 and 2.62<x<4.47:
                l,r = 2.61,min(width,4.48)
                ql = cross_values(seg,0,l,1)
                qr = cross_values(seg,0,r,1)
                yl = float(np.max(ql[ql<y_turn+.0001]))
                yr = float(np.max(qr[qr<y_turn+.0001])) if np.any(qr<y_turn+.0001) else y_turn
                factor = np.clip(min(-z-34,z+63.55)/2.25,0,1)
                y = (1-factor)*y+factor*np.interp(x,[l,r],[yl,yr])
        drop.append(y)
    side = [[x,y,z] for x,y in zip(xs,drop)]
    ys = np.r_[y_turn+top_fractions*(y_top-y_turn),y_top]
    for y in ys:
        if y<=y_turn+1e-7:
            continue
        side.append([max(cross_values(seg,1,y,0)),y,z])
    ds = []
    for x in x_top*np.array([-1,-.4,.4,1]):
        levels = cross_values(deck,0,x,1)
        ds.append([x,float(max(levels)) if len(levels) else rim[1],z])
    return np.asarray(side),np.asarray(ds)

def stern(m):
    row = SAVED['side2']
    frac = row[:7,0]/row[6,0]
    tops = (row[7:10,1]-row[6,1])/(row[-1,1]-row[6,1])
    stations = [AFT,-34.5,-37.2,-39.5,-44.5,-48,-52,-55.5,-58.5,-60.7,-62.8,CAP]
    original_deck = old_deck_row(m,AFT)
    assert len(original_deck)==4,original_deck
    rows = [row]
    decks = [original_deck]
    for z in stations[1:-1]:
        r,d = fair_stern_row(z,frac,tops)
        rows.append(r)
        decks.append(d)
    # Use every source knot on the join to the short transom patch.
    seg, ds, rim = top_cut(CAP)
    deck_pts = np.unique(ds.reshape(-1,3).round(8),axis=0)
    deck_pts = deck_pts[abs(deck_pts[:,0])<=rim[0]+.00001]
    deck_pts = deck_pts[np.argsort(deck_pts[:,0])]
    deck_pts = deck_pts[np.r_[True,np.diff(deck_pts[:,0])>.00016]]
    hullpts=np.unique(seg.reshape(-1,3).round(8),axis=0)
    floor=float(min(cross_values(seg,0,.15,1)))
    y_turn=.32
    left = [p for p in hullpts if p[0]>.001 and floor+.0003<p[1]<y_turn
            and p[1]-min(cross_values(seg,0,p[0],1))<.00012]
    right = [p for p in hullpts if p[0]>.001 and y_turn<=p[1]<rim[1]-.0002
             and max(cross_values(seg,1,p[1],0))-p[0]<.00012]
    low_nodes=hullpts[(hullpts[:,0]>.02)&(abs(hullpts[:,1]-floor)<.0003)]
    low=low_nodes[np.argmax(low_nodes[:,0])]
    turn=[max(cross_values(seg,1,y_turn,0)),y_turn,CAP]
    side=np.array([low]+sorted(left,key=lambda p:p[0])+[turn]+sorted(right,key=lambda p:p[1])+[rim])
    side=side[np.r_[True,np.linalg.norm(np.diff(side,axis=0),axis=1)>.00018]]
    # This section is below the deck edge and has no detached shaft ring.
    rows.append(side)
    decks.append(deck_pts)
    for j,(l,r) in enumerate(zip(rows,rows[1:])):
        group = 'Stern Hull'
        steering = l[0,2]<=-58.5 and r[0,2]>=-62.8
        sym_side(m,l,r,group,solid=True,steering_plane=steering)
        bottom_bridge(m,l,r,'Shafts and Rudder' if steering else group)
        under = r[-1]-[0,.060,0] if j==len(rows)-2 else r[-1]
        deck_between(m,decks[j],decks[j+1],l[-1],under)
    source_patch(m,[(2,CAP,-1)],'Stern Hull')
    m.stations['stern'] = [q.tolist() for q in rows]

def swept_bow_row(y, join, p):
    seg,_ = cut(T, y+1e-9, 1)
    seg = seg[(seg[:,:,2].max(1)>BOW-1.e-7)&(seg[:,:,0].max(1)>-1.e-7)]
    points=seg.reshape(-1,3)
    tip = points[:,2].max()
    z = BOW+p*(tip-BOW)
    if p>=1-1e-9:
        x = .00030
    elif p<1e-9:
        x = join
    else:
        vals = cross_values(seg,2,z,0)
        x = max(vals) if len(vals) else .00030
    return [x,y,z]

def bow(m):
    old = SAVED['side20']
    levels = np.r_[old[old[:,1]<BOW_BAND,1],BOW_BAND]
    levels[0] += 1e-8
    z0=BOW
    # The lifted, sloping stations carry the same longitudinal bands up the stem.
    reference,_ = cut(T,BOW_BAND,1)
    q=reference.reshape(-1,3)
    q=q[(q[:,2]>BOW_RAW)&(q[:,0]>-1.e-7)]
    tip=q[:,2].max()
    vals=np.sort(np.unique(np.r_[0.,(BOW_RAW-BOW)/(tip-BOW),(q[:,2]-BOW)/(tip-BOW),1.]))
    # Corners close to collinear can share a single long panel.
    keep=[0,1]
    for j in range(2,len(vals)-1):
        a,b,c = vals[keep[-1]],vals[j],vals[j+1]
        vv=[swept_bow_row(BOW_BAND,0.,p) for p in [a,b,c]]
        if abs(vv[1][0]-np.interp(b,[a,c],[vv[0][0],vv[2][0]]))>.00038:
            keep.append(j)
    vals=vals[np.r_[keep,len(vals)-1]]
    vals=np.unique(np.r_[vals,.54,.83])
    rows=[]
    for p in vals:
        row=np.array([swept_bow_row(y,interp_polyline(old,1,y,0),p) for y in levels])
        rows.append(row)
    # Upper side between the approved regular station and the beginning of the source anchor geometry.
    s,_,rim=top_cut(BOW_RAW)
    end_y=rim[1]-.115
    raw_pts=np.unique(s.reshape(-1,3).round(8),axis=0)
    yy=np.sort(np.unique(np.r_[BOW_BAND,raw_pts[(raw_pts[:,0]>.001)&(raw_pts[:,1]>BOW_BAND)&(raw_pts[:,1]<end_y),1],end_y]))
    aft = np.r_[[[interp_polyline(old,1,BOW_BAND,0),BOW_BAND,BOW]],old[old[:,1]>BOW_BAND]]
    fwd = np.array([[max(cross_values(s,1,y,0)),y,BOW_RAW] for y in yy])
    # The old deck at the transition runs above a small raised rim.
    fwd[-1,0] = min(fwd[-1,0],rim[0]-.015)
    for a,b in zip(rows,rows[1:]):
        sym_side(m,a,b,'Bow Hull',solid=True)
        bottom_bridge(m,a,b,'Bow Hull')
    # Source upper bow remains locally exact around the anchor recesses and chain holes.
    # Front of the transition is paired from the same source faces as this short bridge.
    transition = rows[1][-1]
    fwd[0] = transition
    def resample(profile, count):
        length = np.r_[0., np.cumsum(np.linalg.norm(np.diff(profile, axis=0), axis=1))]
        target = np.linspace(0., length[-1], count)
        return np.column_stack([np.interp(target, length, profile[:,axis]) for axis in range(3)])
    aft_line, fwd_line = resample(aft, 12), resample(fwd, 12)
    transition_rows=[]
    for t in (1/3, 2/3):
        smooth=t*t*(3-2*t)
        section=(1-smooth)*aft_line+smooth*fwd_line
        section[:,2]=BOW+t*(BOW_RAW-BOW)
        transition_rows.append(section)
    previous=aft
    for section in transition_rows:
        sym_side(m,previous,section,'Bow Hull')
        previous=section
    sym_side(m,previous,fwd,'Bow Hull')
    source_patch(m,[(2,BOW_RAW,1),(1,BOW_BAND,1)],'Bow Hull')
    m.stations['bow'] = [q.tolist() for q in rows]

def shape_prisms(m, keys, station_fractions, group, sign=1):
    tris = V[np.concatenate([C[k] for k in keys])]
    xyz = np.unique(tris.reshape(-1,3),axis=0)
    center = xyz.mean(0)
    _,_,basis = np.linalg.svd(xyz-center,full_matrices=False)
    tr=(tris-center)@basis.T
    low,high = tr[:,:,0].min(),tr[:,:,0].max()
    stops = low+(high-low)*np.asarray(station_fractions)
    sections=[]
    for index,s in enumerate(stops):
        if index in (0,len(stops)-1):
            s=np.clip(s,low+.002,high-.002)
        seg,_=cut(tr,s,0)
        minv=seg[:,:,1:].min((0,1))
        maxv=seg[:,:,1:].max((0,1))
        # Minimum cross section keeps the original rounded tips but closes each solid.
        w=(minv+maxv)/2
        half=np.maximum((maxv-minv)/2,(.011,.014))
        yz=(np.array([[1,1],[0,1],[1,0],[0,0]])*2-1)*half+w
        if (keys[0]=='bow22' and index==len(stops)-1) or (keys[0]=='bow24' and index==0):
            target=(xyz.mean(0)-V[C['bow7']].reshape(-1,3).mean(0))@basis[0]
            s-=np.sign(target)*.088
            yz[:,1]+=np.sign(basis[2,0])*(-.021)
        q=(np.c_[np.full(4,s),yz]@basis+center)*[sign,1,1]
        sections.append(q)
    for a,b in zip(sections,sections[1:]):
        m.vertex(np.r_[a,b],group,ANCHOR,ignore=True,armor=12)

def anchors(m):
    assemblies = [['bow7','bow62'], ['bow22','bow49'], ['bow24','bow51'],
                  ['bow221'], ['bow240'], ['bow243']]
    for keys in assemblies:
        source = V[np.concatenate([C[key] for key in keys])]
        vertices, faces, _ = compact(source.reshape(-1,3),
                                     np.arange(source.size//3).reshape(-1,3))
        face_normals = unit(normal(vertices[faces]))
        candidates=np.flatnonzero(np.abs(face_normals[:,0])>.20)
        candidate_triangles=vertices[faces[candidates]]
        candidate_yz=candidate_triangles[:,:,1:]
        edge_a=candidate_yz[:,1]-candidate_yz[:,0]
        edge_b=candidate_yz[:,2]-candidate_yz[:,0]
        denominator=edge_a[:,0]*edge_b[:,1]-edge_a[:,1]*edge_b[:,0]
        valid=abs(denominator)>1e-12
        denominator=np.where(valid,denominator,1.)
        exposed=np.zeros(len(candidates),bool)
        for weights in ([.5,.25,.25],[.25,.5,.25],[.25,.25,.5],[1/3,1/3,1/3]):
            query=np.einsum('j,ijk->ik',weights,candidate_triangles)[:,1:]
            delta=query[:,None,:]-candidate_yz[None,:,0,:]
            u=(delta[:,:,0]*edge_b[None,:,1]-delta[:,:,1]*edge_b[None,:,0])/denominator[None,:]
            v=(edge_a[None,:,0]*delta[:,:,1]-edge_a[None,:,1]*delta[:,:,0])/denominator[None,:]
            inside=valid[None,:]&(u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8)
            hits=(candidate_triangles[None,:,0,0]
                  +u*(candidate_triangles[None,:,1,0]-candidate_triangles[None,:,0,0])
                  +v*(candidate_triangles[None,:,2,0]-candidate_triangles[None,:,0,0]))
            outer=np.max(np.where(inside,hits,-np.inf),axis=1)
            candidate_x=np.einsum('j,ijk->ik',weights,candidate_triangles)[:,0]
            exposed|=candidate_x>=outer-2e-5
        visible=np.zeros(len(faces),bool)
        visible[candidates]=exposed
        visible_faces=faces[visible].copy()
        reverse=face_normals[visible,0]<0
        visible_faces[reverse]=visible_faces[reverse][:,[0,2,1]]
        patches = pair_faces(vertices,visible_faces,np.zeros(int(visible.sum()),int))
        for indices,_,_ in patches:
            surface=vertices[np.asarray(indices)]
            if len(surface)==4:
                surface=surface[[0,1,3,2]]
            outward=unit(normal(surface[:3]))
            for sign in (1,-1):
                ext=surface*np.array([sign,1,1])
                normal_side=outward*np.array([sign,1,1])
                m.patch(ext,ext-.080*normal_side,'Bow Anchors',ANCHOR)

def running_gear(m):
    group = 'Shafts and Rudder'
    for sign in [-1,1]:
        def axial(z):
            d = -z-40.0
            return np.array([sign*(3.416+.0424*d),-2.603-.0197*d,z])
        m.freeform_shaft(sign)
        # Each shaft has a faired root through the original integrated sleeve.
        # The outer shape ends before the separate strut bearing, as in the OBJ.
        rows=[]
        for z, top, width, shift, lift in [
            (-38.,-2.26,.13,.12,.12), (-43.6,-2.08,.27,.41,.05),
            (-49.4,-1.55,.28,.45,.05), (-54.7,-1.23,.27,.48,.06),
            (-55.82,-2.60,.16,.17,.03)]:
            x,y,_=axial(z)*[sign,1,1]
            rows.append(np.array([[x-shift+width,top+.055,z],[x-shift-width,top-.055,z],
                                  [x+.19,y+lift,z],[x-.22,y+lift,z]])*[sign,1,1])
        for a,b in zip(rows,rows[1:]):
            m.vertex(np.r_[a,b],group,HULL)
        # The long profile of the blade is a solid trapezoid with a clean shaft root.
        a = np.array([[3.348,-.34,-61.623],[3.5505,-.30,-61.6245],[3.8565,-2.5875,-61.6305],[4.056,-2.5395,-61.6305]])
        b = np.array([[3.348,-.31,-62.052],[3.537,-.28,-62.052],[3.8565,-2.5875,-61.9845],[4.056,-2.5395,-61.9845]])
        m.vertex(np.r_[a,b]*[sign,1,1],group,HULL)
        m.round([sign*4.0335,-2.81,-60.1815],[sign*3.99525,-2.72175,-62.0595],.098,.182,group)
    # Separate steering stock seated inside the built-in centerline stern plane.
    m.round([0,-1.7,-61.55],[0,-.42,-61.55],.204,.204,group)

def fix_screens(m, deckpieces):
    # Rebuild only the outboard lane at each screen root. Inboard lanes are unchanged.
    for ident, part, v in deckpieces:
        front = v[:,2].max()
        back = v[:,2].min()
        sign = 1 if v[:,0].mean()>0 else -1
        order = [0,1,3,2]
        sides = []
        for z in (back,front):
            pts = v[abs(v[:,2]-z)<.0001]
            top = pts[np.argsort(pts[:,1])[-2:]]
            top=top[np.argsort(abs(top[:,0]))]
            sides.append(top)
        if any(len(q)!=2 for q in sides):
            raise ValueError(('Could not identify outboard deck lane',ident))
        a,b=sides
        marks = [back]+[q for q in (14.8665,19.5015,24.528,24.957) if back<q<front]+[front]
        def row(z):
            xy = a+(b-a)*(z-back)/(front-back)
            x = abs(xy[1,0])
            if 14.866499<=z<=24.528001:
                wall = np.interp(z,[14.8665,19.5015,24.528],[6.699,6.6975,6.651])
                x = min(x,wall-.006)
            if 24.528001<z<=24.957001:
                x=min(x,np.interp(z,[24.528,24.957],[6.651,6.6465])-.006)
            xy[1,0]=sign*x
            return xy
        for za,zb in zip(marks,marks[1:]):
            a1,b1=row(za),row(zb)
            q = np.array([a1[0],b1[0],b1[1],a1[1]])
            if normal(q[:3])[1]<0:
                q=q[::-1]
            m.patch(q,q-[0,.072,0],'Deck',DECK)
    frame=np.array([SAVED[f'side{k}'][-1] for k in range(8,12)])
    screen=np.array([[6.699,3.4785,14.8665],[6.6975,3.4785,19.5015],[6.651,3.5565,24.528]])
    knots=[14.8665,18.,19.5015,23.,24.528]
    for sign in [-1,1]:
        def upright(z):
            return np.array([[sign*interp_polyline(q,2,z,0),interp_polyline(q,2,z,1),z] for q in [frame,screen]])
        for za,zb in zip(knots,knots[1:]):
            a,b=upright(za),upright(zb)
            q=np.array([a[0],b[0],b[1],a[1]])
            if normal(q[:3])[0]*sign<0:
                q=q[::-1]
            m.patch(q,q-[[sign*.027,0,0]],'Upper Screens',HULL)

def retain(m):
    edits=[]
    for i,p in m.old.items():
        orig = m.baseline_groups[i]
        g = GROUP_MAP[orig]
        v,_ = N.mesh(p)
        low,high = v.min(0),v.max(0)
        if g in ('Bow Anchors','Stern Hull','Bow Hull','Anchor Recesses'):
            continue
        if g=='Hull Midbody' and (high[2]<=AFT+1.e-5 or low[2]>=BOW-1.e-5):
            continue
        if g=='Deck' and (high[2]<=AFT+1.e-5 or low[2]>=BOW_RAW-1.e-5):
            continue
        if g=='Deck' and high[2]>14.86 and low[2]<24.96 and max(abs(v[:,0]))>6.55:
            edits.append((i,p,v))
            continue
        col=p.find('color')
        if col.get('hex') in MARK:
            assert g=='Upper Screens',(i,g)
            col.set('hex',HULL)
        if g=='Deck Edges':
            p=copy.deepcopy(p)
            position=p.find('position')
            position.set('y',format(float(position.get('y'))+.025,'.9g'))
            m.deck_edge_offsets.append(i)
        m.add(p,g)
    fix_screens(m,edits)

def main():
    if not INPUT.is_file():
        INPUT.write_bytes(LIVE.read_bytes())
    m=Model()
    assert len(m.old)==1546
    retain(m)
    print('retained',len(m.ship),flush=True)
    stern(m)
    print('stern',len(m.ship),flush=True)
    bow(m)
    print('bow',len(m.ship),flush=True)
    anchors(m)
    running_gear(m)
    m.finish()
    np.savez_compressed(D/'review.npz',**{g:np.array([t for _,t in q]) for g,q in m.outer.items()})
    (D/'build.json').write_text(json.dumps(dict(input=digest(INPUT), output=digest(MODEL),
        counts={g:len(ids) for g,ids in m.ids.items()}, new_ids=dict(m.ids), stations=m.stations,
        deck_edge_parts_raised=len(m.deck_edge_offsets),deck_edge_lift_m=.025),indent=2),encoding='utf-8')
    print(MODEL,Counter({g:len(ids) for g,ids in m.ids.items()}))

if __name__=='__main__':
    main()

