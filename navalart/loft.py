"""从 OBJ 到 NavalArt 原生构件的放样封装。

当前版本：
* 读取 OBJ（``v`` / ``f``，支持三角面与多边形扇形三角化；忽略 vt/vn）。
* 沿 Z 轴切站，每站求相交点的 x 半宽与 y 范围，并分别取顶部/底部的半宽
  （梯形截面，较矩形包围盒更接近真实船型）。
* 切站方式：``uniform`` 均匀取站；``adaptive`` 按截面偏差自动细分（特征线拟合）。
* 相邻截面生成 701 件（项目约定：AB 在上、CD 在下；前向面在前）。
* 可选生成一个 1669 自由船体（``advancedHullDesign`` payload）。

边界与声明：
* 仍是**包围盒/梯形近似**：不是高精度曲面拟合。复杂船型可在案例目录里做特征线
  拟合后再调用本模块的构造原语。
* 1669 生成器按「世界 = modelPosition × axisScale」的实测约定构造 payload，
  **只做过离线结构审计，未在游戏内加载验证**；正式交付前必须在游戏内复核。
"""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

from . import _kit

DEFAULT_STATIONS = 12
DEFAULT_TOLERANCE = 0.02
#: 顶部/底部半宽的取样带：取 y 最高的 15% / 最低的 15% 的点的最大 |x|
BAND_RATIO = 0.15


def load_obj(path):
    """读取 OBJ，返回 (vertices, triangles)，顶点为 float ndarray。"""
    import numpy as np

    vertices = []
    triangles = []
    for raw in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("v "):
            parts = line.split()
            vertices.append([float(parts[1]), float(parts[2]), float(parts[3])])
        elif line.startswith("f "):
            indices = []
            for token in line.split()[1:]:
                value = int(token.split("/")[0])
                indices.append(value - 1 if value > 0 else len(vertices) + value)
            for k in range(1, len(indices) - 1):
                triangles.append([indices[0], indices[k], indices[k + 1]])
    if not vertices or not triangles:
        raise ValueError(f"OBJ 没有可用的顶点/面: {path}")
    return np.asarray(vertices, dtype=float), np.asarray(triangles, dtype=int)


def _slice_points(vertices, triangles, z):
    """返回三角面与平面 z=const 的交点数组（NumPy 向量化实现）。"""
    import numpy as np

    if len(triangles) == 0:
        return np.empty((0, 3), dtype=float)
    tri = vertices[triangles]  # (M, 3, 3)
    pa = tri.reshape(-1, 3)
    pb = tri[:, [1, 2, 0], :].reshape(-1, 3)
    da = pa[:, 2] - z
    db = pb[:, 2] - z
    chunks = []
    on_plane = da == 0.0
    if on_plane.any():
        chunks.append(pa[on_plane])
    cross = (da * db) < 0.0
    if cross.any():
        t = (da[cross] / (da[cross] - db[cross]))[:, None]
        chunks.append(pa[cross] + t * (pb[cross] - pa[cross]))
    if not chunks:
        return np.empty((0, 3), dtype=float)
    return np.vstack(chunks)


def _slice_segments(vertices, triangles, z):
    """返回三角面与平面 z=const 的交线段数组，形状 (K, 2, 2)，存 2D (x, y) 端点。"""
    import numpy as np

    if len(triangles) == 0:
        return np.empty((0, 2, 2), dtype=float)
    tri = vertices[triangles]  # (M, 3, 3)
    zs = tri[:, :, 2] - z
    z_min = zs.min(axis=1)
    z_max = zs.max(axis=1)
    active = (z_min <= 0.0) & (z_max >= 0.0) & ((z_max - z_min) > 1e-12)
    if not active.any():
        return np.empty((0, 2, 2), dtype=float)

    sub_tri = tri[active]
    sub_z = zs[active]
    segs = []
    for t_pts, dz in zip(sub_tri, sub_z):
        hits = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            da, db = float(dz[a]), float(dz[b])
            if da == 0.0:
                hits.append((float(t_pts[a, 0]), float(t_pts[a, 1])))
            elif da * db < 0.0:
                u = da / (da - db)
                px = float(t_pts[a, 0] + u * (t_pts[b, 0] - t_pts[a, 0]))
                py = float(t_pts[a, 1] + u * (t_pts[b, 1] - t_pts[a, 1]))
                hits.append((px, py))
        # 去重（当平面刚好过一个顶点时可能采到重复点）
        unique = []
        for pt in hits:
            if not any(abs(pt[0] - q[0]) < 1e-9 and abs(pt[1] - q[1]) < 1e-9 for q in unique):
                unique.append(pt)
        if len(unique) >= 2:
            segs.append([unique[0], unique[1]])
    if not segs:
        return np.empty((0, 2, 2), dtype=float)
    return np.asarray(segs, dtype=float)


def _x_span_from_segments(segments, y, epsilon=1e-9):
    """用实际截面线段与水平线 y=const 求交，返回 (x_min, x_max) 或 None（保留凹特征）。"""
    import numpy as np

    if len(segments) == 0:
        return None
    p0 = segments[:, 0, :]
    p1 = segments[:, 1, :]
    y0, y1 = p0[:, 1], p1[:, 1]
    dy = y1 - y0
    xs = []

    horiz = (np.abs(y0 - y) <= epsilon) & (np.abs(y1 - y) <= epsilon)
    if horiz.any():
        xs.append(p0[horiz, 0])
        xs.append(p1[horiz, 0])

    non_horiz = np.abs(dy) > epsilon
    cross = non_horiz & (((y0 <= y + epsilon) & (y1 >= y - epsilon)) | ((y1 <= y + epsilon) & (y0 >= y - epsilon)))
    if cross.any():
        t = np.clip((y - y0[cross]) / dy[cross], 0.0, 1.0)
        xs.append(p0[cross, 0] + t * (p1[cross, 0] - p0[cross, 0]))

    if not xs:
        return None
    all_x = np.concatenate(xs)
    return float(all_x.min()), float(all_x.max())


def _x_span_from_hull(points, y, fallback_span):
    """用截面凸包在 y 水平上求 (x_min, x_max)；shapely 不可用时回退。"""
    try:
        from shapely.geometry import LineString, MultiPoint
    except ImportError:  # pragma: no cover - requirements 已包含 shapely
        return fallback_span
    hull = MultiPoint([(float(p[0]), float(p[1])) for p in points]).convex_hull
    line = LineString([(-1e9, float(y)), (1e9, float(y))])
    inter = hull.intersection(line)
    if inter.is_empty:
        return fallback_span
    min_x, _, max_x, _ = inter.bounds
    return float(min_x), float(max_x)


def _half_width_at(points, y, fallback):
    """用截面凸包在 y 水平上的宽度求半宽；shapely 不可用时回退。"""
    min_x, max_x = _x_span_from_hull(points, y, (-fallback, fallback))
    return max(abs(min_x), abs(max_x))


def _hull_outline(points, tolerance):
    """截面凸包经 Douglas-Peucker 简化后的顶点列表（特征点）。"""
    try:
        from shapely.geometry import MultiPoint
    except ImportError:  # pragma: no cover
        return None
    hull = MultiPoint([(float(p[0]), float(p[1])) for p in points]).convex_hull
    if hull.geom_type == "Polygon":
        simplified = hull.simplify(tolerance, preserve_topology=True)
        return [[float(x), float(y)] for x, y in simplified.exterior.coords]
    return None


def section_at(vertices, triangles, z, epsilon=1e-6, layers=1, levels=None,
               asymmetric=False, concave=False):
    """在给定 z 求截面；无交点或截面退化时返回 None。

    * ``layers``：竖直分层数（每层给出顶部/底部边界，层数越多越贴近曲面）。
    * ``concave=True``：直接与网格截面线段求交，保留内倾/凹颈等凹特征（不走凸包）。
    * ``asymmetric=True``：保留真实的 ``(x_min, x_max)``，不强制左右镜像对称。
    """
    import numpy as np

    points = _slice_points(vertices, triangles, z)
    if len(points) == 0:
        return None
    grid = np.asarray(points, dtype=float)
    y_min, y_max = float(grid[:, 1].min()), float(grid[:, 1].max())
    height = y_max - y_min
    if height <= epsilon:
        return None
    x_min_all, x_max_all = float(grid[:, 0].min()), float(grid[:, 0].max())
    overall = max(abs(x_min_all), abs(x_max_all))
    span_x = x_max_all - x_min_all
    if (span_x if asymmetric else overall) <= epsilon:
        return None

    explicit_levels = levels is not None
    if levels is None:
        layers = max(1, int(layers))
        levels = np.linspace(y_max, y_min, layers + 1)
    else:
        levels = np.asarray(sorted(levels, reverse=True), dtype=float)
        layers = len(levels) - 1
        if layers < 1:
            return None

    band = height * BAND_RATIO
    top_pts = grid[grid[:, 1] >= y_max - band]
    bot_pts = grid[grid[:, 1] <= y_min + band]
    fb_top_span = (float(top_pts[:, 0].min()), float(top_pts[:, 0].max()))
    fb_bot_span = (float(bot_pts[:, 0].min()), float(bot_pts[:, 0].max()))
    overall_span = (x_min_all, x_max_all) if asymmetric else (-overall, overall)

    if not explicit_levels and layers == 1 and not concave:
        raw_spans = [fb_top_span, fb_bot_span]
    else:
        segments = _slice_segments(vertices, triangles, z) if concave else None
        raw_spans = []
        for level in levels:
            span = None
            if concave:
                span = _x_span_from_segments(segments, float(level))
            if span is None:
                span = _x_span_from_hull(grid, float(level), overall_span)
            raw_spans.append(span)

    floor = max(epsilon * 1e3, (span_x * 0.005 if asymmetric else overall * 0.01))
    spans = []
    for lo, hi in raw_spans:
        if asymmetric:
            if hi - lo < floor * 2:
                mid = (lo + hi) * 0.5
                lo, hi = mid - floor, mid + floor
            spans.append((float(lo), float(hi)))
        else:
            hw = max(abs(lo), abs(hi))
            if explicit_levels or layers > 1 or concave:
                hw = max(hw, floor)
            spans.append((-float(hw), float(hw)))

    widths = [max(abs(lo), abs(hi)) for lo, hi in spans]
    if max(hi - lo for lo, hi in spans) <= epsilon:
        return None
    bands = [
        {
            "y_top": float(levels[i]),
            "y_bottom": float(levels[i + 1]),
            "top_half_width": float(widths[i]),
            "bottom_half_width": float(widths[i + 1]),
            "top_x_min": float(spans[i][0]),
            "top_x_max": float(spans[i][1]),
            "bottom_x_min": float(spans[i + 1][0]),
            "bottom_x_max": float(spans[i + 1][1]),
        }
        for i in range(layers)
    ]
    return {
        "z": float(z),
        "half_width": float(overall),
        "top_half_width": float(widths[0]),
        "bottom_half_width": float(widths[-1]),
        "x_min": x_min_all,
        "x_max": x_max_all,
        "y_min": y_min,
        "y_max": y_max,
        "asymmetric": bool(asymmetric),
        "concave": bool(concave),
        "bands": bands,
    }


def _section_arrays(vertices, triangles, epsilon=1e-6):
    """Z 范围与内部端点（避开截面恰好落在端面）。"""
    z_values = vertices[:, 2]
    z_lo, z_hi = float(z_values.min()), float(z_values.max())
    if z_hi - z_lo < epsilon:
        raise ValueError("OBJ 在 Z 方向没有厚度，无法切站")
    margin = max(epsilon, (z_hi - z_lo) * 1e-4)
    return z_lo + margin, z_hi - margin


def _adaptive_z(vertices, triangles, stations, epsilon, tolerance,
                asymmetric=False, concave=False):
    """按截面偏差递归细分得到的 z 站位列表（降序，含端部内部点）。"""
    z_start, z_end = _section_arrays(vertices, triangles, epsilon)
    start = section_at(vertices, triangles, z_start, epsilon, asymmetric=asymmetric, concave=concave)
    end = section_at(vertices, triangles, z_end, epsilon, asymmetric=asymmetric, concave=concave)
    if start is None or end is None:
        raise ValueError("OBJ 端部截面退化，无法自适应切站")
    z_values = [start["z"], end["z"]]
    budget = int(stations)
    cache = {}

    def section_cached(z):
        key = round(float(z), 9)
        if key not in cache:
            cache[key] = section_at(vertices, triangles, float(z), epsilon,
                                    asymmetric=asymmetric, concave=concave)
        return cache[key]

    def deviation(left, mid, right):
        t = (mid["z"] - left["z"]) / (right["z"] - left["z"])
        fields = ("top_half_width", "bottom_half_width", "y_min", "y_max")
        if asymmetric:
            fields = (*fields, "x_min", "x_max")
        return max(abs(mid[f] - (left[f] + (right[f] - left[f]) * t)) for f in fields)

    def refine(left, right):
        if len(z_values) >= budget:
            return
        mid = section_cached((left["z"] + right["z"]) / 2)
        if mid is None:
            return
        if deviation(left, mid, right) > tolerance:
            z_values.append(mid["z"])
            refine(left, mid)
            refine(mid, right)

    refine(start, end)
    return sorted(z_values, reverse=True)


def slice_sections(obj_path, stations=DEFAULT_STATIONS, scale=1.0, epsilon=1e-6,
                   method="uniform", tolerance=DEFAULT_TOLERANCE, layers=1,
                   asymmetric=False, concave=False):
    """沿 Z 轴切站，返回截面列表（z 降序，前向 +Z 在前）。

    ``method="uniform"``：在内部均匀取 ``stations`` 站；
    ``method="adaptive"``：按截面偏差（梯形四参数对线性插值的最大偏差）递归细分，
    ``stations`` 为最大站数，``tolerance`` 为容差（米）；
    ``method="feature"``：先抽取各站截面凸包经 Douglas-Peucker（``tolerance``）简化后的
    特征点，合并为全局水平层位，再用这些真实特征高度分层（层位对齐龙骨/舭折/甲板边等）。
    ``asymmetric=True`` 保留非对称 X 范围；``concave=True`` 用真实网格交线保留凹特征。
    """
    import numpy as np

    vertices, triangles = load_obj(obj_path)
    if scale != 1.0:
        vertices = vertices * float(scale)
    if int(stations) < 2:
        raise ValueError("切站数至少为 2")
    z_start, z_end = _section_arrays(vertices, triangles, epsilon)

    if method == "uniform":
        sections = []
        for z in np.linspace(z_start, z_end, int(stations) + 2)[1:-1]:
            section = section_at(vertices, triangles, float(z), epsilon, layers=layers,
                                 asymmetric=asymmetric, concave=concave)
            if section is not None:
                sections.append(section)
    elif method == "adaptive":
        sections = []
        for z in _adaptive_z(vertices, triangles, int(stations), epsilon, tolerance,
                             asymmetric=asymmetric, concave=concave):
            section = section_at(vertices, triangles, z, epsilon, layers=layers,
                                 asymmetric=asymmetric, concave=concave)
            if section is not None:
                sections.append(section)
    elif method == "feature":
        z_values = _adaptive_z(vertices, triangles, int(stations), epsilon, tolerance,
                               asymmetric=asymmetric, concave=concave)
        sampled = []
        for z in z_values:
            points = _slice_points(vertices, triangles, float(z))
            if len(points) == 0:
                continue
            grid = np.asarray(points, dtype=float)
            outline = _hull_outline(grid, tolerance)
            if outline is None:
                outline = [[0.0, float(grid[:, 1].min())], [0.0, float(grid[:, 1].max())]]
            ys = [float(p[1]) for p in outline]
            sampled.append((float(z), min(ys), max(ys), ys))
        if len(sampled) < 2:
            raise ValueError("feature 切站不足两站")
        all_levels = []
        for _, _, _, ys in sampled:
            all_levels.extend(ys)
        merged = []
        gap = max(1e-6, float(tolerance) * 0.5)
        for y in sorted(set(round(v, 6) for v in all_levels), reverse=True):
            if not merged or merged[-1] - y > gap:
                merged.append(y)
        if len(merged) < 2:
            merged = [max(item[2] for item in sampled), min(item[1] for item in sampled)]
        global_top = max(item[2] for item in sampled)
        global_bottom = min(item[1] for item in sampled)
        sections = []
        for z, y_min, y_max, _ in sampled:
            # 全局特征层位按相对高度映射到本站自身范围，避免越界回退到 overall
            span = global_top - global_bottom
            own_span = y_max - y_min
            if span <= 0 or own_span <= 0:
                continue
            station_levels = [
                y_max - (global_top - level) / span * own_span
                for level in merged
            ]
            section = section_at(vertices, triangles, z, epsilon, levels=station_levels,
                                 asymmetric=asymmetric, concave=concave)
            if section is not None:
                sections.append(section)
    else:
        raise ValueError("method 必须是 uniform、adaptive 或 feature")

    sections.sort(key=lambda s: s["z"], reverse=True)
    if len(sections) < 2:
        raise ValueError("切站不足两站，无法放样")
    return sections


def section_quads(section):
    """把一个截面按竖直分层转成四边形列表（每层 4 个 701 顶点）。"""
    bands = section.get("bands") or [{
        "y_top": section["y_max"], "y_bottom": section["y_min"],
        "top_half_width": section.get("top_half_width", section["half_width"]),
        "bottom_half_width": section.get("bottom_half_width", section["half_width"]),
    }]
    z = section["z"]
    quads = []
    for band in bands:
        top = band["top_half_width"]
        bottom = band["bottom_half_width"]
        top_x_max = band.get("top_x_max", top)
        top_x_min = band.get("top_x_min", -top)
        bot_x_max = band.get("bottom_x_max", bottom)
        bot_x_min = band.get("bottom_x_min", -bottom)
        y_top = band["y_top"]
        y_bottom = band["y_bottom"]
        # AB 在上（+Y）、CD 在下；A/C 在 +X 侧，B/D 在 -X 侧
        quads.append([[top_x_max, y_top, z], [top_x_min, y_top, z],
                      [bot_x_max, y_bottom, z], [bot_x_min, y_bottom, z]])
    return quads


def section_quad(section):
    """兼容单层调用：返回第一个分层四边形。"""
    return section_quads(section)[0]


def loft_701(sections, start_id=1, **kwargs):
    """相邻截面按层生成 701 件；``sections`` 需为 z 降序（前向 +Z）。"""
    import numpy as np

    geometry = _kit.module("native_geometry")
    parts = []
    instance_id = start_id
    layer_count = len(section_quads(sections[0]))
    for layer in range(layer_count):
        for index in range(len(sections) - 1):
            front = section_quads(sections[index])[layer]
            rear = section_quads(sections[index + 1])[layer]
            vertices = np.vstack((front, rear))
            parts.append(geometry.make_vertex_hull(instance_id, vertices, **kwargs))
            instance_id += 1
    return parts


def make_freeform1669(instance_id, sections, color="717C83", armor=10):
    """由截面生成一个 1669 自由船体（离线结构样例，游戏内未验证）。"""
    if len(sections) < 2:
        raise ValueError("1669 至少需要两道截面")

    z_lo = min(s["z"] for s in sections)
    z_hi = max(s["z"] for s in sections)
    y_lo = min(s["y_min"] for s in sections)
    y_hi = max(s["y_max"] for s in sections)
    if z_hi - z_lo <= 0 or y_hi - y_lo <= 0:
        raise ValueError("1669 截面范围退化")

    shapes = sorted(sections, key=lambda s: s["z"])

    def _ring_corners(section):
        bands = section.get("bands")
        if bands and len(bands) >= 1:
            b0 = bands[0]
            levels = [(
                b0["y_top"],
                b0.get("top_x_min", -b0["top_half_width"]),
                b0.get("top_x_max", b0["top_half_width"]),
            )]
            for b in bands:
                levels.append((
                    b["y_bottom"],
                    b.get("bottom_x_min", -b["bottom_half_width"]),
                    b.get("bottom_x_max", b["bottom_half_width"]),
                ))
            # 顺时针绕截面：左上 → 右上 → 沿右舷向下 → 左下 → 沿左舷向上
            right = [(x_max, y) for y, _, x_max in levels]
            left = [(x_min, y) for y, x_min, _ in reversed(levels)]
            return [left[-1], *right, *left[:-1]]
        top = section.get("top_half_width", section.get("half_width"))
        bottom = section.get("bottom_half_width", section.get("half_width"))
        y_top, y_bottom = section["y_max"], section["y_min"]
        return [(-top, y_top), (top, y_top), (bottom, y_bottom), (-bottom, y_bottom)]

    corner_lists = [_ring_corners(s) for s in shapes]
    col_counts = {len(c) for c in corner_lists}
    if len(col_counts) != 1:
        # 站间层数不一致时退回四角梯形，保证所有 ring 列数相同
        corner_lists = [
            [
                (-s.get("top_half_width", s.get("half_width")), s["y_max"]),
                (s.get("top_half_width", s.get("half_width")), s["y_max"]),
                (s.get("bottom_half_width", s.get("half_width")), s["y_min"]),
                (-s.get("bottom_half_width", s.get("half_width")), s["y_min"]),
            ]
            for s in shapes
        ]
    col_count = len(corner_lists[0])
    columns = [
        {"id": col, "mirrorColumnId": col, "semantic": "None"} for col in range(1, col_count + 1)
    ]
    rings = []
    point_id = 1
    for ring_id, (section, corners) in enumerate(zip(shapes, corner_lists), start=1):
        z = section["z"]
        points = []
        for cx, cy in corners:
            points.append({
                "id": point_id,
                "modelPosition": {"x": cx, "y": cy, "z": z},
                "isFixed": False,
                "longitudinalCorner": True,
                "circumferentialCorner": True,
            })
            point_id += 1
        rings.append({"id": ring_id, "points": points})

    paint = {"color": {"r": 0.443, "g": 0.486, "b": 0.514, "a": 1.0},
             "specularLevel": 0, "isLight": False, "deckType": "None"}
    payload = {
        "formatVersion": 5,
        "edit": {"mirrorEnabled": False},
        "shape": {
            "axisScale": {"x": 1.0, "y": 1.0, "z": 1.0},
            "columns": columns,
            "rings": rings,
            "nextPointId": point_id,
            "nextRingId": len(rings) + 1,
            "nextColumnId": col_count + 1,
        },
        "appearance": {
            "deckPaint": dict(paint), "sidePaint": dict(paint),
            "waterlinePaint": dict(paint), "bottomPaint": dict(paint),
            "waterlineLowerY": y_lo, "waterlineUpperY": y_lo + (y_hi - y_lo) * 0.2,
        },
        "collision": {"zSegments": min(8, max(1, len(rings) - 1)), "yLayers": 4,
                      "mergeAdjacent": True},
        "armor": {"baseMillimetres": float(armor), "nextRegionId": 1,
                  "deckPresetRoleId": -1, "beltPresetRoleId": -1, "regions": []},
    }

    part = ET.Element("part", id="1669", instanceId=str(instance_id))
    design = ET.SubElement(part, "advancedHullDesign", formatVersion="5")
    payload_element = ET.SubElement(design, "payload")
    payload_element.text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    ET.SubElement(part, "position", x="0", y="0", z="0")
    ET.SubElement(part, "rotation", x="0", y="0", z="0")
    ET.SubElement(part, "scale", x="1", y="1", z="1")
    ET.SubElement(part, "color", hex=color, gloss="0")
    ET.SubElement(part, "armor", value=str(armor))
    return part


def write_na(parts, out_path, ship_attrs=None, overwrite=False):
    """把零件列表写成 .na（默认不覆盖已存在文件，``overwrite=True`` 时覆盖）。"""
    target = Path(out_path)
    root = ET.Element("root")
    ship = ET.SubElement(root, "ship", **(ship_attrs or {}))
    ship.extend(parts)
    mode = "wb" if overwrite else "xb"
    with target.open(mode) as stream:
        ET.ElementTree(root).write(stream, encoding="utf-8", xml_declaration=True)
    return target


def build_from_obj(obj_path, out_path=None, stations=DEFAULT_STATIONS, mode="701",
                   scale=1.0, color="717C83", armor=20, gloss=0,
                   method="uniform", tolerance=DEFAULT_TOLERANCE, layers=1,
                   overwrite=False, asymmetric=False, concave=False) -> dict:
    """OBJ → .na 的完整最小流程。``mode`` 取 ``701`` / ``1669`` / ``both``。"""
    if mode not in {"701", "1669", "both"}:
        raise ValueError("mode 必须是 701 / 1669 / both")
    sections = slice_sections(obj_path, stations=stations, scale=scale,
                              method=method, tolerance=tolerance, layers=layers,
                              asymmetric=asymmetric, concave=concave)
    parts = []
    if mode in {"701", "both"}:
        parts.extend(loft_701(sections, color=color, armor=armor, gloss=gloss))
    if mode in {"1669", "both"}:
        parts.append(make_freeform1669(len(parts) + 1, sections, color=color, armor=armor))
    if out_path is None:
        return {"sections": len(sections), "parts": len(parts),
                "mode": mode, "method": method, "sections_data": sections}
    target = write_na(parts, out_path, overwrite=overwrite)
    import navalart

    return {"out": str(target), "mode": mode, "method": method, "sections": len(sections),
            "parts": len(parts), **navalart.verify.verify_file(target)}


def dumps(report: dict) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2)
