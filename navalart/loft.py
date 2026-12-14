"""从 OBJ 到 NavalArt 原生构件的通用放样封装。

当前版本：
* 读取 OBJ（``v`` / ``f``，支持三角面与多边形扇形三角化；忽略 vt/vn）。
* 沿 Z 轴切站，取每站截面的 x 半宽与 y 范围，生成四边形截面。
* 相邻截面生成 701 件（项目约定：AB 在上、CD 在下；前向面在前）。
* 可选生成一个 1669 自由船体（``advancedHullDesign`` payload）。

边界与声明：
* 这是**最小通用放样**：截面按矩形包围盒近似，不是高精度曲面拟合。复杂船型应在
  案例目录里做特征线拟合后再调用本模块的构造原语。
* 1669 生成器按「世界 = modelPosition × axisScale」的实测约定构造 payload，
  **只做过离线结构审计，未在游戏内加载验证**；正式交付前必须在游戏内复核。
"""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

from . import _kit

DEFAULT_STATIONS = 12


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


def slice_sections(obj_path, stations=DEFAULT_STATIONS, scale=1.0, epsilon=1e-6):
    """沿 Z 轴在模型内部切站，返回截面列表（z 降序，前向 +Z 在前）。

    每站用三角面与平面 z=const 的交点求 ``half_width``、``y_min``、``y_max``。
    """
    import numpy as np

    vertices, triangles = load_obj(obj_path)
    if scale != 1.0:
        vertices = vertices * float(scale)
    z_values = vertices[:, 2]
    z_lo, z_hi = float(z_values.min()), float(z_values.max())
    if z_hi - z_lo < epsilon:
        raise ValueError("OBJ 在 Z 方向没有厚度，无法切站")
    station_values = np.linspace(z_lo, z_hi, int(stations) + 2)[1:-1]

    sections = []
    for z in station_values:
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
        if not points:
            continue
        grid = np.asarray(points, dtype=float)
        half_width = float(np.abs(grid[:, 0]).max())
        y_min, y_max = float(grid[:, 1].min()), float(grid[:, 1].max())
        if half_width <= epsilon or y_max - y_min <= epsilon:
            continue
        sections.append({"z": float(z), "half_width": half_width,
                         "y_min": y_min, "y_max": y_max})
    sections.sort(key=lambda s: s["z"], reverse=True)
    if len(sections) < 2:
        raise ValueError("切站不足两站，无法放样")
    return sections


def section_quad(section):
    """截面转 4 个 701 顶点：[A(+x 上), B(-x 上), C(+x 下), D(-x 下)]。"""
    w = section["half_width"]
    z = section["z"]
    y_top = section["y_max"]
    y_bottom = section["y_min"]
    return [[w, y_top, z], [-w, y_top, z], [w, y_bottom, z], [-w, y_bottom, z]]


def loft_701(sections, start_id=1, **kwargs):
    """相邻截面生成 701 件；``sections`` 需为 z 降序（前向 +Z）。"""
    import numpy as np

    geometry = _kit.module("native_geometry")
    parts = []
    for index in range(len(sections) - 1):
        front = section_quad(sections[index])
        rear = section_quad(sections[index + 1])
        vertices = np.vstack((front, rear))
        parts.append(geometry.make_vertex_hull(start_id + index, vertices, **kwargs))
    return parts


def make_freeform1669(instance_id, sections, color="717C83", armor=10):
    """由截面生成一个 1669 自由船体（离线结构样例，游戏内未验证）。"""
    if len(sections) < 2:
        raise ValueError("1669 至少需要两道截面")

    z_lo = min(s["z"] for s in sections)
    z_hi = max(s["z"] for s in sections)
    y_lo = min(s["y_min"] for s in sections)
    y_hi = max(s["y_max"] for s in sections)
    length = z_hi - z_lo
    if length <= 0 or y_hi - y_lo <= 0:
        raise ValueError("1669 截面范围退化")

    shapes = sorted(sections, key=lambda s: s["z"])
    columns = [
        {"id": col, "mirrorColumnId": col, "semantic": "None"} for col in range(1, 5)
    ]
    rings = []
    point_id = 1
    for ring_id, section in enumerate(shapes, start=1):
        w = section["half_width"]
        y_top, y_bottom = section["y_max"], section["y_min"]
        z = section["z"]
        corners = [(-w, y_top), (w, y_top), (w, y_bottom), (-w, y_bottom)]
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
                   scale=1.0, color="717C83", armor=20, gloss=0) -> dict:
    """OBJ → .na 的完整最小流程。``mode`` 取 ``701`` / ``1669`` / ``both``。"""
    if mode not in {"701", "1669", "both"}:
        raise ValueError("mode 必须是 701 / 1669 / both")
    sections = slice_sections(obj_path, stations=stations, scale=scale)
    parts = []
    if mode in {"701", "both"}:
        parts.extend(loft_701(sections, color=color, armor=armor, gloss=gloss))
    if mode in {"1669", "both"}:
        parts.append(make_freeform1669(len(parts) + 1, sections, color=color, armor=armor))
    if out_path is None:
        return {"sections": len(sections), "parts": len(parts),
                "mode": mode, "sections_data": sections}
    target = write_na(parts, out_path)
    import navalart

    return {"out": str(target), "mode": mode, "sections": len(sections),
            "parts": len(parts), **navalart.verify.verify_file(target)}


def dumps(report: dict) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2)
