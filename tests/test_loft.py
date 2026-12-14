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
