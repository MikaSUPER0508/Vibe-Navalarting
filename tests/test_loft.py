"""OBJ → 701/1669 放样的契约测试。"""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

import navalart
from navalart import cli, loft

BOX_OBJ = """v -1 -0.5 0
v 1 -0.5 0
v 1 0.5 0
v -1 0.5 0
v -1 -0.5 10
v 1 -0.5 10
v 1 0.5 10
v -1 0.5 10
f 1 2 3
f 1 3 4
f 5 7 6
f 5 8 7
f 1 6 2
f 1 5 6
f 2 7 3
f 2 6 7
f 3 8 4
f 3 7 8
f 4 5 1
f 4 8 5
"""


def _obj(tmp_path):
    path = tmp_path / "box.obj"
    path.write_text(BOX_OBJ, encoding="ascii")
    return path


def test_obj_loader_parses_vertices_and_triangles(tmp_path):
    vertices, triangles = loft.load_obj(_obj(tmp_path))
    assert vertices.shape == (8, 3)
    assert triangles.shape == (12, 3)


def test_obj_loader_triangulates_quads(tmp_path):
    path = tmp_path / "quad.obj"
    path.write_text("v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nf 1 2 3 4\n", encoding="ascii")
    vertices, triangles = loft.load_obj(path)
    assert len(vertices) == 4
    assert len(triangles) == 2


def test_slice_sections_returns_descending_stations(tmp_path):
    sections = loft.slice_sections(_obj(tmp_path), stations=5)
    assert len(sections) == 5
    zs = [s["z"] for s in sections]
    assert zs == sorted(zs, reverse=True)
    assert sections[0]["half_width"] == pytest.approx(1.0)
    assert sections[0]["y_min"] == pytest.approx(-0.5)
    assert sections[0]["y_max"] == pytest.approx(0.5)


def test_loft_701_produces_valid_parts(tmp_path):
    out = tmp_path / "hull701.na"
    report = loft.build_from_obj(_obj(tmp_path), out, stations=5, mode="701")
    assert report["passed"] is True, report.get("errors")
    assert report["type_counts"] == {"701": 4}


def test_loft_1669_produces_payload_with_rings(tmp_path):
    out = tmp_path / "hull1669.na"
    report = loft.build_from_obj(_obj(tmp_path), out, stations=5, mode="1669")
    assert report["passed"] is True, report.get("errors")
    assert report["type_counts"] == {"1669": 1}
    root = ET.parse(out).getroot()
    part = root.find("./ship/part")
    payload = json.loads(part.find("advancedHullDesign").findtext("payload"))
    payload = json.loads(payload) if isinstance(payload, str) else payload
    assert payload["formatVersion"] == 5
    assert len(payload["shape"]["rings"]) == 5
    assert len(payload["shape"]["columns"]) == 4


def test_loft_both_modes(tmp_path):
    out = tmp_path / "hull_both.na"
    report = loft.build_from_obj(_obj(tmp_path), out, stations=5, mode="both")
    assert report["passed"] is True
    assert report["type_counts"] == {"701": 4, "1669": 1}


def test_loft_rejects_empty_obj(tmp_path):
    empty = tmp_path / "empty.obj"
    empty.write_text("# nothing\n", encoding="ascii")
    with pytest.raises(ValueError):
        loft.build_from_obj(empty, tmp_path / "x.na")


def test_cli_loft_returns_zero(tmp_path):
    out = tmp_path / "cli.na"
    assert cli.main(["loft", str(_obj(tmp_path)), str(out), "--stations", "4"]) == 0
    assert navalart.summary(out)["type_counts"] == {"701": 3}


def test_trapezoid_sections_capture_top_and_bottom_widths(tmp_path):
    path = tmp_path / "trapezoid.obj"
    path.write_text(
        "v -1 0 0\nv 1 0 0\nv -0.5 1 0\nv 0.5 1 0\n"
        "v -1 0 10\nv 1 0 10\nv -0.5 1 10\nv 0.5 1 10\n"
        "f 1 2 3\nf 1 3 4\nf 5 7 6\nf 5 8 7\nf 1 6 2\nf 1 5 6\n"
        "f 2 7 3\nf 2 6 7\nf 3 8 4\nf 3 7 8\nf 4 5 1\nf 4 8 5\n",
        encoding="ascii",
    )
    section = loft.slice_sections(path, stations=3)[1]
    # OBJ 里 y=1 的边宽 0.5（顶部窄），y=0 的边宽 1.0（底部宽）
    assert section["top_half_width"] == pytest.approx(0.5)
    assert section["bottom_half_width"] == pytest.approx(1.0)


def test_adaptive_stations_split_where_section_changes(tmp_path):
    path = tmp_path / "wedge.obj"
    # 前 5 m 宽度 0.4，之后扩张到 2 -> 截面突变处应被自适应切到
    path.write_text(
        "v -0.4 -0.5 0\nv 0.4 -0.5 0\nv 0.4 0.5 0\nv -0.4 0.5 0\n"
        "v -0.4 -0.5 5\nv 0.4 -0.5 5\nv 0.4 0.5 5\nv -0.4 0.5 5\n"
        "v -2 -0.5 10\nv 2 -0.5 10\nv 2 0.5 10\nv -2 0.5 10\n"
        "f 1 2 3\nf 1 3 4\nf 5 7 6\nf 5 8 7\nf 9 11 10\nf 9 12 11\n"
        "f 1 6 2\nf 1 5 6\nf 2 7 3\nf 2 6 7\nf 3 8 4\nf 3 7 8\nf 4 5 1\nf 4 8 5\n"
        "f 5 10 6\nf 5 9 10\nf 6 11 7\nf 6 10 11\nf 7 12 8\nf 7 11 12\nf 8 9 5\nf 8 12 9\n",
        encoding="ascii",
    )
    uniform = loft.slice_sections(path, stations=4)
    adaptive = loft.slice_sections(path, stations=20, method="adaptive", tolerance=0.01)
    assert len(uniform) == 4
    # 自适应在突变处（z≈5）放站；均匀切站不会恰好落在那里
    assert any(abs(section["z"] - 5.0) < 0.01 for section in adaptive)
    assert not any(abs(section["z"] - 5.0) < 0.01 for section in uniform)
    assert len(adaptive) <= 20


def test_layered_sections_multiply_parts_and_keep_widths(tmp_path):
    out = tmp_path / "layered.na"
    report = loft.build_from_obj(_obj(tmp_path), out, stations=4, mode="701", layers=4)
    assert report["passed"] is True, report.get("errors")
    assert report["type_counts"] == {"701": 12}  # (4-1) 段 × 4 层
    sections = loft.slice_sections(_obj(tmp_path), stations=4, layers=4)
    assert all(len(section["bands"]) == 4 for section in sections)
    widths = {b["top_half_width"] for section in sections for b in section["bands"]}
    assert all(width == pytest.approx(1.0) for width in widths)


def test_more_layers_approximate_circle_better(tmp_path):
    import math

    radius, sides, length = 2.0, 16, 10.0
    lines = []
    for z in (0.0, length):
        for i in range(sides):
            angle = 2 * math.pi * i / sides
            lines.append(f"v {radius * math.cos(angle):.6f} {radius * math.sin(angle):.6f} {z}")
    for i in range(sides):
        j = (i + 1) % sides
        lines += [f"f {i + 1} {j + 1} {sides + j + 1}", f"f {i + 1} {sides + j + 1} {sides + i + 1}"]
    obj = tmp_path / "cylinder.obj"
    obj.write_text("\n".join(lines), encoding="ascii")

    def area_error(layers):
        section = loft.slice_sections(obj, stations=4, layers=layers)[1]
        area = sum(
            (band["top_half_width"] * 2 + band["bottom_half_width"] * 2) / 2
            * (band["y_top"] - band["y_bottom"])
            for band in section["bands"]
        )
        return abs(area - math.pi * radius * radius) / (math.pi * radius * radius)

    assert area_error(2) > area_error(8) > area_error(16)
    assert area_error(16) < 0.05


def test_feature_method_extracts_hull_feature_levels(tmp_path):
    import math

    radius, sides, length = 2.0, 16, 10.0
    lines = []
    for z in (0.0, length):
        for i in range(sides):
            angle = 2 * math.pi * i / sides
            lines.append(f"v {radius * math.cos(angle):.6f} {radius * math.sin(angle):.6f} {z}")
    for i in range(sides):
        j = (i + 1) % sides
        lines += [f"f {i + 1} {j + 1} {sides + j + 1}", f"f {i + 1} {sides + j + 1} {sides + i + 1}"]
    obj = tmp_path / "cylinder.obj"
    obj.write_text("\n".join(lines), encoding="ascii")

    sections = loft.slice_sections(obj, stations=5, method="feature", tolerance=0.02)
    # feature 现在与 adaptive 纵向加密融合：圆柱截面沿 z 不变，只需两端站
    assert 2 <= len(sections) <= 5
    # 16 边形圆柱：特征层位多于均匀 2 层，且都来自真实 hull 顶点高度
    assert len(sections[0]["bands"]) >= 4
    out = tmp_path / "feature.na"
    report = loft.build_from_obj(obj, out, stations=5, method="feature",
                                 tolerance=0.02, mode="701", layers=1)
    assert report["passed"] is True, report.get("errors")
    assert report["type_counts"] == {"701": (len(sections) - 1) * len(sections[0]["bands"])}


def test_feature_method_uses_adaptive_longitudinal_refinement(tmp_path):
    path = tmp_path / "wedge.obj"
    path.write_text(
        "v -0.4 -0.5 0\nv 0.4 -0.5 0\nv 0.4 0.5 0\nv -0.4 0.5 0\n"
        "v -0.4 -0.5 5\nv 0.4 -0.5 5\nv 0.4 0.5 5\nv -0.4 0.5 5\n"
        "v -2 -0.5 10\nv 2 -0.5 10\nv 2 0.5 10\nv -2 0.5 10\n"
        "f 1 2 3\nf 1 3 4\nf 5 7 6\nf 5 8 7\nf 9 11 10\nf 9 12 11\n"
        "f 1 6 2\nf 1 5 6\nf 2 7 3\nf 2 6 7\nf 3 8 4\nf 3 7 8\nf 4 5 1\nf 4 8 5\n"
        "f 5 10 6\nf 5 9 10\nf 6 11 7\nf 6 10 11\nf 7 12 8\nf 7 11 12\nf 8 9 5\nf 8 12 9\n",
        encoding="ascii",
    )
    sections = loft.slice_sections(path, stations=20, method="feature", tolerance=0.01)
    assert len(sections) > 2
    assert any(abs(section["z"] - 5.0) < 0.01 for section in sections)


def test_single_layer_keeps_band_fallback_width(tmp_path):
    """回归：levels 赋值后 `levels is None` 恒假，单层会错误地走分层路径。"""
    import math

    radius, sides, length = 2.0, 16, 10.0
    lines = []
    for z in (0.0, length):
        for i in range(sides):
            angle = 2 * math.pi * i / sides
            lines.append(f"v {radius * math.cos(angle):.6f} {radius * math.sin(angle):.6f} {z}")
    for i in range(sides):
        j = (i + 1) % sides
        lines += [f"f {i + 1} {j + 1} {sides + j + 1}", f"f {i + 1} {sides + j + 1} {sides + i + 1}"]
    obj = tmp_path / "cylinder.obj"
    obj.write_text("\n".join(lines), encoding="ascii")
    section = loft.slice_sections(obj, stations=4, layers=1)[1]
    # 带内最大宽度（约 1.43）而不是极点处的 1% 下限（0.04）
    assert section["top_half_width"] > 0.5


def test_feature_levels_are_scaled_into_each_station_range(tmp_path):
    # z=0 处 y∈[-1,1]，z=10 处 y∈[-1,0]（甲板高度随纵向变化）
    path = tmp_path / "sheer.obj"
    path.write_text(
        "v -1 -1 0\nv 1 -1 0\nv 1 1 0\nv -1 1 0\n"
        "v -1 -1 10\nv 1 -1 10\nv 1 0 10\nv -1 0 10\n"
        "f 1 2 3\nf 1 3 4\nf 5 7 6\nf 5 8 7\nf 1 6 2\nf 1 5 6\n"
        "f 2 7 3\nf 2 6 7\nf 3 8 4\nf 3 7 8\nf 4 5 1\nf 4 8 5\n",
        encoding="ascii",
    )
    sections = loft.slice_sections(path, stations=5, method="feature", tolerance=0.01)
    for section in sections:
        for band in section["bands"]:
            assert band["y_top"] <= section["y_max"] + 1e-6
            assert band["y_bottom"] >= section["y_min"] - 1e-6


def test_1669_uses_multilayer_bands_and_overwrite(tmp_path):
    """layers > 1 时 1669 轮廓列数应为 2*(layers+1)；overwrite=True 允许覆盖已有输出。"""
    import json
    import xml.etree.ElementTree as ET

    obj = tmp_path / "box.obj"
    obj.write_text(
        "v -1 -1 0\nv 1 -1 0\nv 1 1 0\nv -1 1 0\n"
        "v -1 -1 10\nv 1 -1 10\nv 1 1 10\nv -1 1 10\n"
        "f 1 2 3\nf 1 3 4\nf 5 7 6\nf 5 8 7\nf 1 6 2\nf 1 5 6\n"
        "f 2 7 3\nf 2 6 7\nf 3 8 4\nf 3 7 8\nf 4 5 1\nf 4 8 5\n",
        encoding="ascii",
    )
    out = tmp_path / "hull1669.na"
    rep = loft.build_from_obj(obj, out, stations=4, mode="1669", layers=4)
    assert rep["passed"] is True
    root = ET.parse(out).getroot()
    payload = json.loads(root.find("./ship/part/advancedHullDesign/payload").text)
    assert len(payload["shape"]["columns"]) == 10
    assert all(len(r["points"]) == 10 for r in payload["shape"]["rings"])

    # 默认拒绝覆盖，显式 overwrite=True 可覆盖
    with pytest.raises(FileExistsError):
        loft.build_from_obj(obj, out, stations=4, mode="1669", layers=2)
    rep2 = loft.build_from_obj(obj, out, stations=4, mode="1669", layers=2, overwrite=True)
    assert rep2["passed"] is True
    payload2 = json.loads(ET.parse(out).getroot().find("./ship/part/advancedHullDesign/payload").text)
    assert len(payload2["shape"]["columns"]) == 6


def test_concave_loft_preserves_hourglass_waist(tmp_path):
    """凹截面（沙漏形，中部 y=0 收腰至 ±0.5，上下为 ±2.0）：concave=True 应保留真实收腰宽度。"""
    # 6 点闭合截面沿 z=0..10 挤出
    profile = [(-2.0, 1.0), (2.0, 1.0), (0.5, 0.0), (2.0, -1.0), (-2.0, -1.0), (-0.5, 0.0)]
    n = len(profile)
    lines = []
    for z in (0.0, 10.0):
        for x, y in profile:
            lines.append(f"v {x} {y} {z}")
    for i in range(n):
        j = (i + 1) % n
        lines.append(f"f {i + 1} {j + 1} {n + j + 1}")
        lines.append(f"f {i + 1} {n + j + 1} {n + i + 1}")
    obj = tmp_path / "hourglass.obj"
    obj.write_text("\n".join(lines), encoding="ascii")

    convex_sec = loft.slice_sections(obj, stations=3, layers=2, concave=False)[1]
    concave_sec = loft.slice_sections(obj, stations=3, layers=2, concave=True)[1]
    # 中间层界在 y=0 处：凸包会膨胀到 2.0，真实凹截面应为 0.5
    assert convex_sec["bands"][0]["bottom_half_width"] > 1.8
    assert abs(concave_sec["bands"][0]["bottom_half_width"] - 0.5) < 0.05

    out = tmp_path / "hourglass.na"
    rep = loft.build_from_obj(obj, out, stations=4, layers=2, concave=True)
    assert rep["passed"] is True


def test_asymmetric_loft_preserves_offset_island(tmp_path):
    """非对称舰桥（完全位于右舷 x∈[2,4]）：asymmetric=True 应保留真实偏移，不镜像扩张。"""
    obj = tmp_path / "island.obj"
    obj.write_text(
        "v 2 0 0\nv 4 0 0\nv 4 2 0\nv 2 2 0\n"
        "v 2 0 6\nv 4 0 6\nv 4 2 6\nv 2 2 6\n"
        "f 1 2 3\nf 1 3 4\nf 5 7 6\nf 5 8 7\nf 1 6 2\nf 1 5 6\n"
        "f 2 7 3\nf 2 6 7\nf 3 8 4\nf 3 7 8\nf 4 5 1\nf 4 8 5\n",
        encoding="ascii",
    )
    out = tmp_path / "island.na"
    rep = loft.build_from_obj(obj, out, stations=3, layers=2, asymmetric=True, concave=True)
    assert rep["passed"] is True
    import xml.etree.ElementTree as ET
    import navalart

    geom = navalart.geometry()
    for part in ET.parse(out).getroot().findall("./ship/part"):
        v, _ = geom.mesh(part)
        assert float(v[:, 0].min()) >= 1.99
        assert float(v[:, 0].max()) <= 4.01
