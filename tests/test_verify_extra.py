"""verify 扩展检查的契约测试：接缝、涂装物理、缆线、世界倒置、1669。"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

import navalart
from navalart import verify


def _base_box_vertices(y=0.5, x=1.0, z_front=2.0, z_rear=0.0):
    """AB 在上、CD 在下的 701 顶点（前向 +Z 在前）。"""
    return np.array([
        [x, y, z_front], [-x, y, z_front], [x, -y, z_front], [-x, -y, z_front],
        [x, y, z_rear], [-x, y, z_rear], [x, -y, z_rear], [-x, -y, z_rear],
    ])


def _write_parts(parts, path: Path) -> Path:
    root = ET.Element("root")
    ship = ET.SubElement(root, "ship")
    ship.extend(parts)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
    return path


def _load_tree():
    return ET.parse(navalart._sample_file("seam701"))


def _shift_part(tree, index, dx):
    part = tree.findall("./ship/part")[index]
    pos = part.find("position")
    pos.set("x", str(float(pos.get("x", 0)) + dx))


def test_seams_detect_near_miss(tmp_path):
    tree = _load_tree()
    _shift_part(tree, 1, 0.003)  # 3 mm 偏移：容差外、近邻带内
    out = tmp_path / "near.na"
    tree.write(out, encoding="utf-8", xml_declaration=True)

    report = verify.verify_file(out, check_seams=True)
    assert report["passed"] is False
    assert report["checks"]["seams"]["near_miss_pairs"] > 0
    assert report["checks"]["seams"]["coincident_pairs"] == 0


def test_seams_pass_for_snapped_sample():
    report = verify.verify_file(navalart._sample_file("seam701"), check_seams=True)
    assert report["passed"] is True
    assert report["checks"]["seams"]["near_miss_pairs"] == 0
    assert report["checks"]["seams"]["coincident_pairs"] == 4


def _box_part(geometry, instance_id, x0, x1, y0, y1, z0, z1):
    import numpy as np

    vertices = np.array([
        [x1, y1, z1], [x0, y1, z1], [x1, y0, z1], [x0, y0, z1],
        [x1, y1, z0], [x0, y1, z0], [x1, y0, z0], [x0, y0, z0],
    ])
    return geometry.make_vertex_hull(instance_id, vertices)


def test_seams_detect_t_junction_vertex_on_edge(tmp_path):
    """第二件的顶点落在第一件的棱上（T 型接缝），应计为表面重合。"""
    geometry = navalart.geometry()
    main = geometry.make_vertex_hull(1, _base_box_vertices())
    small = _box_part(geometry, 2, 0.0, 0.4, 0.5, 0.9, 2.0, 2.4)
    out = _write_parts([main, small], tmp_path / "t_junction.na")

    report = verify.verify_file(out, check_seams=True)
    assert report["passed"] is True, report["errors"]
    assert report["checks"]["seams"]["surface_coincident_pairs"] >= 1
    assert report["checks"]["seams"]["near_miss_pairs"] == 0


def test_seams_surface_near_miss_and_allow_gap(tmp_path):
    geometry = navalart.geometry()
    main = geometry.make_vertex_hull(1, _base_box_vertices())
    small = _box_part(geometry, 2, 0.0, 0.4, 0.5, 0.9, 2.0, 2.4)
    small.find("position").set("y", str(float(small.find("position").get("y", 0)) + 0.003))
    out = _write_parts([main, small], tmp_path / "t_near.na")

    failing = verify.verify_file(out, check_seams=True)
    assert failing["passed"] is False
    assert failing["checks"]["seams"]["near_miss_pairs"] > 0
    assert any(item.get("kind") == "vertex-surface"
               for item in failing["checks"]["seams"]["samples"])

    allowed = verify.verify_file(out, check_seams=True, seam_allow_gap=0.005)
    assert allowed["passed"] is True
    assert allowed["checks"]["seams"]["near_miss_pairs"] == 0
    assert allowed["checks"]["seams"]["intentional_gap_pairs"] > 0


def test_seams_report_unsupported_1669():
    report = verify.verify_file(navalart._sample_file("freeform1669"), check_seams=True)
    assert report["passed"] is True
    assert report["checks"]["seams"]["unsupported_types"] == ["1669"]


def test_livery_physics_flags_thin_piece_with_physics(tmp_path):
    geometry = navalart.geometry()
    thin = geometry.make_vertex_hull(1, _base_box_vertices(y=0.005))
    out = _write_parts([thin], tmp_path / "thin.na")

    failing = verify.verify_file(out, check_livery=True)
    assert failing["passed"] is False
    assert failing["checks"]["livery_physics"]["violations"] == [1]

    disabled = geometry.make_vertex_hull(1, _base_box_vertices(y=0.005), physics=False)
    out2 = _write_parts([disabled], tmp_path / "thin_ok.na")
    passing = verify.verify_file(out2, check_livery=True)
    assert passing["passed"] is True
    assert passing["checks"]["livery_physics"]["violations"] == []


def test_cables_detects_thin_long_piece(tmp_path):
    geometry = navalart.geometry()
    cable_like = geometry.make_vertex_hull(
        1, _base_box_vertices(y=0.02, x=0.02, z_front=3.0), physics=False
    )
    out = _write_parts([cable_like], tmp_path / "rod.na")
    report = verify.verify_file(out, check_cables=True)
    assert report["passed"] is False
    assert report["checks"]["cables"]["candidates"] == [1]


def test_world_inversion_detected_for_rotated_701(tmp_path):
    tree = _load_tree()
    for part in tree.findall("./ship/part"):
        part.find("rotation").set("x", "180")
    out = tmp_path / "flipped_world.na"
    tree.write(out, encoding="utf-8", xml_declaration=True)

    report = verify.verify_file(out)
    assert report["passed"] is False
    assert report["checks"]["inversion_701"]["violations"] == 2
    # 本地上下顺序仍正确，说明这是世界坐标倒置而非本地排布错误
    assert report["checks"]["ordering_701"]["violations"] == 0


def test_1669_sample_audits_and_verifies():
    sample = navalart._sample_file("freeform1669")
    report = navalart.summary(sample)
    assert report["passed"] is True
    assert report["type_counts"] == {"1669": 1}
    assert verify.verify_file(sample)["passed"] is True
    root = ET.parse(sample).getroot()
    part = next(p for p in root.iter("part") if p.get("id") == "1669")
    payload = part.find("advancedHullDesign").findtext("payload")
    assert '"formatVersion":5' in payload.replace(" ", "")


def test_anchor_chain_heuristic_flags_small_repeated_builds(tmp_path):
    geometry = navalart.geometry()
    # 6 个同尺寸小件（0.2 × 0.2 × 0.3）→ 疑似用 0/701 堆砌锚链
    parts = [
        geometry.make_vertex_hull(i, _base_box_vertices(y=0.1, x=0.1, z_front=0.3, z_rear=0.0))
        for i in range(1, 7)
    ]
    out = _write_parts(parts, tmp_path / "chain_like.na")
    report = verify.verify_file(out, check_anchor_chain=True)
    assert report["passed"] is False
    assert report["checks"]["anchor_chain"]["candidates"]
    # 未开启该检查时不受影响
    assert verify.verify_file(out)["passed"] is True


def test_livery_detection_uses_local_dims_not_world_aabb(tmp_path):
    """薄片绕 Z 旋转 45° 后世界 AABB 变厚，本地尺寸检查仍应识别为薄片。"""
    geometry = navalart.geometry()
    thin = geometry.make_vertex_hull(1, _base_box_vertices(y=0.005))
    thin.find("rotation").set("z", "45")
    out = _write_parts([thin], tmp_path / "thin_rotated.na")
    report = verify.verify_file(out, check_livery=True)
    assert report["passed"] is False
    assert report["checks"]["livery_physics"]["violations"] == [1]


def test_world_ordering_checks_both_ends():
    """前端正常、后端（I–IV）倒置时也要判倒置。"""
    import numpy as np

    vertices = np.array([
        [-1, 1, 2], [1, 1, 2], [-1, 0, 2], [1, 0, 2],   # A/B 上，C/D 下
        [-1, 0, 0], [1, 0, 0], [-1, 1, 0], [1, 1, 0],   # I/II 在下，III/IV 在上
    ], dtype=float)
    report = verify._world_ordering(vertices)
    assert report["violated"] is True
    assert "I/II" in report["reason"]


def test_seams_vertex_surface_reports_part_b_and_deduplicates_vv(tmp_path):
    """T 型接缝告警必须携带 part_b；已触发 vertex-vertex 的点不重复计入 vertex-surface。"""
    geometry = navalart.geometry()
    main = geometry.make_vertex_hull(1, _base_box_vertices())
    small = _box_part(geometry, 2, 0.0, 0.4, 0.5, 0.9, 2.0, 2.4)
    small.find("position").set("y", str(float(small.find("position").get("y", 0)) + 0.003))
    out = _write_parts([main, small], tmp_path / "t_part_b.na")

    report = verify.verify_file(out, check_seams=True)
    surface_samples = [s for s in report["checks"]["seams"]["samples"] if s["kind"] == "vertex-surface"]
    assert surface_samples
    assert all("part_b" in s and s["part_b"] in (1, 2) for s in surface_samples)

    # 共享截面偏移 3mm：每个角点只应通过 vertex-vertex 报警，不再通过 vertex-surface 重复报警
    tree = _load_tree()
    _shift_part(tree, 1, 0.003)
    out_vv = tmp_path / "vv_dedup.na"
    tree.write(out_vv, encoding="utf-8", xml_declaration=True)
    rep_vv = verify.verify_file(out_vv, check_seams=True)
    assert rep_vv["checks"]["seams"]["near_miss_pairs"] == 4
    assert all(s["kind"] == "vertex-vertex" for s in rep_vv["checks"]["seams"]["samples"])


def test_seams_allow_gap_larger_than_band_still_scans(tmp_path):
    """seam_allow_gap > seam_band 时，search_band 自动扩大，能统计到 intentional_gap_pairs。"""
    tree = _load_tree()
    _shift_part(tree, 1, 0.008)  # 8 mm > 默认 band 5 mm
    out = tmp_path / "gap8mm.na"
    tree.write(out, encoding="utf-8", xml_declaration=True)

    rep = verify.verify_file(out, check_seams=True, seam_band=0.005, seam_allow_gap=0.01)
    assert rep["passed"] is True
    assert rep["checks"]["seams"]["search_band_m"] == 0.01
    assert rep["checks"]["seams"]["intentional_gap_pairs"] == 4
