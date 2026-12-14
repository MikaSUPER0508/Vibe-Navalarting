"""游戏核心文件定位的契约测试。

关键约束：**没有安装游戏时必须优雅降级**，否则公开仓库的 CI 会红。
"""
from __future__ import annotations

import hashlib

from navalart import game


def _fake_install(tmp_path):
    root = tmp_path / "NavalArt"
    (root / "NavalArt_Data" / "Managed").mkdir(parents=True)
    (root / "NavalArt_Data" / "Managed" / "Assembly-CSharp.dll").write_bytes(b"fake-assembly")
    (root / "NavalArt_Data" / "resources.assets").write_bytes(b"fake-resources")
    (root / "NavalArt_Data" / "app.info").write_text("RZEntertainment\nNavalArt\n", encoding="utf-8")
    return root


def test_explicit_missing_install_does_not_fall_back(tmp_path):
    assert game.find_install(explicit=tmp_path / "missing") is None


def test_auto_discovery_degrades_when_no_library(tmp_path, monkeypatch):
    monkeypatch.delenv(game.ENV_OVERRIDE, raising=False)
    monkeypatch.setattr(game, "library_roots", lambda: [tmp_path])
    assert game.find_install() is None


def test_info_without_install_degrades(tmp_path):
    report = game.info(install=tmp_path / "missing")
    assert report["passed"] is False
    assert report["errors"]
    assert report["game_runtime_test"] is False


def test_info_on_fake_install(tmp_path):
    root = _fake_install(tmp_path)
    report = game.info(install=root)
    assert report["passed"] is True, report
    assert report["install"] == str(root.resolve())
    keys = {item["key"] for item in report["files"]}
    assert keys == {"assembly", "resources", "app_info"}


def test_hashes_are_opt_in(tmp_path):
    root = _fake_install(tmp_path)
    plain = game.info(install=root)
    assert all("sha256" not in item for item in plain["files"])

    hashed = game.info(install=root, hashes=True)
    expected = hashlib.sha256(b"fake-assembly").hexdigest()
    assembly = next(i for i in hashed["files"] if i["key"] == "assembly")
    assert assembly["sha256"] == expected


def test_missing_core_file_is_reported(tmp_path):
    root = _fake_install(tmp_path)
    (root / "NavalArt_Data" / "resources.assets").unlink()
    report = game.info(install=root)
    assert report["passed"] is False
    assert len(report["missing"]) == 1
    assert "resources.assets" in report["missing"][0]


def test_app_info_reads_product(tmp_path):
    root = _fake_install(tmp_path)
    report = game.app_info(install=root)
    assert report["passed"] is True
    assert "NavalArt" in report["lines"]
