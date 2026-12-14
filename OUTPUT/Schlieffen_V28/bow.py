"""Fit the marked strake and the break in the forecastle shell to Schlieffen's OBJ."""
from collections import defaultdict

import numpy as np

from geometry import document, ng, profile
from study import bow_crease, hull_surfaces


AFT = 36.63
DECK_JOIN = 47.33
FORECASTLE = 77.11333
FORE = 106.0
ARMOR_Y = 3.0775
SOURCE_ARMOR_TOP = 3.0795
SOURCE_DECK = 5.4795
DECK_TAPER = 98.1765
PAINT = "6B777B"
STATIONS = np.array([
    AFT, 38.17333, 40.145, 43.66, 45.6645, DECK_JOIN, 49.93, 50.22333,
    52.2, 54.864, 56.78667, 57.045, 61.89, 63.35, 64.0635, 66.42, 69.72,
    71.76667, 73.2645, 76.09, FORECASTLE, 82.46, 87.06, 89.1, 90.13,
    91.665, 94.73, 97.8, 98.022, DECK_TAPER, 99.2, 100.6, 100.8645,
    102.0, 103.686, 104.55, FORE,
])


def section(skin, z):
    # Sample just inside the two triangles at exact OBJ stations.
    return profile(skin, 2, float(z) + .000002)


def width(cut, y, side=1):
    a, b = cut[:, 0], cut[:, 1]
    selected = ((np.minimum(a[:, 1], b[:, 1]) <= y) &
                (np.maximum(a[:, 1], b[:, 1]) >= y) &
                (np.abs(a[:, 1] - b[:, 1]) > 1e-8))
    a, b = a[selected], b[selected]
    if not len(a):
        raise ValueError(f"No hull section at Y={y}")
    return float(np.max(side * (a[:, 0] + (b[:, 0] - a[:, 0]) *
                     ((y - a[:, 1]) / (b[:, 1] - a[:, 1])))))


def positive_end(part, z, tol=.0004):
    v, _ = ng.mesh(part)
    return v[(v[:, 0] > 0) & (np.abs(v[:, 2] - z) <= tol)]


def sample_end(parts, ids, z):
    pts = np.concatenate([positive_end(parts[i], z) for i in ids])
    levels = defaultdict(list)
    for x, y, _ in pts:
        levels[round(y, 5)].append(x)
    return np.array([(y, max(xs)) for y, xs in sorted(levels.items())])


def corners(z0, z1, lo0, hi0, lo1, hi1):
    """Build a whole-width 701 strip from two shared port/starboard sections."""
    return np.array([[s*x, y, z] for z, lo, hi in ((z1, lo1, hi1), (z0, lo0, hi0))
                     for y, x in (lo, hi) for s in (-1, 1)])


def part_slice(v, aft, fore, z0, z1):
    """Split a deck cap at a measured outline station without changing its elevation."""
    out = v.copy()
    row = (v[:4] - v[4:]) / (fore - aft)
    out[:4] = v[4:] + (z1 - aft) * row
    out[4:] = v[4:] + (z0 - aft) * row
    return out


def reshape_deck_tip(b):
    # The cap's plating remains the same height and thickness. Extend its straight
    # portion to the original break before starting the bowward taper.
    profile_ids = (270055, 270056, 270057, 270058)
    aft, fore = 97.8, 99.2
    aft_x = 9.7694
    fore_x = 9.6392
    width_at_break = 9.7655
    delta = width_at_break - np.interp(DECK_TAPER, [aft, fore], [aft_x, fore_x])
    new_ids = []
    for part in profile_ids:
        v, _ = ng.mesh(b.original[part])
        a = part_slice(v, aft, fore, aft, DECK_TAPER)
        f = part_slice(v, aft, fore, DECK_TAPER, fore)
        a[:4, 0] += np.sign(a[:4, 0]) * delta
        f[4:, 0] += np.sign(f[4:, 0]) * delta
        b.hex(a, iid=part, role="艏甲板折点收口")
        group = next(k for k, ids in b.group_ids.items() if part in ids)
        new_ids.append(b.hex(f, group=group, role="艏甲板折点收口", template=part))
    return new_ids


def armor_shoulder(b, source):
    # The OBJ's projecting armor strip ends at 100.8645. Forward of that
    # station the shell rises directly from the lower hull at the same breadth.
    first = 100.6
    end = 100.8645
    taper = end + .024
    before = sample_end(b.original, [11923], first)
    aft_lower = lambda z: (2.81, float(np.interp(z, [first, 102.0], [before[0, 1], 7.34074])))
    def upper(z):
        return (ARMOR_Y, width(section(source, z), SOURCE_ARMOR_TOP + .0006))

    bust = [(first, tuple(before[1])), (end, (ARMOR_Y, 7.455)),
            (taper, upper(taper)), (102.0, upper(102.0))]
    parts = []
    for k, ((z0, hi0), (z1, hi1)) in enumerate(zip(bust, bust[1:])):
        v = corners(z0, z1, aft_lower(z0), hi0, aft_lower(z1), hi1)
        if k == 0:
            parts.append(b.hex(v, iid=11923, role="下部装甲肩收口"))
        else:
            parts.append(b.hex(v, group="1", template=11923, role="下部装甲肩收口"))
    for i in (11924, 11925, 11926):
        v, _ = ng.mesh(b.original[i])
        for p in v[np.isclose(v[:, 1], ARMOR_Y, atol=1e-6)].copy():
            selected = np.all(np.isclose(v,p,atol=1e-8),axis=1)
            target = sample_end(b.original, [1417], FORE)[0,1] if p[2] > FORE-.001 else upper(p[2])[1]
            v[selected, 0] = np.sign(p[0])*target
        if i == 11925:
            z = 103.686
            lower_x = np.interp(z,[v[5,2],v[1,2]],[v[5,0],v[1,0]])
            mid = corners(z,z,(2.81,lower_x),upper(z),(2.81,lower_x),upper(z))[:4]
            parts.append(b.hex(np.vstack([mid,v[4:]]),iid=i,role="下部装甲肩收口"))
            parts.append(b.hex(np.vstack([v[:4],mid]),group="1",template=i,role="下部装甲肩收口"))
            continue
        parts.append(b.hex(v, iid=i, role="下部装甲肩收口"))
    return parts


def apply(b):
    source = hull_surfaces(b.src)
    crease = bow_crease(source)
    assert len(crease) == 3
    start_crease = float(crease[0, 2])
    end_crease = float(crease[-1, 2])
    cap_ids = reshape_deck_tip(b)
    armor_ids = armor_shoulder(b, source)

    # The lower interface lies at the real armor shoulder. The older fit filled
    # that return using the width of the armor below instead of the side sheet.
    aft_end = sample_end(b.original, [1237], AFT)
    fore_end = sample_end(b.original, [1417,1418,1419,1420], FORE)
    cap_points = np.array([
        [FORECASTLE, 9.76948, 7.73520], [82.46, 9.7695, 7.73553],
        [97.8, 9.76939, 7.73985], [DECK_TAPER, 9.7655, 7.74039171],
        [99.2, 9.6392, 7.7420], [100.6, 9.454, 7.7441],
        [102.0, 9.26779, 7.74634], [FORE, 8.72590, 7.76830],
    ])
    pinned = {
        49.93: 13.97905, 61.89: 12.87316, 63.35: 12.72777,
    }
    rows = {}
    crown_mid = {}
    for z in STATIONS:
        cut = section(source, z)
        # Use two width samples inside the blue plate rather than a straight
        # strip between the armor crown and the deck edge.
        x0 = width(cut, SOURCE_ARMOR_TOP + .0006)
        x1 = width(cut, 3.62)
        x2 = width(cut, 4.28)
        if z == AFT:
            x0, x1, x2 = np.interp([ARMOR_Y, 3.62, 4.28], aft_end[:,0], aft_end[:,1])
        if z == FORE:
            x0, x2 = fore_end[:2, 1]
            x1 = float(np.interp(3.62, fore_end[:,0], fore_end[:,1]))
        row = [(ARMOR_Y,x0),(3.62,x1),(4.28,x2)]

        if z <= DECK_JOIN:
            y = 5.39
            top = float(np.interp(z, [AFT,43.66,DECK_JOIN], [aft_end[-1,1],14.409485,14.17005]))
            row.append((y,top))
        if z >= DECK_JOIN:
            if z < start_crease:
                ytop = float(np.interp(z,[DECK_JOIN,FORECASTLE,87.06,start_crease],
                                      [5.50,5.50,SOURCE_DECK,SOURCE_DECK]))
                xtop = pinned[z] if z in pinned else width(cut,SOURCE_DECK-.0001)
                if z == DECK_JOIN:
                    xtop = 14.17005
            elif z <= end_crease:
                ytop = float(np.interp(z,crease[:,2],crease[:,1]))
                xtop = float(crease[0,0])
            else:
                # The slope from the keel side already reaches the outer
                # contour here. Follow the high shoulder into the bow.
                ytop = float(crease[-1,1])
                xtop = width(cut,ytop)
            middle = float(np.interp(z, [DECK_JOIN,49.93], [5.39,4.88]))
            xmid = width(cut, middle)
            if z >= FORECASTLE:
                middle = 4.28 + (ytop - 4.28) * ((5.5 - 4.28) / (6.63 - 4.28))
                if z > end_crease:
                    middle = float(np.interp(z,[end_crease,102,FORE],[middle,5.5,5.5]))
                xmid = width(cut,middle)
            if z == DECK_JOIN:
                xmid = row[-1][1]
            if z == FORE:
                middle, xmid = fore_end[2]
                xtop = float(np.interp(ytop,fore_end[:,0],fore_end[:,1]))
            if z >= end_crease:
                yc = 6.63
                if z == end_crease:
                    # Exact T intersection where the additional split starts
                    # on the old end section, without a step in the face.
                    xc = float(np.interp(yc,[middle,ytop],[xmid,xtop]))
                elif z == FORE:
                    xc = fore_end[3,1]
                else:
                    xc = width(cut,yc)
                crown_mid[z] = (yc,xc)
            if z != DECK_JOIN:
                row.append((middle,xmid))
            row.append((ytop,xtop))
        if z >= FORECASTLE:
            cap_x = float(np.interp(z, cap_points[:,0], cap_points[:,1]))
            cap_y = float(np.interp(z, cap_points[:,0], cap_points[:,2]))
            if z == FORE:
                cap_y, cap_x = fore_end[-1]
            bottom_x = float(crease[0,0]) if z < start_crease else row[-1][1]
            row.append((row[-1][0],bottom_x))
            row.append((cap_y,cap_x))
        rows[z] = row

    # Move the existing wall's fore edge by the submillimetric part-spacing
    # difference to meet the new forecastle station.
    v, _ = ng.mesh(b.original[70000])
    assert np.max(np.abs(v[:4,2] - FORECASTLE)) <= .0004
    v[:4,2] = FORECASTLE
    b.hex(v, iid=70000, role="艏楼艉接面")

    targets = [1247, *range(270001,270055), 70001, 7459, 7460, 1412]
    b.remove(targets)
    bands = []
    for z0,z1 in zip(STATIONS,STATIONS[1:]):
        a, f = rows[z0], rows[z1]
        count = 3 if z1 <= DECK_JOIN else 4
        solids = [(a[k],a[k+1],f[k],f[k+1]) for k in range(count)]
        if z0 >= end_crease:
            solids[-1:] = [(a[3],crown_mid[z0],f[3],crown_mid[z1]),
                           (crown_mid[z0],a[4],crown_mid[z1],f[4])]
        if z0 >= FORECASTLE:
            solids.append((a[-2],a[-1],f[-2],f[-1]))
        ids = [b.hex(corners(z0,z1,*solid), group="1", template=1247, color=PAINT,
                     role="蓝标船壳与艏折线") for solid in solids]
        bands.append({"z": [float(z0),float(z1)], "parts": ids})
    b.record["bow"] = {
        "span_m": [AFT,FORE], "source_crease_xyz_m": crease.tolist(),
        "bands": bands, "original_replaced": targets,
        "lower_armor_join_parts": armor_ids, "deck_tip_parts": cap_ids,
        "weather_deck_below_crease_m": SOURCE_DECK,
    }


def mean_face_distance(a, b):
    """Maximum distance between the corresponding vertices of shared 701 faces."""
    d = np.linalg.norm(a[:,None,:] - b[None,:,:],axis=2)
    return float(max(np.min(d,axis=0).max(),np.min(d,axis=1).max()))


def point_edge_distance(p, a, b):
    edge = b-a
    at = np.clip(np.dot(p-a,edge)/np.dot(edge,edge),0,1)
    return float(np.linalg.norm(p-(a+at*edge)))


def mesh_faces(parts, ids):
    chunks = []
    for i in ids:
        v,f = ng.mesh(parts[i])
        chunks.append(v[f])
    return np.concatenate(chunks)


def verify(built_path, record, source):
    """Read the final XML and check all affected exposed interfaces on both sides."""
    _, _, parts, _ = document(built_path)
    skin = hull_surfaces(source)
    bands = record["bands"]
    vertices = {i:ng.mesh(parts[i])[0] for band in bands for i in band["parts"]}
    for i,v in vertices.items():
        side = v[ng.F[:2]]
        normals = np.cross(side[:,1]-side[:,0], side[:,2]-side[:,0])
        assert (normals[:,2]>0).all() and v[:4,2].mean()>v[4:,2].mean(), i
        assert ng.volume(v,ng.F)>0 and parts[i].find("color").get("hex")==PAINT, i

    contacts = []
    for band in bands:
        ids = band["parts"]
        for i,j in zip(ids,ids[1:]):
            lower, upper = vertices[i],vertices[j]
            if len(ids)==5 and j==ids[-1] and band["z"][1]<=record["source_crease_xyz_m"][0][2]:
                # Both solids share one elevation, with the weather deck wider.
                assert np.max(np.abs(lower[[2,3,6,7],1]-upper[[0,1,4,5],1]))<.001
                assert np.abs(lower[[2,3,6,7],0]).min()+1e-3 >= np.abs(upper[[0,1,4,5],0]).max() or (
                    np.abs(lower[[2,3,6,7],0])+1e-3 >= np.abs(upper[[0,1,4,5],0])).all()
                continue
            contacts.append(mean_face_distance(lower[[2,3,6,7]],upper[[0,1,4,5]]))
    for left,right in zip(bands,bands[1:]):
        ids, nxt = left["parts"],right["parts"]
        if len(ids)==5 and len(nxt)==6:
            for i,j in zip(ids[:3]+ids[-1:],nxt[:3]+nxt[-1:]):
                contacts.append(mean_face_distance(vertices[i][:4],vertices[j][4:]))
            a, c, d = (vertices[i] for i in (ids[3],nxt[3],nxt[4]))
            contacts.append(mean_face_distance(a[:4],np.vstack([c[4:6],d[6:8]])))
            for i in range(2):
                contacts.append(point_edge_distance(c[6+i],a[i],a[i+2]))
            continue
        for i,j in zip(ids,nxt):
            contacts.append(mean_face_distance(vertices[i][:4],vertices[j][4:]))
    last = bands[-1]["parts"]
    lower_fore = ng.mesh(parts[1417])[0][4:]
    a, b = [vertices[i][:4] for i in last[:2]]
    contacts.append(mean_face_distance(lower_fore,np.vstack([a[:2],b[2:]])))
    for i in range(2):
        contacts.append(point_edge_distance(a[2+i],lower_fore[i],lower_fore[i+2]))
    for i,j in zip(last[2:4], [1418,1419]):
        contacts.append(mean_face_distance(vertices[i][:4],ng.mesh(parts[j])[0][4:]))
    fore = ng.mesh(parts[1420])[0][4:]
    a, b = [vertices[i][:4] for i in last[-2:]]
    contacts.append(mean_face_distance(fore,np.vstack([a[:2],b[2:]])))
    for i in range(2):
        contacts.append(point_edge_distance(a[2+i],fore[i],fore[i+2]))
    aft = ng.mesh(parts[1237])[0][:4]
    a, mid, b = [vertices[i][4:] for i in bands[0]["parts"]]
    contacts.append(mean_face_distance(aft,np.vstack([a[:2],b[2:]])))
    for row in (a,mid):
        for i in range(2):
            contacts.append(point_edge_distance(row[2+i],aft[i],aft[i+2]))
    upper_aft = ng.mesh(parts[70000])[0][:4]
    first_forecastle = next(band["parts"][-1] for band in bands if band["z"][0] == FORECASTLE)
    contacts.append(mean_face_distance(upper_aft,vertices[first_forecastle][4:]))
    assert max(contacts) <= .001, sorted(contacts)[-10:]

    crease_pts = np.asarray(record["source_crease_xyz_m"])
    joined_points = np.concatenate([vertices[x] for band in bands for x in band["parts"]],axis=0)
    crease_errors = []
    for s in (-1,1):
        crease_errors.extend(np.linalg.norm(
            crease_pts[:,None,:]*[s,1,1]-joined_points[None,:,:],axis=2).min(1))
    crease_error = float(max(crease_errors))
    assert crease_error <= .001, crease_error
    armor = mesh_faces(parts,[*range(787,805),11911,11912,11913,11914,11921,11922,
                                  *record["lower_armor_join_parts"]])
    shell_base = mesh_faces(parts,[band["parts"][0] for band in bands])
    interface = []
    for z in np.linspace(AFT+.001,FORE-.001,570):
        for s in (-1,1):
            top_lower = width(section(armor,z),ARMOR_Y-.000001,s)
            foot_upper = width(section(shell_base,z),ARMOR_Y+.000001,s)
            interface.append(top_lower-foot_upper)
            if z > 100.889:
                assert abs(interface[-1]) <= .001, (z,interface[-1])
    assert min(interface) >= -.001, min(interface)

    # Compare the actual exterior on each side at the same OBJ elevations.
    _,_,before,_ = document(built_path.parent/"input.na")
    old_faces = mesh_faces(before,record["original_replaced"])
    new_faces = mesh_faces(parts,vertices)
    width_stats = []
    for lo,hi,heights in (
        (AFT,FORECASTLE,(3.18,3.38,3.60,3.8,4.,4.28,4.5,4.8,5.1,5.35)),
        (FORECASTLE,89.1,(3.18,3.6,4.1,4.28,4.5,4.8,5.1,5.35)),
        (89.1,98.022,(3.18,3.6,4.1,4.28,4.5,4.8,5.1,5.35,5.7,6.1,6.4,6.8,7.2,7.6)),
        (98.022,FORE,(3.18,3.6,4.1,4.28,4.5,4.8,5.1,5.35,5.7,6.1,6.4,6.8,7.2,7.6)),
    ):
        before_errors, after_errors = [],[]
        for z in np.arange(lo+.0625,hi,.125):
            obj, old, new = [section(f,z) for f in (skin,old_faces,new_faces)]
            for y in heights:
                for s in (-1,1):
                    x = width(obj,y,s)
                    before_errors.append(abs(width(old,y,s)-x))
                    after_errors.append(abs(width(new,y,s)-x))
        width_stats.append({
            "z_m": [lo,hi], "sample_count":len(after_errors),
            "v27_mean_error_mm":1000*float(np.mean(before_errors)),
            "candidate_mean_error_mm":1000*float(np.mean(after_errors)),
            "candidate_p95_error_mm":1000*float(np.quantile(after_errors,.95)),
            "candidate_max_error_mm":1000*max(after_errors),
        })
    return {"parts":len(vertices), "joined_vertex_pairs":len(contacts)*4,
            "max_join_error_m":max(contacts), "max_crease_error_m":crease_error,
            "armor_shelf_max_overhang_m":max(interface),
            "source_widths":width_stats}
