"""Agent 接入层的契约测试：包可导入、CLI 可用、样例存档能过审计。

这些用例不依赖游戏、不依赖真实存档，可在任何机器上离线跑通。
"""
from __future__ import annotations

import json

import pytest

import navalart
from navalart import cli


def test_version_is_exposed():
    assert navalart.__version__.count(".") == 2


def test_kit_scripts_dir_is_resolvable():
    scripts = navalart.kit.scripts_dir()
    assert (scripts / "audit_na.py").is_file()
    assert (scripts / "publish_na.py").is_file()


def test_doctor_passes_offline():
    report = navalart.doctor()
    assert report["passed"] is True, json.dumps(report, ensure_ascii=False, indent=2)
    assert report["game_runtime_test"] is False
    names = {item["name"] for item in report["checks"]}
    assert {"import audit_na", "audit bundled fixture"} <= names


def test_bundled_sample_audits():
    report = navalart.inspect(navalart.fixture_path())
    assert report["passed"] is True, report.get("errors")
    assert report["parts"] == 1


def test_compare_sample_against_itself_is_clean(tmp_path):
    sample = navalart.copy_fixture(tmp_path / "copy.na")
    report = navalart.compare(navalart.fixture_path(), sample)
    assert report["passed"] is True, report.get("errors")
    assert report["added_ids"] == []


def test_cli_audit_returns_zero():
    assert cli.main(["audit", str(navalart.fixture_path())]) == 0


def test_cli_unknown_command_returns_two():
    assert cli.main(["definitely-not-a-command"]) == 2


def test_cli_sample_copies_fixture(tmp_path):
    out = tmp_path / "nested" / "sample.na"
    assert cli.main(["sample", "--out", str(out)]) == 0
    assert out.is_file()
    assert navalart.inspect(out)["passed"] is True


def test_missing_sample_raises(monkeypatch):
    monkeypatch.setattr(navalart, "SAMPLE_RELATIVE", __import__("pathlib").Path("samples/does-not-exist.na"))
    with pytest.raises(FileNotFoundError):
        navalart.fixture_path()
