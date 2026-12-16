"""Blender 渲染封装的契约测试（无 Blender 的机器上应跳过真实渲染）。"""
from __future__ import annotations

import pytest

import navalart
from navalart import cli, render


def test_find_blender_respects_env_override(monkeypatch, tmp_path):
    fake = tmp_path / "blender.exe"
    fake.write_bytes(b"")
    monkeypatch.setenv(render.ENV_BLENDER, str(fake))
    assert render.find_blender() == fake.resolve()


def test_find_blender_none_when_absent(monkeypatch, tmp_path):
    import shutil

    monkeypatch.delenv(render.ENV_BLENDER, raising=False)
    monkeypatch.setattr(render.game, "library_roots", lambda: [tmp_path])
    monkeypatch.setattr(shutil, "which", lambda name: None)
    assert render.find_blender() is None


def test_render_without_blender_degrades(monkeypatch, tmp_path):
    monkeypatch.setenv(render.ENV_BLENDER, str(tmp_path / "no-blender"))
    monkeypatch.setattr(render, "find_blender", lambda explicit=None: None)
    report = render.render(navalart.fixture_path(), tmp_path / "out")
    assert report["passed"] is False
    assert report["errors"]


def test_render_missing_source_fails_cleanly(tmp_path):
    report = render.render(tmp_path / "missing.na", tmp_path / "out")
    assert report["passed"] is False
    assert "找不到存档" in report["errors"][0]


def test_cli_render_degrades_without_blender(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(render, "find_blender", lambda explicit=None: None)
    # cli 走 navalart.render.render，这里直接换掉 find_blender 即可
    assert cli.main(["render", str(navalart.fixture_path()), "--out", str(tmp_path)]) == 1
    capsys.readouterr()


@pytest.mark.slow
@pytest.mark.skipif(navalart.render.find_blender() is None, reason="本机未安装 Blender")
def test_real_blender_render_produces_previews(tmp_path):
    import xml.etree.ElementTree as ET

    # 同时验证带 '!' 后缀的合法颜色值不会导致渲染报错
    tree = ET.parse(navalart.fixture_path())
    part = tree.getroot().find("./ship/part")
    color = part.find("color")
    if color is None:
        color = ET.SubElement(part, "color", hex="717C83!", gloss="0")
    else:
        color.set("hex", color.get("hex", "717C83").rstrip("!") + "!")
    sample = tmp_path / "bang_color.na"
    tree.write(sample, encoding="utf-8", xml_declaration=True)
    report = navalart.render.render(sample, tmp_path / "out", timeout=300)
    assert report["passed"] is True, report
    assert report["previews"], "渲染应输出预览图"
