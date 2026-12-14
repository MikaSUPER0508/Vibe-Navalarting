from revise import MARKS, basis, native, np, tangent, unit, xml_xyz
from bow import outer_face, skin
from scipy.optimize import linprog
from shapely.geometry import Polygon
from shapely.ops import unary_union
from glyph_tiles import Surface


def flat_glyph(mesh):
    maximum = mesh[...,2].max()
    return mesh[(abs(mesh[...,2]-maximum)<.00002).all(1),:,:2]


def covered_points(outline, hull):
    """Collect footprint vertices and exact crossings with the hull facets."""
    face = []
    hull_poly = [Polygon(q[:,:2]) for q in hull]
    for t in outline:
        poly = Polygon(t)
        face.extend(t)
        for q in hull_poly:
            if q.area<1e-9 or not poly.intersects(q):
                continue
            inter = poly.intersection(q)
            if inter.geom_type=='Polygon' and not inter.is_empty:
                face.extend(np.array(inter.exterior.coords)[:-1])
                face.append(np.array(inter.centroid.coords)[0])
        a,c,d = t
        face.extend(a+(c-a)*(i/9)+(d-a)*(j/9) for i in range(10) for j in range(10-i))
    return np.unique(np.round(face,9),axis=0)


def depths(tri, xy):
    a,c,d = np.moveaxis(tri,1,0)
    u,v = c-a,d-a
    det = u[:,0]*v[:,1]-u[:,1]*v[:,0]
    keep = abs(det)>1e-10
    u,v,a,det = [q[keep] for q in (u,v,a,det)]
    off = xy[:,None]-a[None,:,:2]
    j = (off[...,0]*v[:,1]-off[...,1]*v[:,0])/det
    k = (off[...,1]*u[:,0]-off[...,0]*u[:,1])/det
    good = (j>=-1e-7)&(k>=-1e-7)&(j+k<=1+1e-7)
    z = a[:,2]+j*u[:,2]+k*v[:,2]
    found = np.max(np.where(good,z,-np.inf),axis=1)
    assert np.isfinite(found).all()
    return found


def local_hull(tri, origin, frame):
    t = (tri-origin)@frame
    use = ((t[...,0].min(1)<1.4)&(t[...,0].max(1)>-1.4)
           &(t[...,1].min(1)<3)&(t[...,1].max(1)>-.3))
    return t[use]


def fit_normal(tri, side, ref, frame, outline):
    hull = local_hull(tri,ref,frame)
    xy = covered_points(outline,hull)
    p = np.column_stack([xy,depths(hull,xy)])@frame.T
    form = np.c_[p[:,1:3],np.ones(len(p))]
    # Minimize the largest normal residual across the original glyph footprint.
    a = np.r_[np.c_[form,-np.ones(len(p))],np.c_[-form,-np.ones(len(p))]]
    fit = linprog([0,0,0,1],A_ub=a,b_ub=np.r_[p[:,0],-p[:,0]],
                  bounds=[(None,None)]*3+[(0,None)],method='highs')
    assert fit.success
    return unit(np.r_[side,-side*fit.x[:2]])


def mount(b):
    t = skin(b)
    for side, marks in MARKS.items():
        for black,white in marks:
            p = b.old[black]
            y,z = xml_xyz(p.find('position'))[1:]
            loc = outer_face(t,side,y,z)
            _,n0 = tangent(t,side,y+1.25,z,.94,1.08)
            fl = flat_glyph(b.stock[p.get('id')])
            sc = xml_xyz(p.find('scale'))
            face = fl*sc[None,None,:2]
            face_shift = np.array([-.050,.050])
            n = fit_normal(t,side,loc,basis(n0),np.concatenate((face,face+face_shift)))
            frame = basis(n)
            hull = local_hull(t,loc,frame)
            xy_black = covered_points(face,hull)
            xy_white = covered_points(face+face_shift,hull)
            depth_black = depths(hull,xy_black)
            depth_white = depths(hull,xy_white)
            needs_conform = max(np.ptp(depth_black),np.ptp(depth_white))>.040
            if needs_conform:
                surface = Surface(np.concatenate((face,face+face_shift)),
                                  np.vstack((xy_black,xy_white)),np.r_[depth_black,depth_white])
            last_front = -np.inf
            for i,shift,hits in ((black,np.zeros(2),depth_black),(white,face_shift,depth_white)):
                if needs_conform:
                    original = b.old[i]
                    color = original.find('color').get('hex')
                    relief = .004 if i==black else .011
                    paint = []
                    for j,(world,cap,back) in enumerate(surface.tiles(face+shift,loc,frame,relief)):
                        index = i if not j else b.next
                        piece = native.make_vertex_hull(index,world,color=color,armor=5,
                                                        physics=False,decimals=8)
                        if not j:
                            b.changed[i] = piece
                            b.reason[i] = 'Use exact hull-conforming panels for the original numeral'
                        else:
                            b.parts[index] = piece
                            b.added[index] = dict(code=701,label='Conforming numeral paint',
                                                  group='Topsides',source=i)
                            b.next += 1
                        paint.append(dict(id=index,visible=cap.tolist(),back=back.tolist()))
                    b.details['paint'].append(dict(source_id=i,origin=loc.tolist(),frame=frame.tolist(),
                                                    shift=shift.tolist(),relief=relief,tiles=paint))
                    assert paint
                    continue
                pos = loc+frame@np.r_[shift,0.]
                exterior = max(hits.max()+.004,last_front+.007)
                inner = hits.min()-.009
                v = b.local[int(p.get('id'))]
                scale = sc.copy()
                scale[2] = (exterior-inner)/np.ptp(v[:,2])
                pos += n*(exterior-v[:,2].max()*scale[2])
                b.transform(i,pos,frame,scale,'Fully bed the original bow number into the hull')
                last_front = exterior


def verify_paint(b, parts, t, info):
    origin,frame = [np.array(info[k]) for k in ('origin','frame')]
    old = b.old[info['source_id']]
    scale = xml_xyz(old.find('scale'))
    outline = flat_glyph(b.stock[old.get('id')])*scale[None,None,:2]+info['shift']
    expected = unary_union([Polygon(q) for q in outline])
    shape = []
    seams = {}
    embed = []
    clear = []
    hull = local_hull(t,origin,frame)
    for tile in info['tiles']:
        v = native.mesh(parts[tile['id']])[0]
        q = (v-origin)@frame
        cap,back = [np.array(tile[k]) for k in ('visible','back')]
        for layer,nodes in enumerate((cap,back)):
            d = np.linalg.norm(nodes[:,None]-q[None],axis=2)
            assert d.min(1).max()<.000001 and parts[tile['id']].get('ignorePhysics')=='true'
            for pt in q[d.argmin(1)]:
                key = (layer,*np.round(pt[:2],6))
                seams.setdefault(key,[]).append(pt)
        shape.append(Polygon(cap[[0,1,3,2],:2]))
        form = np.c_[cap[:,:2],np.ones(4)]
        front_fit,back_fit = [np.linalg.lstsq(form,nodes[:,2],rcond=None)[0]
                             for nodes in (cap,back)]
        fan = cap[[[0,1,2],[2,1,3]],:2]
        xy = covered_points(fan[abs(np.linalg.det(fan[:,1:]-fan[:,0,None]))>1e-9],hull)
        if len(xy):
            actual = depths(hull,xy)
            a = np.c_[xy,np.ones(len(xy))]
            embed.extend(actual-a@back_fit)
            clear.extend(a@front_fit-actual)
    painted = unary_union(shape)
    error = expected.symmetric_difference(painted).area
    # Area ignores interior zero-width seams between quantized polygons.
    assert error<1e-6, (info['source_id'],error)
    worst = max(np.linalg.norm(a[0]-np.asarray(a),axis=1).max() for a in seams.values())
    assert worst<.001
    return dict(id=info['source_id'],paint_tiles=len(shape),outline_area_error_m2=error,
                seam_max_mm=worst*1000,embedded_min_mm=float(min(embed)*1000),
                face_clear_min_mm=float(min(clear)*1000),face_clear_max_mm=float(max(clear)*1000))


def verify_numbers(b, parts, actual, doc):
    t = skin(b)
    hand = {r['source_id']:r for r in doc['details']['paint']}
    result = []
    for side, marks in MARKS.items():
        direction = unit(np.cross([0,1,0],[-side,-.04,-.10]))
        ranges = []
        for expected, pair in zip(('1161','1159'),marks):
            for i in pair:
                if i in hand:
                    result.append(verify_paint(b,parts,t,hand[i]))
                    continue
                p = parts[i]
                assert (p.get('id'),p.get('ignorePhysics'))==(expected,'true')
                frame = native.rotation(p.find('rotation'))
                loc = xml_xyz(p.find('position'))
                scale = xml_xyz(p.find('scale'))
                before = xml_xyz(b.old[i].find('scale'))
                assert np.array_equal(scale[:2],before[:2])
                assert frame[:,0]@direction<-.85 and frame[1,1]>.88
                h = local_hull(t,loc,frame)
                mesh = b.stock[p.get('id')]
                f = flat_glyph(mesh)*scale[None,None,:2]
                d = depths(h,covered_points(f,h))
                z = mesh[...,2]*scale[2]
                back,front = z.min()-d.min(),z.max()-d.max()
                assert back<-.007 and front>.003
                result.append(dict(id=i,back_embedded_min_mm=float(-back*1000),
                                   face_clear_min_mm=float(front*1000),
                                   face_clear_max_mm=float((z.max()-d.min())*1000)))
            white = pair[1]
            ids = [p['id'] for p in hand[white]['tiles']] if white in hand else [white]
            q = np.concatenate([actual[i].reshape(-1,3) for i in ids])@direction
            ranges.append([q.min(),q.max()])
        assert ranges[1][0]>ranges[0][1]
    return result
