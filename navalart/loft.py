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
    """返回三角面与平面 z=const 的交点列表。"""
    points = []
    for triangle in triangles:
        for a, b in ((0, 1), (1, 2), (2, 0)):
            pa, pb = vertices[triangle[a]], vertices[triangle[b]]
            da, db = pa[2] - z, pb[2] - z
            if da == 0:
                points.append(pa)
            if da * db < 0:
                t = da / (da - db)
                points.append(pa + t * (pb - pa))
    return points


def _half_width_at(points, y, fallback):
    """用截面凸包在 y 水平上的宽度求半宽；shapely 不可用时回退。"""
    try:
        from shapely.geometry import LineString, MultiPoint
    except ImportError:  # pragma: no cover - requirements 已包含 shapely
        return fallback
    hull = MultiPoint([(float(p[0]), float(p[1])) for p in points]).convex_hull
    line = LineString([(-1e9, float(y)), (1e9, float(y))])
    inter = hull.intersection(line)
    if inter.is_empty:
        return fallback
    min_x, _, max_x, _ = inter.bounds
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


def section_at(vertices, triangles, z, epsilon=1e-6, layers=1, levels=None):
    """在给定 z 求截面；无交点或截面退化时返回 None。

    ``layers`` 为竖直分层数：每层给出顶部/底部半宽（梯形），层数越多越贴近曲面。
    """
    import numpy as np

    points = _slice_points(vertices, triangles, z)
    if not points:
        return None
    grid = np.asarray(points, dtype=float)
    y_min, y_max = float(grid[:, 1].min()), float(grid[:, 1].max())
    height = y_max - y_min
    if height <= epsilon:
        return None
    overall = float(np.abs(grid[:, 0]).max())
    explicit_levels = levels is not None
    if levels is None:
        layers = max(1, int(layers))
        levels = np.linspace(y_max, y_min, layers + 1)
    else:
        levels = np.asarray(sorted(levels, reverse=True), dtype=float)
        layers = len(levels) - 1
        if layers < 1:
            return None
    # 先用带状点做兜底，再让凸包求交给出精确半宽
    band = height * BAND_RATIO
    fallback_top = float(np.abs(grid[grid[:, 1] >= y_max - band][:, 0]).max())
    fallback_bottom = float(np.abs(grid[grid[:, 1] <= y_min + band][:, 0]).max())
    fallback = max(fallback_top, fallback_bottom)
    if not explicit_levels and layers == 1:
        # 单层：沿用带内最大宽度（历史行为，作快速近似）
        widths = [fallback_top, fallback_bottom]
    else:
        # 分层：每个分层点用凸包求交的真实宽度；极点处宽度接近 0，给极小下限避免退化边
        floor = max(epsilon * 1e3, overall * 0.01)
        widths = [max(_half_width_at(grid, level, overall), floor) for level in levels]
    if max(widths) <= epsilon or overall <= epsilon:
        return None
    bands = [
        {"y_top": float(levels[i]), "y_bottom": float(levels[i + 1]),
         "top_half_width": float(widths[i]), "bottom_half_width": float(widths[i + 1])}
        for i in range(layers)
    ]
    return {
        "z": float(z),
        "half_width": float(overall),
        "top_half_width": float(widths[0]),
        "bottom_half_width": float(widths[-1]),
        "y_min": y_min,
        "y_max": y_max,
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


def _adaptive_z(vertices, triangles, stations, epsilon, tolerance):
    """按截面偏差递归细分得到的 z 站位列表（降序，含端部内部点）。"""
    z_start, z_end = _section_arrays(vertices, triangles, epsilon)
    start = section_at(vertices, triangles, z_start, epsilon)
    end = section_at(vertices, triangles, z_end, epsilon)
    if start is None or end is None:
        raise ValueError("OBJ 端部截面退化，无法自适应切站")
    z_values = [start["z"], end["z"]]
    budget = int(stations)
    cache = {}

    def section_cached(z):
        key = round(float(z), 9)
        if key not in cache:
            cache[key] = section_at(vertices, triangles, float(z), epsilon)
        return cache[key]

    def deviation(left, mid, right):
        t = (mid["z"] - left["z"]) / (right["z"] - left["z"])
        fields = ("top_half_width", "bottom_half_width", "y_min", "y_max")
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
                   method="uniform", tolerance=DEFAULT_TOLERANCE, layers=1):
    """沿 Z 轴切站，返回截面列表（z 降序，前向 +Z 在前）。

    ``method="uniform"``：在内部均匀取 ``stations`` 站；
    ``method="adaptive"``：按截面偏差（梯形四参数对线性插值的最大偏差）递归细分，
    ``stations`` 为最大站数，``tolerance`` 为容差（米）；
    ``method="feature"``：先抽取各站截面凸包经 Douglas-Peucker（``tolerance``）简化后的
    特征点，合并为全局水平层位，再用这些真实特征高度分层（层位对齐龙骨/舭折/甲板边等）。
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
            section = section_at(vertices, triangles, float(z), epsilon, layers=layers)
            if section is not None:
                sections.append(section)
    elif method == "adaptive":
        sections = []
        for z in _adaptive_z(vertices, triangles, int(stations), epsilon, tolerance):
            section = section_at(vertices, triangles, z, epsilon, layers=layers)
            if section is not None:
                sections.append(section)
    elif method == "feature":
        z_values = _adaptive_z(vertices, triangles, int(stations), epsilon, tolerance)
        sampled = []
        for z in z_values:
            points = _slice_points(vertices, triangles, float(z))
            if not points:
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
            section = section_at(vertices, triangles, z, epsilon, levels=station_levels)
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
        y_top = band["y_top"]
        y_bottom = band["y_bottom"]
        # AB 在上、CD 在下；A/C 在 +X，B/D 在 -X
        quads.append([[top, y_top, z], [-top, y_top, z],
                      [bottom, y_bottom, z], [-bottom, y_bottom, z]])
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
    columns = [
        {"id": col, "mirrorColumnId": col, "semantic": "None"} for col in range(1, 5)
    ]
    rings = []
    point_id = 1
    for ring_id, section in enumerate(shapes, start=1):
        top = section.get("top_half_width", section.get("half_width"))
        bottom = section.get("bottom_half_width", section.get("half_width"))
        y_top, y_bottom = section["y_max"], section["y_min"]
        z = section["z"]
        corners = [(-top, y_top), (top, y_top), (bottom, y_bottom), (-bottom, y_bottom)]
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
            "nextColumnId": 5,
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


def write_na(parts, out_path, ship_attrs=None):
    """把零件列表写成 .na（不覆盖已存在文件）。"""
    target = Path(out_path)
    root = ET.Element("root")
    ship = ET.SubElement(root, "ship", **(ship_attrs or {}))
    ship.extend(parts)
    with target.open("xb") as stream:
        ET.ElementTree(root).write(stream, encoding="utf-8", xml_declaration=True)
    return target


def build_from_obj(obj_path, out_path=None, stations=DEFAULT_STATIONS, mode="701",
                   scale=1.0, color="717C83", armor=20, gloss=0,
                   method="uniform", tolerance=DEFAULT_TOLERANCE, layers=1) -> dict:
    """OBJ → .na 的完整最小流程。``mode`` 取 ``701`` / ``1669`` / ``both``。"""
    if mode not in {"701", "1669", "both"}:
        raise ValueError("mode 必须是 701 / 1669 / both")
    sections = slice_sections(obj_path, stations=stations, scale=scale,
                              method=method, tolerance=tolerance, layers=layers)
    parts = []
    if mode in {"701", "both"}:
        parts.extend(loft_701(sections, color=color, armor=armor, gloss=gloss))
    if mode in {"1669", "both"}:
        parts.append(make_freeform1669(len(parts) + 1, sections, color=color, armor=armor))
    if out_path is None:
        return {"sections": len(sections), "parts": len(parts),
                "mode": mode, "method": method, "sections_data": sections}
    target = write_na(parts, out_path)
    import navalart

    return {"out": str(target), "mode": mode, "method": method, "sections": len(sections),
            "parts": len(parts), **navalart.verify.verify_file(target)}


def dumps(report: dict) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2)
