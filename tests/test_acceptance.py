"""验收记录与版本链检查的契约测试。"""
from __future__ import annotations

import json
from pathlib import Path

from navalart import acceptance, history


def test_acceptance_writes_offline_record(tmp_path):
    out = tmp_path / "acc"
    record = acceptance.acceptance(
        str(__import__("navalart")._sample_file("seam701")), out_dir=out
    )
    assert record["passed"] is True
    assert record["game_runtime_test"] is False
    assert (out / "acceptance.json").is_file()
    assert (out / "acceptance.md").is_file()
    markdown = (out / "acceptance.md").read_text(encoding="utf-8")
    assert "离线验收" in markdown
    assert "seams" in markdown  # markdown 必须列出所有检查项，不能只投影一部分
    assert "livery_physics" in markdown
    saved = json.loads((out / "acceptance.json").read_text(encoding="utf-8"))
    assert saved["offline"]["passed"] is True
    assert all(item["status"] == "pending" for item in saved["game_checks"])


def test_acceptance_records_human_game_test(tmp_path):
    import navalart

    record = acceptance.acceptance(
        str(navalart._sample_file("seam701")), out_dir=tmp_path / "acc",
        game_tested="游戏内加载并完成海试，无异常",
    )
    assert record["game_runtime_test"] is True
    assert "海试" in record["game_test_note"]
    assert all(item["status"] == "human-confirmed" for item in record["game_checks"])


def test_acceptance_collects_evidence(tmp_path):
    import hashlib
    import navalart

    shot = tmp_path / "shot.png"
    shot.write_bytes(b"fake-png-bytes")
    record = acceptance.acceptance(
        str(navalart._sample_file("seam701")), out_dir=tmp_path / "acc",
        evidence=[str(shot)],
    )
    item = record["evidence"][0]
    assert item["sha256"] == hashlib.sha256(b"fake-png-bytes").hexdigest()
    assert (tmp_path / "acc" / "evidence" / "shot.png").is_file()
    assert "shot.png" in (tmp_path / "acc" / "acceptance.md").read_text(encoding="utf-8")


def test_acceptance_fails_with_max_parts(tmp_path):
    import navalart

    base = navalart.copy_fixture(tmp_path / "base.na")
    candidate = navalart.copy_fixture(tmp_path / "cand.na")
    # 候选多加一件，compare 不通过
    import xml.etree.ElementTree as ET

    tree = ET.parse(candidate)
    ship = tree.find("ship")
    extra = ET.SubElement(ship, "part", id="0", instanceId="99999")
    ET.SubElement(extra, "data", length="1", height="1", frontWidth="1", backWidth="1")
    for tag in ("position", "rotation"):
        ET.SubElement(extra, tag, x="0", y="0", z="0")
    ET.SubElement(extra, "scale", x="1", y="1", z="1")
    tree.write(candidate, encoding="utf-8", xml_declaration=True)

    record = acceptance.acceptance(str(candidate), out_dir=tmp_path / "acc", max_parts=1)
    assert record["passed"] is False
    assert record["offline"]["passed"] is False


def test_history_check_passes_on_repo():
    report = history.check()
    assert report["passed"] is True, report["errors"]
    assert report["checked"] > 50


def test_history_check_flags_malformed_name(tmp_path):
    work = tmp_path / "work"
    (work / "alaska_v2").mkdir(parents=True)
    (work / "alaska_v40beta").mkdir(parents=True)
    report = history.check(base_dir=tmp_path, roots=["work"])
    assert report["passed"] is False
    assert any("alaska_v40beta" in e for e in report["errors"])


def test_history_check_warns_duplicates_and_missing_state(tmp_path):
    work = tmp_path / "work"
    for name in ("alaska_v2", "alaska_v2_refit"):
        (work / name).mkdir(parents=True)
    report = history.check(base_dir=tmp_path, roots=["work"])
    assert report["passed"] is True  # 仅警告
    assert any("多个目录" in w for w in report["warnings"])
    assert any("缺少 STATE.md" in w for w in report["warnings"])


def test_acceptance_partial_game_checks_and_table_markdown(tmp_path):
    """支持按项勾选游戏内实测，且 acceptance.md 以表格渲染检查项。"""
    from pathlib import Path
    import navalart

    record = acceptance.acceptance(
        navalart._sample_file("seam701"),
        out_dir=tmp_path / "acc",
        game_tested="已加载，浮力待调",
        game_passed_checks=["加载"],
    )
    assert record["passed"] is True
    assert record["game_runtime_test"] is True
    statuses = {item["name"]: item["status"] for item in record["game_checks"]}
    assert statuses["游戏内加载存档"] == "human-confirmed"
    assert statuses["浮力与水线"] == "pending"
    md = Path(record["files"]["markdown"]).read_text(encoding="utf-8")
    assert "| 检查项 | 结果摘要 |" in md
    assert "- [x] 游戏内加载存档（human-confirmed）" in md
    assert "- [ ] 浮力与水线（pending）" in md
