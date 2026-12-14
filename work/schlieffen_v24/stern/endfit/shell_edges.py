"""Check corresponding external vertices/edges on the original and revised stern."""
import argparse
import hashlib
import itertools
import json
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
from shapely.geometry import MultiPoint, Polygon, box
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
sys.path.insert(0, str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts'))
from native_geometry import mesh

SKIN = set(range(66000, 66035)) | {66089}
BELTS = set(range(66059, 66089))
DECK = set(range(66035, 66059))
TOL = .001


def parts(path):
    return {int(p.get('instanceId')): p for p in ET.parse(path).findall('ship/part')}


def point_at(a, b, t):
    return a + t * (b - a)


def shell_edges(vertices, side):
    # All the refitted upper and lower shell pieces are continuous full-beam
    # solids. Their four side corners form the actual native outer quadrilateral.
    corners = vertices[vertices[:, 0] * side > 0]
    if len(corners) != 4:
        raise ValueError(corners)
    polygon = MultiPoint(corners[:, [2, 1]]).convex_hull
    if polygon.geom_type != 'Polygon' or len(polygon.exterior.coords) != 5:
        raise ValueError((corners, polygon))
    order = [np.argmin(np.linalg.norm(corners[:, [2, 1]] - q, axis=1)) for q in polygon.exterior.coords[:-1]]
    return [(corners[a], corners[b]) for a, b in zip(order, order[1:] + order[:1])]


def edge_pairs(edges, first, second=None, axes=(2, 1), search_distance=.000001):
    # Intersect projected collinear boundary runs. The two ends of the common
    # subinterval bound the Euclidean 3-D error for the full linear edge.
    pairs = itertools.combinations(sorted(first), 2) if second is None else itertools.product(sorted(first), sorted(second))
    records = []
    for i, j in pairs:
        for a, b in edges[i]:
            ab = (b - a)[list(axes)]
            length = np.linalg.norm(ab)
            if length < 1.e-8:
                continue
            direction = ab / length
            normal = np.array([-direction[1], direction[0]])
            for c, d in edges[j]:
                rel = np.array([c - a, d - a])[:, list(axes)]
                if max(abs(rel @ normal)) > search_distance:
                    continue
                tc, td = rel @ direction
                lo = max(0, min(tc, td))
                hi = min(length, max(tc, td))
                if hi - lo < .000001:
                    continue
                gap = []
                for t in (lo, hi):
                    x = point_at(a, b, t / length)
                    y = point_at(c, d, (t - tc) / (td - tc))
                    gap.append(float(np.linalg.norm(x - y)))
                records.append(dict(parts=[i, j], endpoints_m=gap, run_m=float(hi - lo)))
    return records


def edges_at_z(points, z, side):
    # Old far-aft #6352/#6353 have near and far corners on both the inner
    # and outer skin. For each end ordinate use the extreme outboard corner.
    col = points[np.isclose(points[:, 2], z, atol=.0001, rtol=0) & (points[:, 0]*side>0)]
    rows = []
    for level in sorted(set(col[:, 1])):
        at_height = col[np.isclose(col[:, 1], level, atol=1e-7, rtol=0)]
        rows.append(at_height[np.argmax(at_height[:, 0]*side)])
    return list(zip(rows[:-1], rows[1:]))


def facet_error(part, baseline):
    sys.path.insert(0, str(WORK))
    from v24_common import primary_src
    main = primary_src()
    white = [i for i, p in baseline.items() if p.find('color').get('hex') == 'FFFFFF']
    volumes = [mesh(baseline[i])[0] for i in white]
    white_interval = [float(min(v[:,2].min() for v in volumes)), float(max(v[:,2].max() for v in volumes))]
    result = {}
    for side in (-1,1):
        lower = np.min(main[:,:,1], axis=1)
        facets = main[(np.min(main[:,:,0]*side,axis=1)>2.8)
                      &(np.min(main[:,:,2],axis=1)<-105.99)&(np.max(main[:,:,2],axis=1)>-125.51)
                      &(lower>3.078)&(lower<3.081)&(np.max(main[:,:,1],axis=1)>5.57)]
        src = [(Polygon(t[:,[2,1]]), np.linalg.solve(np.c_[t[:,2],t[:,1],np.ones(3)],t[:,0])) for t in facets]
        block = box(white_interval[0], 0, white_interval[1], 20)
        errors = []
        white_errors = []
        before = unary_union([MultiPoint(v[:,[2,1]]).convex_hull for v in volumes])
        after = []
        for i in sorted(SKIN):
            v,f = mesh(part[i])
            for tri in v[f]:
                if min(tri[:,0]*side)<1:
                    continue
                face = Polygon(tri[:,[2,1]])
                if face.area < 1.e-12:
                    continue
                after.append(face)
                plane = np.linalg.solve(np.c_[tri[:,2],tri[:,1],np.ones(3)],tri[:,0])
                for outline, reference in src:
                    clip = face.intersection(outline)
                    for region, values in [(clip, errors), (clip.intersection(block), white_errors)]:
                        if region.geom_type != 'Polygon' or region.area<1.e-12:
                            continue
                        verts = np.array(region.exterior.coords)
                        # A linear difference attains its extremes at the vertices of
                        # the convex intersection polygon of these two actual triangles.
                        values.extend(abs(np.c_[verts,np.ones(len(verts))]@(plane-reference)))
        coverage = unary_union(after).intersection(block)
        result[str(side)] = dict(source_triangles=len(facets), maximum_white_error_m=max(white_errors),
            maximum_extended_transition_error_m=max(errors), white_comparison_vertices=len(white_errors),
            white_original_projected_area_m2=before.area, original_area_below_or_above_upper_skin_m2=before.difference(coverage).area)
        lower_and_deck = [MultiPoint(mesh(part[i])[0][:,[2,1]]).convex_hull for i in BELTS|DECK]
        combined = unary_union([coverage,*lower_and_deck])
        result[str(side)]['uncovered_marked_area_including_lower_tier_and_deck_m2']=before.difference(combined).area
    return dict(white_ids=white, interval_m=white_interval, sides=result)


def deck_checks(v):
    checks = {}
    tops = {i:[(v[i][a],v[i][b]) for a,b in ((2,3),(3,7),(7,6),(6,2))] for i in DECK}
    checks['deck_top_shared_edges'] = edge_pairs(tops, DECK,axes=(2,0))
    bottoms = {i:[(v[i][a],v[i][b]) for a,b in ((0,1),(1,5),(5,4),(4,0))] for i in DECK}
    checks['deck_bottom_shared_edges'] = edge_pairs(bottoms, DECK,axes=(2,0))
    for side in (-1,1):
        outside = {i:shell_edges(v[i],side) for i in SKIN}
        metal = [i for i in DECK if (i-66035)%3 == (2 if side>0 else 0)]
        for i in metal:
            near=max(range(2),key=lambda j:v[i][j,0]*side)
            outside[i]=[(v[i][near],v[i][near+4])]
        checks[f'deck_bearing_shell_{side}'] = edge_pairs(outside,SKIN,metal)
    for z,new,old in [(-125.5,(66035,66036,66037),(5714,5715,5713)),(-106.,(66056,66057,66058),(899,898,900))]:
        rows = []
        for i,j in zip(new,old):
            def endrows(k):
                t=v[k][abs(v[k][:,2]-z)<.0001]
                return t[np.argsort(t[:,1])][-2:],t[np.argsort(t[:,1])][:2]
            for a,b in zip(endrows(i),endrows(j)):
                # At -106 the wooden face of the adjacent old deck is made from
                # the painted upper finish and its lower load-bearing base.
                if j == 898 and abs(a[0,1]-v[i][:4,1].min())<.001:
                    b=endrows(897)[1]
                a=a[np.argsort(a[:,0])];b=b[np.argsort(b[:,0])]
                rows.append(dict(parts=[i,j if not (j==898 and abs(a[0,1]-v[i][:4,1].min())<.001) else 897],
                                 endpoints_m=np.linalg.norm(a-b,axis=1).tolist(),run_m=float(abs(a[1,0]-a[0,0]))))
        checks[f'deck_end_{z}']=rows
    return checks


def audit(path):
    part = parts(path)
    baseline = parts(WORK / 'input_V23.na')
    added = SKIN | BELTS | DECK
    deck_sources = {p for p in DECK if (p-66035)%3==1}
    tree = ET.parse(path).find('ship')
    groups = {x.get('hotkey'):set(map(int, x.get('ids').split(','))) for x in tree.findall('partGroups/group')}
    assert all((i in groups['3']) and not (i in groups['4']) for i in deck_sources)
    assert all(part[i].get('ignorePhysics')==baseline[5718].get('ignorePhysics') for i in deck_sources)
    assert added & groups['5'] == DECK-deck_sources
    assert added & groups['1'] == SKIN|BELTS
    v={i:mesh(part[i])[0] for i in added|set(range(6312,6320))|{6352,6353,668,725,895,896,5713,5714,5715,897,898,899,900}}
    tests = deck_checks(v)
    shelves = []
    for side in (-1,1):
        edges={i:shell_edges(v[i],side) for i in SKIN|BELTS|set(range(6312,6320))}
        for name,records in [
            ('skin_internal',edge_pairs(edges,SKIN)),
            ('belt_internal',edge_pairs(edges,BELTS)),
            ('lower_belt_to_old_shell',edge_pairs(edges,BELTS,set(range(6312,6320)))),
        ]:
            tests[f'{side}_{name}']=records
        # The width of the exposed integral shelf is positive forward of
        # z=-114.342. Its inner edge lies on the same Y as the upper shell foot.
        upper = edge_pairs(edges,BELTS,SKIN)
        tests[f'{side}_upper_belt_to_skin'] = []
        for r in upper:
            if r['parts'][0]>=66080 and r['parts'][1] in {66000,66001,66003}:
                lower,skin=r['parts']
                # Corresponding saved skin-foot points sit on a top triangle
                # of the integral hull below, possibly inboard of its edge.
                belt_tri=mesh(part[lower])
                mask=np.array([set(face)<={2,3,6,7} for face in belt_tri[1]])
                tri=belt_tri[0][belt_tri[1][mask]]
                foot=sorted((x for x in edges[skin] if max(x[0][1],x[1][1])<=3.079501),
                            key=lambda x:-abs(x[1][2]-x[0][2]))[0]
                lo=max(min(foot[0][2],foot[1][2]),v[lower][:,2].min())
                hi=min(max(foot[0][2],foot[1][2]),v[lower][:,2].max())
                a,b=foot
                residual=[]
                for zpoint in (lo,(lo+hi)/2,hi):
                    q=point_at(a,b,(zpoint-a[2])/(b[2]-a[2]))
                    for t in tri:
                        xy=t[:,[0,2]]
                        normal=np.cross(t[1]-t[0],t[2]-t[0])
                        normal=normal/np.linalg.norm(normal)
                        from shapely.geometry import Point
                        if Polygon(xy).buffer(2e-8).covers(Point(q[[0,2]])):
                            residual.append(float(abs((q-t[0])@normal)))
                            break
                    else:
                        raise ValueError(('unsupported shelf run',lower,skin,q))
                shelves.append(dict(**r,side=side,stations=[lo,hi],foot_to_shelf_plane_max_m=max(residual)))
            else:
                tests[f'{side}_upper_belt_to_skin'].append(r)
        # A steel shelf intentionally separates the upper and lower tiers of
        # the casemate, so compare the upper margin of the aperture to its own
        # side shell at the two decks and never to a different height tier.
        for z,prior in [(-125.5,{6352 if side==1 else 6353}),(-106.,{668,725,895,896})]:
            local={i:edges_at_z(v[i],z,side) for i in SKIN|BELTS|prior}
            tests[f'{side}_end_{z}']=edge_pairs(local,SKIN|BELTS,prior,search_distance=.0001)
    return tests,shelves,facet_error(part,baseline)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('source',type=Path,nargs='?',default=WORK/'stern/branch.na')
    ap.add_argument('--report',type=Path,default=HERE/'stern_finish.json')
    args=ap.parse_args()
    tests,ledges,facets=audit(args.source)
    groups_ok = {}
    original = ET.parse(WORK/'input_V23.na').find('ship')
    branch = ET.parse(WORK/'stern/branch.na').find('ship')
    oparts = {int(p.get('instanceId')):p for p in original.findall('part')}
    bparts = {int(p.get('instanceId')):p for p in branch.findall('part')}
    removed = set(oparts)-set(bparts)
    expected_remove = set(json.loads((WORK/'stern/report.json').read_text(encoding='utf-8'))['removed'])
    assert removed == expected_remove
    assert set(bparts)-set(oparts) == SKIN|BELTS|DECK
    for a,b in zip(original.findall('partGroups/group'),branch.findall('partGroups/group')):
        ids=lambda n:set(map(int,n.get('ids').split(',')))
        before,after=ids(a),ids(b)
        assert before-removed == after & oparts.keys()
        assert a.get('primary')==b.get('primary') and int(b.get('primary')) in after
        groups_ok[a.get('hotkey')] = dict(name=a.get('name'),removed=sorted(before-after),added=sorted(after-before))
    archive=Path('E:/海军素材/模型/施里芬.zip')
    with zipfile.ZipFile(archive) as zipped:
        model=next(x for x in zipped.namelist() if x.endswith('.obj'))
        with zipped.open(model) as handle:
            objhash=hashlib.file_digest(handle,'sha256').hexdigest()
    passed=(all(rows and all(max(r['endpoints_m'])<=TOL for r in rows) for rows in tests.values())
            and all(q['foot_to_shelf_plane_max_m']<=TOL for q in ledges)
            and all(q['maximum_white_error_m']<=TOL and q['uncovered_marked_area_including_lower_tier_and_deck_m2']<1.e-8 for q in facets['sides'].values()))
    report=dict(candidate=str(args.source.resolve()), sha256=hashlib.sha256(args.source.read_bytes()).hexdigest(),
                stern_branch_sha256=hashlib.sha256((WORK/'stern/branch.na').read_bytes()).hexdigest(),
                input_sha256=hashlib.sha256((WORK/'input_V23.na').read_bytes()).hexdigest(),stern_branch_groups=groups_ok,
                painted_added_only=0,load_bearing_wood_replacements=8,wood_source=5718,
                passed=bool(passed), OBJ_scale=15, source=str(archive),obj_sha256=objhash, tolerance_m=TOL,
                original_white_facets=facets, integral_ledge_intervals=ledges,
                joint_count=sum(map(len,tests.values())), joints=tests, runtime_load=False)
    args.report.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    for name,rows in tests.items():
        bad=[r for r in rows if max(r['endpoints_m'])>TOL]
        print(name,len(rows),'worst',max((max(q['endpoints_m']) for q in rows),default=0),'out',len(bad))
        print([(q['parts'],np.round(q['endpoints_m'],5).tolist()) for q in bad][:25])
    print(facets)
    raise SystemExit(int(not passed))
