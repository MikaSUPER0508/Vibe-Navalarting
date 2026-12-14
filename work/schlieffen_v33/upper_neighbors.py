from collections import defaultdict

import numpy as np
from shapely import LineString, Polygon, box, constrained_delaunay_triangles, orient_polygons, polygonize, union_all

from build_forward_collars import full_width
from check_inputs import ng
from fit_sections import ray_x_batch

UPPER_IDS = (270041, 270043, 270045, 270047)
SEAM_Y = 5.5


def chart_faces(boundary, guides):
    """Partition a contact outline into quads while retaining its exact border."""
    outline = Polygon(boundary)
    assert outline.is_valid and len(boundary) % 2 == 0
    lines = union_all([outline.boundary, *guides], grid_size=1e-8)
    cells = list(polygonize(list(lines.geoms)).geoms)
    triangles = [np.asarray(t.exterior.coords)[:-1] for cell in cells
                 for t in orient_polygons(constrained_delaunay_triangles(cell).geoms, exterior_cw=True)]
    edge_faces = defaultdict(list)
    triangle_edges = []
    for i, triangle in enumerate(triangles):
        edges = [tuple(sorted((tuple(a), tuple(b)))) for a, b in zip(triangle, np.roll(triangle, -1, axis=0))]
        triangle_edges.append(edges)
        for edge in edges:
            edge_faces[edge].append(i)
    neighbours = [[] for _ in triangles]
    for edge, indices in edge_faces.items():
        if len(indices) == 2:
            a, b = indices
            neighbours[a].append((b, edge))
            neighbours[b].append((a, edge))
    selected = set()
    visited = set()

    def choose(i, connecting):
        visited.add(i)
        for j, edge in neighbours[i]:
            if j not in visited:
                choose(j, edge)
        even = sum(edge in selected for edge in triangle_edges[i]) % 2 == 0
        if even:
            if connecting is None:
                actual = {p for edge, used in edge_faces.items() if len(used) == 1 for p in edge}
                expect = {tuple(np.round(p, 8)) for p in boundary}
                raise ValueError(f"Unpaired boundary nodes {sorted(actual-expect)}")
            selected.add(connecting)

    choose(0, None)
    assert len(visited) == len(triangles)
    for triangle, edges in zip(triangles, triangle_edges):
        points = (triangle + np.roll(triangle, -1, axis=0)) / 2
        split = [i for i, e in enumerate(edges) if e in selected]
        if len(split) == 1:
            yield np.insert(triangle, split[0] + 1, points[split[0]], axis=0)
        else:
            assert len(split) == 3
            center = triangle.mean(axis=0)
            yield from [np.array([triangle[i], points[i], center, points[i-1]]) for i in range(3)]


def layout(quadrilateral, width):
    winners = []
    points = np.c_[width(quadrilateral), quadrilateral]
    for i in range(4):
        ordered = np.roll(points, -i, axis=0)
        if ordered[1, 1] <= ordered[0, 1] or ordered[:2, 2].mean() <= ordered[2:, 2].mean():
            continue
        vertices = np.asarray(full_width(*ordered))
        side = vertices[ng.F[[4, 5]]]
        signed = np.cross(side[:, 1] - side[:, 0], side[:, 2] - side[:, 0])[:, 0]
        if signed.min() > 1e-11 and ng.volume(vertices, ng.F) > 1e-10:
            winners.append((float(signed.min()), vertices))
    return max(winners, key=lambda item: item[0])[1] if winners else None


def arrange(quad, width):
    direct = layout(quad, width)
    if direct is not None:
        return [direct]
    # A midpoint carried over from the adjacent triangle can make one side
    # of a quadrilateral collinear. The inset changes only its interior.
    centroid = np.asarray(Polygon(quad).centroid.coords)[0]
    generator = np.random.default_rng(27)
    for _ in range(90):
        ratio = generator.uniform(0.22, 0.8, size=(4, 1))
        interior = centroid + ratio * (quad - centroid)
        inner_pieces = [np.array([quad[i], quad[(i+1)%4], interior[(i+1)%4], interior[i]])
                        for i in range(4)] + [interior]
        test = [layout(q, width) for q in inner_pieces]
        if all(vertices is not None for vertices in test):
            return test
    raise ValueError(f"Unable to build a forward-facing contact cell {quad.tolist()}")


def collar_parts(part, seam, split_aft, split_fore, skin):
    corners, sides = ng.mesh(part)
    upper = sorted(corners[(corners[:, 0] > 0) & (corners[:, 1] > SEAM_Y + 0.3)],
                   key=lambda point: point[2])
    old_exterior = corners[sides[[6, 7]]]
    if old_exterior[:, :, 0].mean() < 0:
        old_exterior = corners[sides[[4, 5]]]
    assert old_exterior[:, :, 0].min() > 0
    y_far = upper[0][1]
    z = seam[:, 2]
    x = seam[:, 0]
    original_low = ray_x_batch(old_exterior, np.c_[np.full(len(z), SEAM_Y), z])
    eps = 0.0005
    old_slope = (ray_x_batch(old_exterior, np.c_[np.full(len(z), SEAM_Y+eps), z]) - original_low) / eps
    source_slope = (ray_x_batch(skin, np.c_[np.full(len(z), SEAM_Y+eps), z]) -
                    ray_x_batch(skin, np.c_[np.full(len(z), SEAM_Y), z])) / eps
    correction = x - original_low
    slope_change = source_slope - old_slope
    slope_change[[0, -1]] = 0
    extra_z = [value for value in (z[0] + 0.5, z[-1] - 0.5)
               if min(abs(value-z)) > 1e-6 and z[0] < value < z[-1]]
    guide_z = np.unique(np.r_[z, extra_z])

    def height(at_z):
        return np.minimum(0.30, np.maximum(0, 0.60 * np.minimum(at_z-z[0], z[-1]-at_z)))

    def width(q):
        y, at_z = q.T
        baseline = ray_x_batch(old_exterior, q)
        rise = height(at_z)
        t = np.divide(y-SEAM_Y, rise, out=np.ones(len(q)), where=rise>1e-9).clip(0, 1)
        step = (1-t)**2*(1+2*t)
        tangent = t*(1-t)**2 * rise
        result = baseline + step*np.interp(at_z, z, correction) + tangent*np.interp(at_z, z, slope_change)
        close = (t <= 0.025 + 1e-8) & (rise > 1e-8)
        if close.any():
            at_below = np.c_[np.full(close.sum(), SEAM_Y), at_z[close]]
            actual_at_border = np.interp(at_z[close], z, x)
            offset = actual_at_border - ray_x_batch(skin, at_below)
            result[close] = ray_x_batch(skin, q[close]) + offset
        at_lower = abs(y-SEAM_Y) < 1e-9
        result[at_lower] = np.interp(at_z[at_lower], z, x)
        return result

    outline = list(seam[:, 1:])
    if split_fore:
        outline.append([(SEAM_Y+y_far)*0.5, z[-1]])
    outline.extend([p[1:] for p in upper[::-1]])
    if split_aft:
        outline.append([(SEAM_Y+y_far)*0.5, z[0]])
    shared = [p[1:] for p in old_exterior[0]
              if np.min(np.linalg.norm(p-old_exterior[1], axis=1)) < 1e-8]
    assert len(shared) == 2
    guides = [LineString(shared)]
    for fraction in (0.025, 0.33, 1.0):
        guides.append(LineString(np.c_[SEAM_Y + fraction*height(guide_z), guide_z]))
    for at in z[1:-1]:
        guides.append(LineString([(SEAM_Y, at), (SEAM_Y + height(at), at)]))
    if int(part.get("instanceId")) == 270041:
        near = Polygon([*seam[:, 1:],
                        *np.c_[SEAM_Y+0.025*height(guide_z), guide_z][-2:0:-1]])
        near = near.intersection(box(SEAM_Y, 89.1, SEAM_Y+0.015, z[-1]))
        for a, b in zip(skin.reshape(-1, 3), np.roll(skin, -1, axis=1).reshape(-1, 3)):
            clipped = LineString([a[1:], b[1:]]).intersection(near)
            if clipped.length > 1e-7:
                guides.append(clipped)
    new = []
    for q in chart_faces(outline, guides):
        for vertices in arrange(q, width):
            new.append(ng.make_vertex_hull(1, vertices, color=part.find("color").get("hex"),
                                           gloss=float(part.find("color").get("gloss")),
                                           armor=float(part.find("armor").get("value")), decimals=9))
    return new


def close_upper_contacts(parts, rim, skin):
    result = {}
    split_aft = False
    for iid in UPPER_IDS:
        vertices, _ = ng.mesh(parts[iid])
        z0, z1 = vertices[:, 2].min(), vertices[:, 2].max()
        sample = rim[(rim[:, 2] >= z0-1e-8) & (rim[:, 2] <= z1+1e-8)]
        assert len(sample) >= 2
        assert np.allclose(sample[[0, -1], 2], [z0, z1], atol=1e-8, rtol=0)
        split_fore = (len(sample) + int(split_aft) + 2) % 2 != 0
        new = collar_parts(parts[iid], sample, split_aft, split_fore, skin)
        result[iid] = new
        print(f"#{iid} upper contact {len(sample)} nodes -> {len(new)} native pieces;"
              f" sides subdivided {int(split_aft)}/{int(split_fore)}")
        split_aft = split_fore
    assert not split_aft, "The protected fore-side face must retain its original border"
    return result
