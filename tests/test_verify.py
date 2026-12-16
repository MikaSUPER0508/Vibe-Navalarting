"""验收闸门（verify）的契约测试：结构 + 701 朝向/体积 + 件数上限 + 批量。"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import navalart
from navalart import cli, verify


def _make_flipped(tmp_path: Path) -> Path:
    """把 701 前后两组顶点对调，制造 ABCD 朝后的坏件（结构仍然合法）。"""
    tree = ET.parse(navalart._sample_file("seam701"))
    for part in tree.findall("./ship/part"):
        vd = part.find("vertexData")
        for a, b in (("a", "i"), ("b", "ii"), ("c", "iii"), ("d", "iv")):
            for axis in "xyz":
                ka, kb = a + axis, b + axis
                va, vb = vd.get(ka), vd.get(kb)
                vd.set(ka, vb)
                vd.set(kb, va)
    out = tmp_path / "flipped.na"
    tree.write(out, encoding="utf-8", xml_declaration=True)
    return out


def test_verify_minimal_passes_without_701():
    report = verify.verify_file(navalart.fixture_path())
    assert report["passed"] is True
    assert report["checks"]["orientation_701"] == {"checked": 0, "violations": 0}


def test_verify_seam701_passes():
    report = verify.verify_file(navalart._sample_file("seam701"))
    assert report["passed"] is True, report["errors"]
    assert report["checks"]["orientation_701"] == {"checked": 2, "violations": 0}
    assert report["type_counts"] == {"701": 2}


def test_verify_catches_backward_701(tmp_path):
    bad = _make_flipped(tmp_path)
    report = verify.verify_file(bad)
    assert report["passed"] is False
    assert report["checks"]["orientation_701"]["violations"] == 2


def test_verify_enforces_max_parts():
    report = verify.verify_file(navalart._sample_file("seam701"), max_parts=1)
    assert report["passed"] is False
    assert report["checks"]["max_parts"] is False
    assert any("超过上限" in e for e in report["errors"])


def test_verify_missing_file_degrades(tmp_path):
    report = verify.verify_file(tmp_path / "missing.na")
    assert report["passed"] is False
    assert report["errors"]


def test_verify_batch_reports_failures(tmp_path):
    good = tmp_path / "good.na"
    good.write_bytes(navalart.fixture_path().read_bytes())
    bad = _make_flipped(tmp_path)
    batch = verify.verify_paths([tmp_path])
    assert batch["total"] == 2
    assert batch["passed"] is False
    assert len(batch["failed"]) == 1
    assert batch["failed"][0].endswith("flipped.na")


def test_cli_verify_single_file(capsys):
    assert cli.main(["verify", str(navalart.fixture_path())]) == 0
    capsys.readouterr()


def test_verify_seam701_respects_ordering_convention():
    report = verify.verify_file(navalart._sample_file("seam701"))
    assert report["checks"]["ordering_701"] == {"checked": 2, "violations": 0}


def test_verify_catches_upside_down_701(tmp_path):
    """把 A/B 与 C/D、I/II 与 III/IV 对调，制造上下颠倒的 701。"""
    tree = ET.parse(navalart._sample_file("seam701"))
    for part in tree.findall("./ship/part"):
        vd = part.find("vertexData")
        for x, y in (("a", "c"), ("b", "d"), ("i", "iii"), ("ii", "iv")):
            for axis in "xyz":
                kx, ky = x + axis, y + axis
                vx, vy = vd.get(kx), vd.get(ky)
                vd.set(kx, vy)
                vd.set(ky, vx)
    out = tmp_path / "upside_down.na"
    tree.write(out, encoding="utf-8", xml_declaration=True)

    report = verify.verify_file(out)
    assert report["passed"] is False
    assert report["checks"]["ordering_701"]["violations"] == 2


def test_verify_catches_single_side_inversion(tmp_path):
    """只把 A/C 对调（B/D 不动）：均值可能看不出，逐对比较必须抓住。"""
    tree = ET.parse(navalart._sample_file("seam701"))
    for part in tree.findall("./ship/part"):
        vd = part.find("vertexData")
        for axis in "xyz":
            ka, kb = "a" + axis, "c" + axis
            va, vb = vd.get(ka), vd.get(kb)
            vd.set(ka, vb)
            vd.set(kb, va)
    out = tmp_path / "single_side.na"
    tree.write(out, encoding="utf-8", xml_declaration=True)

    report = verify.verify_file(out)
    assert report["passed"] is False
    assert report["checks"]["ordering_701"]["violations"] == 2


def test_publish_verify_gate_blocks_bad_701_and_allows_skip(tmp_path, capsys):
    """publish 默认通过 verify 拦截违规 701；显式 --skip-verify 时才放行。"""
    import hashlib
    import json
    import pytest

    target = tmp_path / "live.na"
    navalart.sample_preset("minimal", target)
    expected_sha = hashlib.sha256(target.read_bytes()).hexdigest()

    # 造一个上下颠倒的 701 候选（XML 结构合法，但 verify 必判失败）
    tree = ET.parse(navalart._sample_file("seam701"))
    for part in tree.findall("./ship/part"):
        vd = part.find("vertexData")
        for x, y in (("a", "c"), ("b", "d"), ("i", "iii"), ("ii", "iv")):
            for axis in "xyz":
                kx, ky = x + axis, y + axis
                vx, vy = vd.get(kx), vd.get(ky)
                vd.set(kx, vy)
                vd.set(ky, vx)
    bad_cand = tmp_path / "bad_701.na"
    tree.write(bad_cand, encoding="utf-8", xml_declaration=True)

    # Python API 默认拦截
    with pytest.raises(Exception, match="verify gate"):
        navalart.publish(bad_cand, target, expected_sha, tmp_path / "bak_api")

    # CLI 默认拦截，不触碰 target，不建备份目录
    rc = cli.main([
        "publish",
        "--candidate", str(bad_cand),
        "--target", str(target),
        "--expected-sha256", expected_sha,
        "--backup-dir", str(tmp_path / "bak_cli_blocked"),
    ])
    assert rc == 1
    assert not (tmp_path / "bak_cli_blocked").exists()
    out = json.loads(capsys.readouterr().out)
    assert out["passed"] is False
    assert out["verify"]["passed"] is False

    # CLI 显式 --skip-verify 可放行
    rc2 = cli.main([
        "publish",
        "--candidate", str(bad_cand),
        "--target", str(target),
        "--expected-sha256", expected_sha,
        "--backup-dir", str(tmp_path / "bak_cli_skip"),
        "--skip-verify",
    ])
    assert rc2 == 0
    assert (tmp_path / "bak_cli_skip").is_dir()
