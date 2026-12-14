import numpy as np
from shapely import Polygon, union_all

from native_geometry import make_vertex_hull, volume, F


PAINT_TOP = .00032
PAINT_BOTTOM = -.00052


def side_surface(triangles, side):
    projected = triangles[:, :, [2, 1]]
    edge = projected[:, 1:] - projected[:, :1]
    det = edge[:, 0, 0] * edge[:, 1, 1] - edge[:, 0, 1] * edge[:, 1, 0]
    indices = abs(det) > 1e-10
    edge, projected, det = edge[indices], projected[indices], det[indices]
    x = triangles[indices, :, 0] * side
    bound = 8e-6 * np.max(np.linalg.norm(np.roll(projected, 1, 1) - projected, axis=2), axis=1) / abs(det)

    def evaluate(y, z):
        offset = [z, y] - projected[:, 0]
        u = (offset[:, 0] * edge[:, 1, 1] - offset[:, 1] * edge[:, 1, 0]) / det
        v = (edge[:, 0, 0] * offset[:, 1] - edge[:, 0, 1] * offset[:, 0]) / det
        valid = (u >= -bound) & (v >= -bound) & (u + v <= 1 + bound)
        assert np.any(valid), (side, y, z)
        return np.max((x[:, 0] + u * (x[:, 1] - x[:, 0]) + v * (x[:, 2] - x[:, 0]))[valid])

    return evaluate


def polygons(geometry):
    if geometry.is_empty:
        return
    if geometry.geom_type == 'Polygon':
        yield geometry
    elif hasattr(geometry, 'geoms'):
        for child in geometry.geoms:
            yield from polygons(child)


def positive_halfplane(bounds, coeff):
    z0, y0, z1, y1 = bounds
    corners = [np.array([z0, y0]), np.array([z1, y0]), np.array([z1, y1]), np.array([z0, y1])]
    clipped = []
    for a, b in zip(corners, corners[1:] + corners[:1]):
        va = a @ coeff[:2] + coeff[2]
        vb = b @ coeff[:2] + coeff[2]
        if va >= 0:
            clipped.append(a)
        if (va >= 0) != (vb >= 0):
            clipped.append(a + (b - a) * (va / (va - vb)))
    return Polygon(clipped) if len(clipped) >= 3 else Polygon()


def outer_panels(body, side, outline, origin):
    candidates = []
    for triangle in body:
        p = triangle[:, [2, 1]] - origin
        footprint = Polygon(p)
        if footprint.area < 1e-10:
            continue
        region = outline.intersection(footprint)
        if region.area < 1e-10:
            continue
        plane = np.linalg.solve(np.column_stack((p, np.ones(3))), side * triangle[:, 0])
        candidates.append((region, plane))
    for i, (region, plane) in enumerate(candidates):
        for j, (other, cover) in enumerate(candidates):
            if j == i or not region.intersects(other):
                continue
            overlap = region.intersection(other)
            if overlap.area < 1e-11:
                continue
            diff = cover - plane
            if np.max(abs(diff)) < 1e-8:
                if j < i:
                    region = region.difference(other)
                continue
            region = region.difference(other.intersection(positive_halfplane(overlap.bounds, diff)))
        for patch in polygons(region):
            if patch.area > 1e-10:
                yield patch, plane


def slabs(region):
    rings = [np.asarray(r.coords) for r in (region.exterior, *region.interiors)]
    cuts = np.unique(np.round(np.concatenate(rings)[:, 0], 7))
    edges = np.concatenate([np.stack((r[:-1], r[1:]), axis=1) for r in rings])
    for low, high in zip(cuts[:-1], cuts[1:]):
        if high - low < .000015:
            continue
        middle = (low + high) / 2
        hits = edges[(edges[:, :, 0].min(1) < middle) & (edges[:, :, 0].max(1) > middle)]
        delta = hits[:, 1] - hits[:, 0]
        slopes = delta[:, 1] / delta[:, 0]
        values = hits[:, 0, 1] + (middle - hits[:, 0, 0]) * slopes
        order = np.argsort(values)
        assert len(order) % 2 == 0
        for i, j in zip(order[::2], order[1::2]):
            heights = values[[i, j]][None, :] + (np.array([low, high]) - middle)[:, None] * slopes[[i, j]]
            if (high - low) * np.mean(heights[:, 1] - heights[:, 0]) < 2.0e-7:
                continue
            ends = heights.mean(1)
            span = np.maximum(np.diff(heights, axis=1).ravel(), .000022)
            yield np.array([low, high]), ends[:, None] + span[:, None] * [-.5, .5]


def make_paint(glyph, matrix, scale, position, body, side, identifiers, color):
    flat = glyph[np.max(abs(glyph[:, :, 2]), axis=1) < .00003].copy()
    flat[:, :, 2] = 0
    world = (flat * scale) @ matrix.T + position
    origin = position[[2, 1]]
    projected = np.round(world[:, :, [2, 1]] - origin, 7)
    outline = union_all([Polygon(t) for t in projected], grid_size=1e-7)
    patches = list(outer_panels(body, side, outline, origin))
    covered = union_all([p for p, _ in patches], grid_size=1e-7)
    assert outline.difference(covered).area < outline.area * .0005, (side, position, outline.difference(covered).area)
    items, areas = [], []
    for patch, plane in patches:
        for z, y in slabs(patch):
            points = []
            for station in (1, 0):
                for yy in y[station, ::-1]:
                    xx = np.dot(plane, [z[station], yy, 1])
                    for x in sorted((side * (xx + PAINT_BOTTOM), side * (xx + PAINT_TOP)), reverse=True):
                        points.append([x, yy + origin[1], z[station] + origin[0]])
            if volume(points, F) <= 1e-10:
                continue
            part = make_vertex_hull(next(identifiers), points, color, armor=5, physics=False, decimals=7)
            part.set('ignorePhysics', 'true')
            items.append(part)
            areas.append(np.diff(z)[0] * np.mean(np.diff(y, axis=1)))
    assert items and abs(sum(areas) / outline.area - 1) < .006, (position, sum(areas), outline.area)
    return items
