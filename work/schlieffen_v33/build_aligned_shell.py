import csv
import xml.etree.ElementTree as ET

import numpy as np
from shapely import (
    LineString, Polygon, box, constrained_delaunay_triangles, get_coordinates,
    orient_polygons, polygonize, set_precision, union_all,
)

from build_forward_collars import full_width
from check_inputs import STAGE, load_reference, ng
from fit_sections import LOWER_LIP, TOP_LIP, ray_x_batch, source_surfaces
from survey_source import STATIONS

SOFT_RADIUS = 0.022
GEOM_GRID = 1e-8


def shell_pieces(triangles, domain):
    pieces = []
    for triangle in triangles:
        projected = Polygon(triangle[:, 1:])
        if projected.area < 1e-11:
            continue
        part = projected.intersection(domain)
        if part.area < 1e-11:
            continue
        q = get_coordinates(part.representative_point())
        own = ray_x_batch(triangle[None, :, :], q)[0]
        outer = ray_x_batch(triangles, q)[0]
        if abs(own - outer) < 1e-5:
            pieces.append((triangle, part))
    return pieces


def guides(pieces, domain):
    bars = [domain.boundary]
    seams = {}
    for triangle, piece in pieces:
        bars.append(piece.boundary)
        a, b, c = triangle
        normal = np.cross(b - a, c - a)
        normal *= np.sign(normal[0]) / np.linalg.norm(normal)
        for a, b in zip(triangle, np.roll(triangle, -1, axis=0)):
            a, b = sorted((tuple(a), tuple(b)))
            key = a, b
            if key not in seams:
                seams[key] = normal
                continue
            # Add cuts on both sides of the stronger lower-surface facet joins.
            angle = np.degrees(np.arccos(np.clip(np.dot(normal, seams[key]), -1, 1)))
            if angle < 4.3:
                continue
            a, b = np.asarray([a, b])
            if abs(a[2] - b[2]) < 1e-6:
                continue
            if not (min(a[1], b[1]) < TOP_LIP - 1e-7 and max(a[1], b[1]) > LOWER_LIP + 1e-7):
                continue
            for offset in (-SOFT_RADIUS, SOFT_RADIUS):
                shift = np.array([offset, 0.0])
                edge = LineString([a[1:] + shift, b[1:] + shift]).intersection(domain)
                if not edge.is_empty:
                    bars.append(edge)
    for z in STATIONS[1:-1]:
        bars.append(LineString([(LOWER_LIP, z), (TOP_LIP, z)]))
    for y in np.linspace(LOWER_LIP, TOP_LIP, 9)[1:-1]:
        bars.append(LineString([(y, STATIONS[0]), (y, STATIONS[-1])]))
    return bars


def quadrangulate(bars):
    merged = union_all(bars, grid_size=GEOM_GRID)
    cells = list(polygonize(list(merged.geoms)).geoms)
    quads = []
    simplices = [triangle for cell in cells for triangle in constrained_delaunay_triangles(cell).geoms]
    for cell in orient_polygons(simplices, exterior_cw=True):
        ring = np.asarray(cell.exterior.coords)[:-1]
        mid = np.round((ring + np.roll(ring, -1, axis=0)) / 2, 10)
        for i, (a, b) in enumerate(zip(ring, np.roll(ring, -1, axis=0))):
            for z, level in ((STATIONS[0], 5.39), (STATIONS[-1], 4.28)):
                if abs(a[1] - z) < 1e-8 and abs(b[1] - z) < 1e-8 and min(a[0], b[0]) < level < max(a[0], b[0]):
                    mid[i, 0] = level
        center = get_coordinates(cell.centroid)[0].round(10)
        local = [np.array([ring[i], mid[i], center, mid[i - 1]]) for i in range(len(ring))]
        if not all(has_forward_face(q, allow_tilt=True) for q in local):
            center_options = [(i, j, 12 - i - j) for i in range(1, 11) for j in range(1, 12-i)]
            for weights in sorted(center_options, key=lambda w: sum((k-4)**2 for k in w)):
                center = (np.array(weights) @ ring / 12).round(10)
                local = [np.array([ring[i], mid[i], center, mid[i - 1]]) for i in range(len(ring))]
                if all(has_forward_face(q, allow_tilt=True) for q in local):
                    break
        quads.extend(q for q in local if Polygon(q).area > 1e-11)
    return np.array(quads)


def has_forward_face(quad, allow_tilt=False):
    y, z = quad.T
    front = z + np.roll(z, -1)
    dif = np.roll(y, -1) - y
    directed = dif > 1e-10
    if allow_tilt:
        directed |= ((abs(dif) < 1e-10) & (y > LOWER_LIP + 1e-8) & (y < TOP_LIP - 1e-8))
    return (directed & (front > np.roll(front, 2) + 1e-10)).any()


def orient_guide_vertices(quads):
    dependencies = []
    for quad in quads:
        if has_forward_face(quad):
            continue
        y, z = quad.T
        front = z + np.roll(z, -1)
        candidates = np.flatnonzero((abs(np.roll(y, -1) - y) < 1e-10) &
                                    (y > LOWER_LIP + 1e-8) & (y < TOP_LIP - 1e-8) &
                                    (front > np.roll(front, 2) + 1e-10))
        if not len(candidates):
            raise ValueError(f"Unresolvable fore-face orientation at {quad.tolist()}")
        i = int(candidates[0])
        dependencies.append((tuple(quad[i]), tuple(quad[(i + 1) % 4])))
    rank = {node: 0 for edge in dependencies for node in edge}
    for _ in range(len(rank) + 1):
        changed = False
        for a, b in dependencies:
            if rank[b] <= rank[a]:
                rank[b] = rank[a] + 1
                changed = True
        if not changed:
            break
    if changed:
        raise ValueError("Forward face tilt requirements form a cycle")
    adjusted = quads.copy()
    for quad in adjusted:
        for node in quad:
            node[0] += rank.get(tuple(node), 0) * 0.000004
    print("forward face guide adjustment", max(rank.values(), default=0) * 0.004, "mm")
    return adjusted


def fair_widths(triangles, yz):
    contour = np.zeros(len(yz))
    x_base = contour.copy()
    bounds = triangles[:, :, 2].min(axis=1), triangles[:, :, 2].max(axis=1)
    for z in np.unique(yz[:, 1]):
        indices = np.flatnonzero(yz[:, 1] == z)
        sample_y = yz[indices, 0]
        faces = triangles[(bounds[0] <= z + 1e-8) & (bounds[1] >= z - 1e-8)]
        a = faces.reshape(-1, 3)
        b = np.roll(faces, -1, axis=1).reshape(-1, 3)
        crosses = (np.abs(a[:, 2] - b[:, 2]) > 1e-9)
        crosses &= (z >= np.minimum(a[:, 2], b[:, 2])) & (z <= np.maximum(a[:, 2], b[:, 2]))
        a, b = a[crosses], b[crosses]
        y_breaks = a[:, 1] + (b[:, 1] - a[:, 1]) * (z - a[:, 2]) / (b[:, 2] - a[:, 2])
        internal = y_breaks[(y_breaks > LOWER_LIP + 1e-7) & (y_breaks < TOP_LIP - 1e-7)]
        y = np.unique(np.r_[LOWER_LIP, internal.round(10), TOP_LIP])
        q = np.c_[y, np.full(len(y), z)]
        q[0, 0] += 1e-7
        x = ray_x_batch(faces, q)
        left, right = LOWER_LIP, TOP_LIP
        if not np.isfinite(x).all():
            raise ValueError(f"Missing integration data at {z}")
        # An exact box integral of the reflected piecewise-linear OBJ
        # section is a C1 piecewise-quadratic transverse spline.
        y = np.r_[2 * left - y[1:][::-1], y, 2 * right - y[:-1][::-1]]
        x = np.r_[2 * x[0] - x[1:][::-1], x, 2 * x[-1] - x[:-1][::-1]]
        integral = np.r_[0, np.cumsum(np.diff(y) * (x[:-1] + x[1:]) / 2)]

        def antiderivative(t):
            j = np.clip(np.searchsorted(y, t) - 1, 0, len(y) - 2)
            gap = t - y[j]
            return integral[j] + x[j] * gap + ((x[j+1] - x[j]) / (y[j+1] - y[j])) * gap**2 / 2

        values = (antiderivative(sample_y + SOFT_RADIUS) - antiderivative(sample_y - SOFT_RADIUS)) / (2 * SOFT_RADIUS)
        raw = np.interp(sample_y, y, x)
        # The terminal slope on the forward panels already changes by less
        # than the soft-face limit. Taper the correction into that profile.
        gain = np.clip((88.0 - z) / 3.0, 0.0, 1.0)
        values = raw + gain * (values - raw)
        pinned = np.isclose(sample_y, LOWER_LIP, atol=1e-9, rtol=0) | np.isclose(sample_y, TOP_LIP, atol=1e-9, rtol=0)
        values[pinned] = raw[pinned]
        contour[indices], x_base[indices] = values, raw
    print(f"aligned node spline deviation {np.max(abs(contour - x_base))*1000:.6f} mm")
    return np.c_[contour, yz]


def native_layout(quad):
    layouts = []
    for k in sorted(range(4), key=lambda j: abs(quad[j, 2] - quad[(j + 1) % 4, 2])):
        order = np.roll(quad, -k, axis=0)
        if order[1, 1] <= order[0, 1] or order[:2, 2].mean() <= order[2:, 2].mean():
            continue
        candidate = np.array(full_width(*order))
        if ng.volume(candidate, ng.F) > 1e-10:
            side = candidate[ng.F[[4, 5]]]
            normals = np.cross(side[:, 1] - side[:, 0], side[:, 2] - side[:, 0])
            projected = abs(normals[:, 0])
            layouts.append((float(projected.min()), candidate, order))
    if layouts:
        _, candidate, order = max(layouts, key=lambda entry: entry[0])
        return candidate, order
    raise ValueError(f"No forward 701 layout for: {quad.tolist()}")


def build(triangles, planar):
    uv, inv = np.unique(planar.reshape(-1, 2), axis=0, return_inverse=True)
    v = fair_widths(triangles, uv)[inv].reshape(-1, 4, 3)
    root = ET.Element("root")
    ship = ET.SubElement(root, "ship", description="V33 aligned soft surface work copy")
    charts = []
    for iid, quad in enumerate(v, 1):
        corners, order = native_layout(quad)
        ship.append(ng.make_vertex_hull(iid, corners, color="6B777B", armor=16, decimals=9))
        charts.append(order[:, 1:])
    out = STAGE / "aligned_soft_shell_working.na"
    ET.ElementTree(root).write(out, encoding="utf-8")
    return out, charts


def verify(path, charts, triangles):
    uv = np.linspace(0, 1, 9)
    u, v = [q.ravel()[:, None] for q in np.meshgrid(uv, uv)]
    bary = np.c_[(1 - u) * (1 - v), u * (1 - v), u * v, (1 - u) * v]
    edges = {}
    max_angle, max_gap = 0.0, 0.0
    errors = []
    for part, nominal in zip(ET.parse(path).findall("./ship/part"), charts):
        vertices, faces = ng.mesh(part)
        front = vertices[faces[:2]]
        assert (np.cross(front[:, 1] - front[:, 0], front[:, 2] - front[:, 0])[:, 2] > 0).all()
        assert ng.volume(vertices, faces) > 0
        assert vertices[:4, 2].mean() > vertices[4:, 2].mean()
        native = vertices[faces[[4, 5]]]
        quad = vertices[[1, 3, 7, 5], 1:]
        q_native = bary @ quad
        x_native = ray_x_batch(native, q_native)
        q = q_native.copy()
        q[np.isclose(q[:, 0], LOWER_LIP, rtol=0, atol=1e-9), 0] += 1e-7
        x_ref = ray_x_batch(triangles, q)
        if not np.isfinite(x_native).all() or not np.isfinite(x_ref).all():
            raise ValueError(f"Missing validation ray in part {part.get('instanceId')}, "
                             f"native={np.count_nonzero(~np.isfinite(x_native))}, "
                             f"source={np.count_nonzero(~np.isfinite(x_ref))}")
        errors.append((float(np.max(np.abs(x_native - x_ref))) * 1000, part.get("instanceId"), quad))
        chart_lookup = {i: tuple(coord) for i, coord in zip([1, 3, 7, 5], nominal)}
        for face, tri in zip(faces[[4, 5]], native):
            a, b, c = tri
            normal = np.cross(b - a, c - a)
            normal /= np.linalg.norm(normal)
            for i, j in zip(face, np.roll(face, -1)):
                a, b = sorted((i, j), key=lambda index: chart_lookup[index])
                tag = chart_lookup[a], chart_lookup[b]
                a, b = vertices[a], vertices[b]
                if tag in edges:
                    s, t, n = edges.pop(tag)
                    angle = np.degrees(np.arccos(np.clip(np.dot(n, normal), -1, 1)))
                    if angle > max_angle:
                        max_angle, where = angle, tag
                    max_gap = max(max_gap, np.linalg.norm(a - s), np.linalg.norm(b - t))
                else:
                    edges[tag] = a, b, normal
    with (STAGE / "aligned_soft_shell_readback.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["part", "max_lateral_obj_error_mm"])
        writer.writerows((iid, f"{error:.6f}") for error, iid, _ in errors)
    worst = max(errors, key=lambda e: e[0])
    print(f"aligned readback: {len(charts)} pieces, error {worst[0]:.6f} mm,"
          f" soft angle {max_angle:.6f} deg, matching edge gap {max_gap*1000:.6f} mm")
    print("worst deviation chart", worst[1], worst[2].tolist())
    print("worst angle edge", where)
    on_boundary = [tag for tag in edges if any(
        abs(tag[0][axis] - limit) < 1e-7 and abs(tag[1][axis] - limit) < 1e-7
        for axis, limits in ((0, [LOWER_LIP, TOP_LIP]), (1, [STATIONS[0], STATIONS[-1]]))
        for limit in limits)]
    print("unmatched interior edges", len(edges) - len(on_boundary))


if __name__ == "__main__":
    surface = source_surfaces(load_reference())[1]
    domain = set_precision(box(LOWER_LIP, STATIONS[0], TOP_LIP, STATIONS[-1]), GEOM_GRID)
    cells = shell_pieces(surface, domain)
    quad = quadrangulate(guides(cells, domain))
    print(f"{len(cells)} source facets, {len(quad)} native panels")
    quad = orient_guide_vertices(quad)
    path, charts = build(surface, quad)
    verify(path, charts, surface)
