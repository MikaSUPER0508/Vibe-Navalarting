"""``summary`` 与 CLI 判据的契约测试。"""
from __future__ import annotations

import json

import navalart
from navalart import cli


def test_summary_projects_orientation_fields():
    report = navalart.summary(navalart.fixture_path())
    assert report["passed"] is True
    assert report["game_runtime_test"] is False
    assert {"parts", "type_counts", "groups", "sha256"} <= set(report)


def test_summary_matches_audit_verdict():
    path = navalart.fixture_path()
    assert navalart.summary(path)["passed"] == navalart.inspect(path)["passed"]


def test_summary_on_malformed_xml_fails_cleanly(tmp_path):
    broken = tmp_path / "broken.na"
    broken.write_text("<root><ship><part", encoding="utf-8")
    report = navalart.summary(broken)
    assert report["passed"] is False
    assert report["errors"]


def test_cli_summary_exit_codes(tmp_path, capsys):
    assert cli.main(["summary", str(navalart.fixture_path())]) == 0
    broken = tmp_path / "broken.na"
    broken.write_text("not xml", encoding="utf-8")
    assert cli.main(["summary", str(broken)]) == 1
    capsys.readouterr()


def test_cli_summary_writes_report_file(tmp_path):
    out = tmp_path / "report.json"
    assert cli.main(["summary", str(navalart.fixture_path()), "--out", str(out)]) == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["parts"] == 1


def test_cli_parts_returns_json(capsys):
    assert cli.main(["parts", "--search", "1669", "--limit", "1"]) == 0
    captured = capsys.readouterr().out
    payload = json.loads(captured)
    assert payload["passed"] is True
    assert payload["items"][0]["id"] == 1669


def test_cli_part_missing_id_returns_three(capsys):
    assert cli.main(["part", "999999"]) == 3
    capsys.readouterr()


def test_cli_part_known_id(capsys):
    assert cli.main(["part", "0"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["item"]["name_zh"] == "可调节船体"
