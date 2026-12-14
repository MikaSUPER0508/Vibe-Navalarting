"""资料快照同步工具的契约测试。"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "sync_kit_docs.py"


def _load_tool():
    spec = importlib.util.spec_from_file_location("sync_kit_docs", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_flatten_keeps_documents_that_ship_with_the_kit():
    tool = _load_tool()
    text = "[手册](Navalart_Building_Handbook.md) 与 [索引](Navalart_Stock_Construction_Parts.csv)"
    assert tool.flatten_links(text) == text


def test_flatten_rewrites_uncarryable_local_links():
    tool = _load_tool()
    source = "见[预览图](work/x/preview.png)与[脚本](work/x/build.py)"
    expected = "见预览图（原工程 `work/x/preview.png`）与脚本（原工程 `work/x/build.py`）"
    assert tool.flatten_links(source) == expected


def test_flatten_preserves_external_links_and_anchors():
    tool = _load_tool()
    text = "[补丁说明](https://steamdb.info/patchnotes/1/) 与 [锚点](#section)"
    assert tool.flatten_links(text) == text


def test_flatten_preserves_anchor_inside_doc_link():
    tool = _load_tool()
    text = "[经验](Navalart_Project_Notes.md#gw96-艏部顺接与薄甲板)"
    assert tool.flatten_links(text) == text


def test_repository_snapshots_are_in_sync():
    completed = subprocess.run(
        [sys.executable, str(TOOL), "--check"],
        capture_output=True, text=True, encoding="utf-8", cwd=ROOT,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "OK" in completed.stdout


def test_snapshot_reconstruction_is_exact_and_idempotent():
    tool = _load_tool()
    for source, snapshot in tool.PAIRS:
        rebuilt, _ = tool._render(ROOT / source)
        # 重建结果与快照逐字节一致（含 BOM）
        assert rebuilt == (ROOT / snapshot).read_bytes(), source
        # 再变换一次不产生变化
        rendered = rebuilt.decode("utf-8-sig")
        assert tool.flatten_links(rendered) == rendered, source
