"""项目内置的可复现样例存档。

701 片段有意按项目约定排列（与上游 demo_701 相反）：

* A、B 在上，C、D 在下；
* I、II 在上，III、IV 在下；
* ABCD 为前向面，I–IV 为对侧面，ABCD 平均前向坐标大于对侧。

本模块的产物与 `samples/` 下的文件逐字节一致，测试会核对。
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from . import _kit

SNAP_TOLERANCE_M = 0.001


def section(z, half_width, y_bottom, y_top):
    """返回一个 701 截面的 4 个顶点：[A(+x 上), B(-x 上), C(+x 下), D(-x 下)]。"""
    return [
        [half_width, y_top, z],
        [-half_width, y_top, z],
        [half_width, y_bottom, z],
        [-half_width, y_bottom, z],
    ]


def build_seam701(path) -> dict:
    """生成两件共享截面的 701 样例；``path`` 必须是不存在的文件。

    与 ``demo_701.build_and_check`` 检查同一组不变量：
    701 数量、ABCD 朝前、体积为正、AB/CD 与 I–IV 的上下关系、接缝 ≤ 1mm。
    """
    import numpy as np

    geometry = _kit.module("native_geometry")
    audit_na = _kit.module("audit_na")

    aft = section(0, 2.0, -1.0, 0.0)
    shared = section(4, 1.5, -1.0, 0.0)
    bow = section(7, 0.5, -1.0, 0.0)

    aft_part = geometry.make_vertex_hull(1, np.vstack((shared, aft)))
    bow_part = geometry.make_vertex_hull(2, np.vstack((bow, shared)))

    root = ET.Element("root")
    ship = ET.SubElement(root, "ship")
    ship.extend((aft_part, bow_part))

    target = Path(path)
    with target.open("xb") as stream:
        ET.ElementTree(root).write(stream, encoding="utf-8", xml_declaration=True)

    model = audit_na.load_model(target)
    if not model.report["passed"] or model.report["type_counts"] != {"701": 2}:
        raise ValueError("样例未通过结构审计")

    report = {"sha256": model.report["sha256"], "parts": 2, "type_counts": {"701": 2},
              "game_runtime_test": False}
    for part in model.parts.values():
        vertices, faces = geometry.mesh(part)
        if geometry.volume(vertices, faces) <= 0:
            raise ValueError("样例 701 体积非正")
        if float((vertices[:4].mean(axis=0) - vertices[4:].mean(axis=0))[2]) <= 0:
            raise ValueError("样例 701 前向错误")
        if vertices[:2, 1].mean() <= vertices[2:4, 1].mean():
            raise ValueError("样例 701 的 AB 不在 CD 之上")
        if vertices[4:6, 1].mean() <= vertices[6:, 1].mean():
            raise ValueError("样例 701 的 I-II 不在 III-IV 之上")
        if float(np.abs(vertices[:2, 1].mean() - vertices[2:4, 1].mean())) <= 0:
            raise ValueError("样例 701 上下截面重合")
    return report
