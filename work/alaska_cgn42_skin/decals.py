from upgrade import native, np, ids, xml_xyz
from fit_marks import flat_glyph
from glyph_tiles import polygons, quad_areas, orient_701
from revise import MARKS
from shapely.geometry import Polygon
from shapely.ops import unary_union


ORIGIN = np.array([90.,8.])
FACE_OUT = .0010
BACK_IN = .0020


def structural_skin(b):
    valid = []
    for i in ids(b.groups['Topsides']):
        p = b.old[i]
        if p.get('id') not in ('0','701') or p.get('ignorePhysics')=='true':
            continue
        t = b.mesh[i]
        if t[...,2].max()>86 and t[...,2].min()<96 and t[...,1].max()>7:
            valid.append(t)
    return np.concatenate(valid)


def silhouette(b, p):
    scale = xml_xyz(p.find('scale'))
    frame = native.rotation(p.find('rotation'))
    position = xml_xyz(p.find('position'))
    mesh = b.stock[p.get('id')]
    level = float(mesh[...,2].max())*scale[2]
    local = flat_glyph(mesh)*scale[None,None,:2]
    points = (local@frame[:,:2].T+frame[:,2]*level+position)[...,[2,1]]-ORIGIN
    return unary_union([Polygon(t) for t in points])


def positive_half(rect, f):
    out = []
    for a,c in zip(rect,np.roll(rect,-1,axis=0)):
        d,e = a@f[:2]+f[2],c@f[:2]+f[2]
        if d>=0:
            out.append(a)
        if (d>=0)!=(e>=0):
            out.append(a+(c-a)*d/(d-e))
    return Polygon(out) if len(out)>=3 else Polygon()


def outer_panes(shell, outline, side):
    normal = np.cross(shell[:,1]-shell[:,0],shell[:,2]-shell[:,0])
    supports = []
    for tri in shell[normal[:,0]*side>1e-9]:
        xy = tri[:,[2,1]]-ORIGIN
        hit = Polygon(xy).intersection(outline)
        if hit.area<1e-10:
            continue
        plane = np.linalg.solve(np.c_[xy,np.ones(3)],side*tri[:,0])
        similar = next((j for j,(f,_) in enumerate(supports) if max(abs(f-plane))<2e-7),None)
        if similar is None:
            supports.append((plane,hit))
        else:
            f,p = supports[similar]
            supports[similar] = (f,p.union(hit))
    x,y,X,Y = outline.bounds
    rect = np.array([[x,y],[X,y],[X,Y],[x,Y]])
    result = []
    for i,(plane,p) in enumerate(supports):
        cover = []
        for j,(other,q) in enumerate(supports):
            if i==j or not p.intersects(q):
                continue
            delta = other-plane
            d = rect@delta[:2]+delta[2]
            if max(abs(d))<3e-8:
                if i>j:
                    cover.append(q)
            elif d.max()>0:
                cover.append(q if d.min()>0 else q.intersection(positive_half(rect,delta)))
        fit = p.difference(unary_union(cover))
        for region in polygons(fit):
            result.append((plane,region))
    coverage = unary_union([t for _,t in result])
    diff = coverage.symmetric_difference(outline)
    assert diff.area<1e-5,(side,diff.area,diff.bounds)
    return result


def patch_from_quad(xy, plane, side):
    z,y = (xy+ORIGIN).T
    h = xy@plane[:2]+plane[2]
    front = np.c_[side*(h+FACE_OUT),y,z]
    # Tilt the extrusion aft by 0.05 mm so the outer cap can be the +Z ABCD face.
    back = np.c_[side*(h-BACK_IN),y,z-.00005]
    return orient_701(np.vstack((front[[0,1,3,2]],back[[0,1,3,2]])))


def apply(b, reference, previous):
    shell = structural_skin(b).round(6)
    thick = {i for pair in MARKS.values() for black_white in pair for i in black_white}
    thick.update(x['id'] for paint in previous['details']['paint'] for x in paint['tiles'])
    assert thick<=b.old.keys()
    assert all(b.old[i].get('ignorePhysics')=='true' for i in thick)
    for side, pair in MARKS.items():
        for black,white in pair:
            fg = silhouette(b,reference[white])
            bg = silhouette(b,reference[black]).difference(fg)
            for original,color,outline in ((black,'000000',bg),(white,'E2E2E2',fg)):
                made = []
                for plane,area in outer_panes(shell,outline,side):
                    # Remove only collinear points left by coplanar triangle unions.
                    area = area.simplify(.0000002,preserve_topology=True)
                    for xy in quad_areas(area):
                        if Polygon(xy).area<1e-7:
                            continue
                        i = original if not made else b.next
                        v = patch_from_quad(xy,plane,side)
                        p = native.make_vertex_hull(i,v,color=color,armor=5,physics=False,decimals=8)
                        if i==original:
                            b.changed[i] = p
                            b.reason[i] = 'Replace thick lettering with a 3 mm hull paint tile'
                        else:
                            b.parts[i] = p
                            b.added[i] = dict(code=701,label='3 mm flush numeral paint',group='Topsides',source=original)
                            b.next += 1
                        made.append(i)
                assert made
                b.details['digits'].append(dict(original=original,side=side,color=color,parts=made))
    for i in sorted(thick-b.changed.keys()):
        b.removed[i] = 'Superseded thick numeral tile'
