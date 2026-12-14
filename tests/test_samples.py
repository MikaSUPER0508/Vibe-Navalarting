"""样例存档的契约：可复现、可审计、可生成。"""
from __future__ import annotations

import hashlib

import pytest

import navalart
from navalart import cli


def _digest(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_minimal_sample_is_a_single_type0_part():
    report = navalart.summary(navalart.fixture_path())
    assert report["passed"] is True
    assert report["parts"] == 1
    assert report["type_counts"] == {"0": 1}


def test_seam701_sample_has_two_forward_facing_parts():
    sample = navalart._sample_file("seam701")  # noqa: SLF001 - 测试内部约定
    report = navalart.summary(sample)
    assert report["passed"] is True
    assert report["type_counts"] == {"701": 2}


def test_seam701_is_reproducible(tmp_path):
    """重新构造一份，必须与仓库内文件逐字节一致，否则样例已漂移。"""
    regenerated = tmp_path / "regen.na"
    navalart.kit.module("demo_701").build_and_check(regenerated)
    committed = navalart._sample_file("seam701")  # noqa: SLF001
    assert _digest(regenerated) == _digest(committed)


def test_sample_preset_copies_minimal(tmp_path):
    out = navalart.sample_preset("minimal", tmp_path / "a.na")
    assert out.is_file()
    assert navalart.summary(out)["type_counts"] == {"0": 1}


def test_sample_preset_copies_seam701(tmp_path):
    out = navalart.sample_preset("seam701", tmp_path / "b.na")
    assert navalart.summary(out)["type_counts"] == {"701": 2}


def test_unknown_preset_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        navalart.sample_preset("no-such-preset", tmp_path / "c.na")


def test_cli_sample_supports_preset(tmp_path):
    out = tmp_path / "cli.na"
    assert cli.main(["sample", "--preset", "seam701", "--out", str(out)]) == 0
    assert navalart.summary(out)["type_counts"] == {"701": 2}
