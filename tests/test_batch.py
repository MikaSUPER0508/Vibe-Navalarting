"""批量流水线的契约测试。"""
from __future__ import annotations

from pathlib import Path

import navalart
from navalart import batch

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


def test_verify_many_reports_failures(tmp_path):
    good = tmp_path / "good.na"
    good.write_bytes(navalart.fixture_path().read_bytes())
    bad = tmp_path / "bad.na"
    bad.write_text("not xml", encoding="utf-8")

    report = batch.verify_many([tmp_path], workers=2)
    assert report["total"] == 2
    assert report["passed"] is False
    assert len(report["failed"]) == 1
    assert report["failed"][0].endswith("bad.na")


def test_verify_many_all_good(tmp_path):
    for name in ("a.na", "b.na"):
        (tmp_path / name).write_bytes(navalart.fixture_path().read_bytes())
    report = batch.verify_many([tmp_path], workers=2)
    assert report["passed"] is True
    assert report["total"] == 2


def test_loft_many_generates_one_na_per_obj(tmp_path):
    src = tmp_path / "objs"
    src.mkdir()
    (src / "a.obj").write_text(BOX_OBJ, encoding="ascii")
    (src / "b.obj").write_text(BOX_OBJ, encoding="ascii")
    out = tmp_path / "out"

    report = batch.loft_many(src, out, workers=2, stations=4)
    assert report["passed"] is True, report.get("failed")
    assert report["total"] == 2
    assert (out / "a.na").is_file() and (out / "b.na").is_file()
    assert navalart.summary(out / "a.na")["type_counts"] == {"701": 3}


def test_loft_many_refuses_to_overwrite(tmp_path):
    src = tmp_path / "objs"
    src.mkdir()
    (src / "a.obj").write_text(BOX_OBJ, encoding="ascii")
    out = tmp_path / "out"
    out.mkdir()
    (out / "a.na").write_bytes(b"existing")

    report = batch.loft_many(src, out, workers=1, stations=4)
    assert report["passed"] is False
    assert (out / "a.na").read_bytes() == b"existing"
