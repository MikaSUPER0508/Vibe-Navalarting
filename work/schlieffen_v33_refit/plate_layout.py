from collections import Counter, defaultdict
from functools import lru_cache

import numpy as np
from shapely import LineString, Polygon, get_coordinates, orient_polygons, polygonize, transform, union_all

from fit_sections import LOWER_LIP, TOP_LIP, ray_x_batch
from survey_marks import FLOOR, FORE_Z, HIGH_Z, LOW_Z, ng, profiles
from build_forward_collars import full_width

SIDE_KNOTS = np.array([LOW_Z, 36.63, 103.686, FORE_Z])
SIDE_EDGE = np.array([5.39, TOP_LIP, TOP_LIP, 5.5])
DECK_KNOTS = np.array([HIGH_Z, 97.8, 102.0, FORE_Z])
DECK_EDGE = np.array([7.7369, 7.73985, 7.74634, 7.7683])
FORE_TRANSITION = 105.465


def boundary_from(part, z):
    v, _ = ng.mesh(part)
    own = v[(v[:, 0] > 0) & np.isclose(v[:, 2], z, atol=1e-4, rtol=0)]
    return sorted(own, key=lambda p: p[1])


def main_domains():
    edge_y = np.interp(FORE_TRANSITION,SIDE_KNOTS,SIDE_EDGE)
    lower = Polygon([(LOWER_LIP, LOW_Z), (LOWER_LIP, FORE_TRANSITION),
                     (edge_y, FORE_TRANSITION),
                     *[(y,z) for y,z in zip(SIDE_EDGE[::-1],SIDE_KNOTS[::-1]) if z<FORE_TRANSITION]])
    upper_z = np.unique(np.r_[DECK_KNOTS[DECK_KNOTS < FORE_TRANSITION],
                              SIDE_KNOTS[(SIDE_KNOTS >= HIGH_Z)&(SIDE_KNOTS < FORE_TRANSITION)],
                              FORE_TRANSITION])
    roof = np.interp(upper_z, DECK_KNOTS, DECK_EDGE)
    course = np.interp(upper_z, SIDE_KNOTS, SIDE_EDGE)
    upper = Polygon([(TOP_LIP, HIGH_Z), *list(zip(course[1:], upper_z[1:])),
                     *list(zip(roof[::-1], upper_z[::-1])), (6.63, HIGH_Z), (5.5, HIGH_Z)])
    return lower, upper


def outer_facets(source, area):
    retained = []
    for t in source:
        chart = Polygon(t[:, 1:])
        if chart.area <= 1e-9:
            continue
        visible = chart.intersection(area)
        if visible.area <= 1e-9:
            continue
        q = get_coordinates(visible.representative_point())
        surface_x = ray_x_batch(t[None], q)[0]
        envelope = ray_x_batch(source, q)[0]
        if abs(surface_x - envelope) < 0.001:
            retained.append((t, visible))
    return retained


def plate_cells(source):
    lower, upper = main_domains()
    guides = [lower.boundary, upper.boundary]
    guides.extend(poly.boundary for domain in (lower, upper) for _, poly in outer_facets(source, domain))
    # One real material boundary. The stock 0-mm armor plates start at Z=102,
    # above the low side, and remain a separate group in the replacement.
    guides.append(LineString([(TOP_LIP, 102), (7.74634, 102)]))
    # Use the start/end bulkheads as actual section controls; intermediate
    # construction heights are not projected through the complete hull.
    guides.extend(LineString([(y0, z), (y1, z)]) for z, y0, y1 in (
        (36.63, LOWER_LIP, TOP_LIP),
        (89.100, LOWER_LIP, np.interp(89.100, DECK_KNOTS, DECK_EDGE))))
    def snap_features(coords):
        out = coords.copy()
        y,z = out.T
        # The source and the game export represent the same turn at
        # slightly different precisions. One shared cut keeps both sides.
        for station in (45.6645, 64.065, 82.464, 91.665, 100.8645, 105.465):
            z[abs(z-station) < 0.0048] = station
        y[abs(y-4.28) < 0.0007] = 4.28
        return out
    merged = union_all([transform(guide,snap_features) for guide in guides], grid_size=1e-7)
    cells = [p for p in polygonize(list(merged.geoms)).geoms if p.area > 1e-8]
    return [np.asarray(p.exterior.coords)[:-1] for p in orient_polygons(cells, exterior_cw=True)]


def even_rings(rings):
    edge_use = defaultdict(list)
    memberships = []
    for i, q in enumerate(rings):
        around = [tuple(sorted((tuple(a), tuple(b)))) for a, b in zip(q, np.roll(q, -1, axis=0))]
        memberships.append(around)
        for edge in around:
            edge_use[edge].append(i)
    # Pair odd chart boundaries through shared edges, so added stops are
    # carried by both panels instead of forming hanging intersections.
    neighbours = [[] for _ in rings]
    for edge, cells in edge_use.items():
        if len(cells) == 2:
            i, j = cells
            neighbours[i].append((j, edge))
            neighbours[j].append((i, edge))
    visited, selected = set(), set()

    def settle(i, via):
        visited.add(i)
        for j, edge in sorted(neighbours[i], key=lambda it: len(rings[it[0]]) % 2, reverse=True):
            if j not in visited:
                settle(j, edge)
        if (len(rings[i]) + sum(e in selected for e in memberships[i])) % 2 != 0:
            if via is None:
                candidates = [e for e in memberships[i] if len(edge_use[e]) == 1]
                if not candidates:
                    raise ValueError("Odd plate region has no edge for its closing point")
                via = max(candidates, key=lambda e: np.linalg.norm(np.subtract(*e)))
            selected.add(via)

    for i in range(len(rings)):
        if i not in visited:
            settle(i, None)
    for ring, edges in zip(rings, memberships):
        out = []
        for p, edge in zip(ring, edges):
            out.append(p)
            if edge in selected:
                out.append(np.mean(edge, axis=0).round(9))
        yield np.asarray(out)


def cut_quads(ring, width, lower_transform):
    """Prefer whole plates. Split even polygons only where a single 701 cannot express the chart."""
    q = list(map(tuple, ring))

    @lru_cache(None)
    def solve(nodes):
        p = np.asarray(nodes)
        if len(p) == 4:
            if not Polygon(p).is_valid:
                return None
            nominal = p.copy()
            mapped = lower_transform(nominal)
            values = width(nominal)
            if Polygon(mapped).area < 1e-10:
                return None
            closest = compact_layout(mapped, values)
            if closest is not None:
                return [closest]
            return None
        poly = Polygon(p)
        best = None
        for i in range(len(p)):
            for j in range(i+3, len(p) - (2 if i == 0 else 0), 2):
                line = LineString([p[i],p[j]])
                if not poly.covers(line):
                    continue
                one = nodes[i:j+1]
                two = nodes[j:]+nodes[:i+1]
                if len(one)<4 or len(two)<4:
                    continue
                if min(Polygon(one).area, Polygon(two).area) < 1e-9:
                    continue
                first = solve(one)
                second = solve(two)
                if first and second:
                    candidate = first + second
                    if best is None or len(candidate) < len(best):
                        best = candidate
        return best

    panels = solve(tuple(q))
    if panels:
        return panels
    if len(q) == 4:
        return inset(ring, width, lower_transform)
    # Retain the original outline; a center join is used only for a
    # residual polygon which cannot be cut with a legal native diagonal.
    c = get_coordinates(Polygon(ring).representative_point())[0]
    for center in [c, (ring + c).mean(axis=0)/2, *[0.65*c + 0.35*p for p in ring]]:
        for phase in (0, 1):
            patches = [np.array([ring[i % len(ring)], ring[(i+1) % len(ring)], ring[(i+2) % len(ring)], center])
                       for i in range(phase, len(ring), 2)]
            if any(not Polygon(ring).covers(Polygon(p)) for p in patches):
                continue
            result = [compact_layout(lower_transform(p), width(p)) for p in patches]
            if all(p is not None for p in result):
                return result
    raise ValueError(f"Cannot close plate without crossing a source edge: {ring.tolist()}")


def compact_layout(chart, breadth):
    points = np.c_[breadth, chart]
    candidates = []
    for k in range(4):
        q = np.roll(points, -k, axis=0)
        if q[1, 1] <= q[0, 1] or q[:2, 2].mean() <= q[2:, 2].mean():
            continue
        v = np.array(full_width(*q))
        side = v[ng.F[[4, 5]]]
        n = np.cross(side[:, 1]-side[:, 0], side[:, 2]-side[:, 0])
        if n[:, 0].min() < -1e-9 or n[:, 0].max() < 1e-9 or ng.volume(v, ng.F) <= 1e-9:
            continue
        # A planar triangular plate can carry an extra collinear point.
        # Keep it whole only if the saved diagonal stays on the same plane.
        almost = np.abs(n[:,0]) < 1e-9
        if almost.any() and np.linalg.norm(n[almost],axis=1).max() > 1e-6:
            continue
        candidates.append((n[:, 0].min(),v))
    return max(candidates,key=lambda item:item[0])[1] if candidates else None


def inset(chart, width, transform):
    center = get_coordinates(Polygon(chart).representative_point())[0]
    random = np.random.default_rng(12)
    for scale in [np.full((4,1),0.4), *random.uniform(0.24,0.72,(36,4,1))]:
        core = center + scale*(chart-center)
        panels = [np.array([chart[i],chart[(i+1)%4],core[(i+1)%4],core[i]])
                  for i in range(4)] + [core]
        result = [compact_layout(transform(p), width(p)) for p in panels]
        if all(p is not None for p in result):
            return result
    raise ValueError(f"Degenerate outline at {chart.tolist()}")


def width_field(skin, anchor_a, anchor_b, layer, support):
    aft = np.asarray(anchor_a)
    fore = np.asarray(anchor_b)

    def evaluate(q):
        y, z = q.T
        probe = q.copy()
        probe[np.isclose(y, LOWER_LIP, atol=1e-8, rtol=0), 0] += 1e-7
        if layer == "upper":
            inner = (np.isclose(y, TOP_LIP, atol=1e-8, rtol=0) & (z <= 89.1 + 1e-7))
            probe[inner, 0] += 1e-7
        x = ray_x_batch(skin, probe)
        if not np.isfinite(x).all():
            raise ValueError(f"Uncovered source plate {q.tolist()}")
        # The red bulkheads are positional constraints. Carry their width
        # into the adjoining panel and taper the correction out inboard.
        for guide, ratio in ((aft,np.clip((36.63-z)/(36.63-LOW_Z),0,1)),
                             (fore,np.clip((z-105.465)/(FORE_Z-105.465),0,1))):
            take = ratio > 0
            if not take.any():
                continue
            requested_y = y[take]
            if layer == "lower":
                at_red = np.c_[requested_y,np.full(take.sum(),guide[0,2])]
                requested_y = floor_transform(at_red)[:,0]
            target = np.interp(requested_y, guide[:,1], guide[:,0])
            yz = probe[take].copy()
            yz[:,1] = guide[0,2]
            ref = ray_x_batch(skin,yz)
            x[take] += ratio[take]*(target-ref)
        if layer == "lower":
            take = (y<4.28) & (z>=100.8645)
            for i in np.flatnonzero(take):
                values = [np.interp(z[i],edge[:,2],edge[:,0]) for edge in support
                          if edge[0,2]-0.0001<=z[i]<=edge[1,2]+0.0001]
                if not values:
                    continue
                lower_x = ray_x_batch(skin,np.array([[LOWER_LIP+1e-7,z[i]]]))[0]
                reduction = max(0.0,lower_x-np.mean(values))
                x[i] -= reduction*(4.28-y[i])/(4.28-LOWER_LIP)
        return x

    return evaluate


def floor_transform(q):
    q = q.copy()
    y, z = q.T
    behind = np.clip((36.63-z)/(36.63-LOW_Z),0,1)
    ahead = np.interp(z,[97.8,100.8645,FORE_Z],[0,0.00175,0.002])
    fall = np.clip((4.28-y)/(4.28-LOWER_LIP),0,1)
    q[:,0] -= (0.00175*behind + ahead)*fall
    return q


def foreground_transition(panels, fore):
    pos = np.concatenate([v[(v[:,0]>0)&np.isclose(v[:,2],FORE_TRANSITION,rtol=0,atol=1e-7)]
                          for _,v,_ in panels])
    pos = np.unique(pos.round(7),axis=0)
    pos = pos[pos[:,1].argsort()]
    keep = np.r_[True,np.diff(pos[:,1])>1e-6]
    pos = pos[keep]
    y_in = np.array([pos[0,1], 4.28, np.interp(FORE_TRANSITION,SIDE_KNOTS,SIDE_EDGE), 6.63, pos[-1,1]])
    y_out = np.array([row[1] for row in fore])
    rows = sorted(set(y_in) | {p[1] for p in pos if min(abs(p[1]-y_in)) > 0.035})
    # Keep actual changes of slope but omit a control point on a straight
    # edge if the coarser line already seats to it at 1 mm.
    i = 1
    while i < len(rows)-1:
        a,b,c = rows[i-1:i+2]
        observed = np.interp(pos[:,1], [a,c], np.interp([a,c],pos[:,1],pos[:,0]))
        errors = abs(observed[(pos[:,1]>=a)&(pos[:,1]<=c)] - pos[(pos[:,1]>=a)&(pos[:,1]<=c),0])
        if b not in y_in and len(errors) and errors.max() <= 0.0008:
            rows.pop(i)
        else:
            i += 1
    rows = np.asarray(rows)
    xf = np.interp(rows,pos[:,1],pos[:,0])
    yf = np.interp(rows,y_in,y_out)
    wanted = np.array(fore)
    xt = np.interp(yf,wanted[:,1],wanted[:,0])
    built = []
    for i in range(len(rows)-1):
        points = [(xt[i],yf[i],FORE_Z),(xt[i+1],yf[i+1],FORE_Z),
                  (xf[i+1],rows[i+1],FORE_TRANSITION),(xf[i],rows[i],FORE_TRANSITION)]
        arm = "upper" if rows[i]>=y_in[2]-1e-8 else "lower"
        built.append((arm,np.asarray(full_width(*[np.array(p) for p in points])),
                      ((rows[i]+rows[i+1])/2,(FORE_TRANSITION+FORE_Z)/2)))
    print("broad red-end transition",len(built),"plates")
    return built


def build_field(skin, red):
    aft = boundary_from(red[1227], LOW_Z)
    fore = boundary_from(red[1417], FORE_Z)
    for iid in (1418, 1419, 1420):
        fore.extend(boundary_from(red[iid], FORE_Z)[1:])
    upper_aft = [*boundary_from(red[270039], HIGH_Z), boundary_from(red[270040], HIGH_Z)[-1]]
    support = []
    for _, _, vertices in profiles(red):
        if not np.isclose(vertices[:,1].max(),FLOOR,atol=1e-7,rtol=0):
            continue
        edge = vertices[np.isclose(vertices[:,1],FLOOR,atol=1e-7,rtol=0)]
        if edge.shape==(2,3) and edge[:,2].max()>=100.8645:
            support.append(edge[edge[:,2].argsort()])
    rings = plate_cells(skin)
    panels = []
    for polygon, ring in zip(rings, even_rings(rings)):
        y, z = get_coordinates(Polygon(polygon).representative_point())[0]
        layer = "upper" if z>HIGH_Z and y>np.interp(z,SIDE_KNOTS,SIDE_EDGE) else "lower"
        maker = width_field(skin, aft if layer=="lower" else upper_aft, fore, layer,support)
        world = cut_quads(ring, maker, floor_transform if layer=="lower" else lambda u:u)
        panels.extend((layer, verts, (y,z)) for verts in world)
    panels.extend(foreground_transition(panels,fore))
    print("source cells",len(rings),"plates",len(panels),Counter(p[0] for p in panels))
    return panels
