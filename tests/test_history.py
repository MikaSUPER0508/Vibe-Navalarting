"""迭代版本链的契约测试。"""
from __future__ import annotations

from pathlib import Path

import pytest

from navalart import history


def test_parse_case_name_variants():
    assert history.parse_case("grozovoi_v12")["major"] == 12
    assert history.parse_case("grozovoi_v12")["ship"] == "grozovoi"
    assert history.parse_case("grozovoi_v12")["minor"] is None

    sub = history.parse_case("los_angeles_v6_4")
    assert (sub["ship"], sub["major"], sub["minor"]) == ("los_angeles", 6, 4)

    suffix = history.parse_case("petro_v11_refine_20261121")
    assert suffix["ship"] == "petro" and suffix["major"] == 11
    assert suffix["suffix"] == "refine_20261121"
    assert suffix["minor"] is None

    date_only = history.parse_case("petro_superstructure_v11_20261116")
    assert date_only["ship"] == "petro_superstructure"
    assert date_only["major"] == 11
    assert date_only["minor"] is None  # 8 位日期不能被当成小数版本
    assert date_only["suffix"] == "20261116"


def test_parse_rejects_non_version_names():
    assert history.parse_case("petro_armor_extract") is None
    assert history.parse_case("schlieffen") is None


def test_history_groups_and_sorts(tmp_path):
    work = tmp_path / "work"
    for name in ("alaska_v2", "alaska_v10", "alaska_v39", "gw96_v4", "gw96_v5_refit"):
        (work / name).mkdir(parents=True)
    (work / "alaska_v10" / "STATE.md").write_text("# 阿拉斯加 V10\n", encoding="utf-8")

    report = history.history(base_dir=tmp_path, roots=["work"])
    ships = {s["ship"]: s for s in report["ships"]}
    assert ships["alaska"]["count"] == 3
    assert ships["alaska"]["latest"] == "alaska_v39"
    assert [v["name"] for v in ships["alaska"]["versions"]] == ["alaska_v2", "alaska_v10", "alaska_v39"]
    v10 = next(v for v in ships["alaska"]["versions"] if v["name"] == "alaska_v10")
    assert v10["has_state"] is True
    assert v10["state_title"] == "阿拉斯加 V10"


def test_latest_returns_highest_version(tmp_path):
    work = tmp_path / "work"
    (work / "schlieffen_v52_2").mkdir(parents=True)
    (work / "schlieffen_v53").mkdir(parents=True)
    entry = history.latest("schlieffen", base_dir=tmp_path, roots=["work"])
    assert entry["name"] == "schlieffen_v53"


def test_new_case_creates_state_and_copies_scripts(tmp_path):
    work = tmp_path / "work"
    previous = work / "alaska_v39"
    previous.mkdir(parents=True)
    (previous / "build_v39.py").write_text("print('hi')\n", encoding="utf-8")
    (previous / "input.na").write_text("<root/>", encoding="utf-8")

    report = history.new_case(
        "alaska", 40, note="继续补细节", base="work/alaska_v39",
        copy_from=previous, base_dir=tmp_path, date="2026-12-14",
    )
    case_dir = Path(report["case_dir"])
    assert case_dir.is_dir()
    state = (case_dir / "STATE.md").read_text(encoding="utf-8")
    assert "alaska V40" in state
    assert "继续补细节" in state
    assert "work/alaska_v39" in state
    assert report["copied_scripts"] == ["build_v39.py"]
    assert not (case_dir / "input.na").exists()


def test_new_case_refuses_existing_directory(tmp_path):
    (tmp_path / "work" / "alaska_v40").mkdir(parents=True)
    with pytest.raises(FileExistsError):
        history.new_case("alaska", 40, base_dir=tmp_path)


def test_diff_versions_reports_changes(tmp_path):
    work = tmp_path / "work"
    before = work / "alaska_v39"
    after = work / "alaska_v40"
    before.mkdir(parents=True)
    after.mkdir()
    (before / "build.py").write_text("x = 1\n", encoding="utf-8")
    (after / "build.py").write_text("x = 2\ny = 3\n", encoding="utf-8")
    (before / "old_only.md").write_text("old\n", encoding="utf-8")
    (after / "new_only.md").write_text("new\n", encoding="utf-8")

    report = history.diff_versions("alaska", base_dir=tmp_path, roots=["work"])
    assert (report["from"], report["to"]) == ("alaska_v39", "alaska_v40")
    assert report["added"] == ["new_only.md"]
    assert report["removed"] == ["old_only.md"]
    assert report["changed"] == ["build.py"]
    assert report["line_changes"]["build.py"]["removed_lines"] == 1
    assert "alaska_v39 → alaska_v40" in history.render_diff_markdown(report)


def test_diff_versions_supports_explicit_names(tmp_path):
    work = tmp_path / "work"
    for name in ("alaska_v2", "alaska_v10", "alaska_v39"):
        (work / name).mkdir(parents=True)
    report = history.diff_versions(
        "alaska", from_name="alaska_v2", to_name="alaska_v10",
        base_dir=tmp_path, roots=["work"],
    )
    assert (report["from"], report["to"]) == ("alaska_v2", "alaska_v10")
