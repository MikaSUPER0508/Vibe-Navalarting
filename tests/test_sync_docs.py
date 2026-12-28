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


def test_standalone_guides(tmp_path):
    tool = _load_tool()
    entry = tmp_path / "SKILL.md"
    entry.write_text("keep", encoding="utf-8")
    args = ["--skill-dir", str(tmp_path)]
    assert tool.main(["--write", *args]) == 0
    assert entry.read_text(encoding="utf-8") == "keep"
    assert tool.main(["--check", *args]) == 0
    root = tmp_path / "references/project"
    for name in tool.GUIDES:
        page = root / name
        assert page.read_bytes() == (ROOT / name).read_bytes()
        if page.suffix == ".md":
            for _, link in tool._LINK.findall(page.read_text(encoding="utf-8")):
                if not link.startswith(tool._KEEP_PREFIXES):
                    assert (page.parent / link.split("#")[0]).is_file()
    (root / tool.GUIDES[0]).unlink()
    assert tool.main(["--diff", *args]) == 1


def test_skill_guides_are_self_contained():
    tool = _load_tool()
    kit = (ROOT / tool.KIT).resolve()
    pending = [kit / "SKILL.md"]
    seen = set()
    while pending:
        page = pending.pop()
        if page in seen:
            continue
        seen.add(page)
        for _, link in tool._LINK.findall(page.read_text(encoding="utf-8-sig")):
            if link.startswith(tool._KEEP_PREFIXES):
                continue
            target = (page.parent / link.split("#")[0]).resolve()
            assert kit in target.parents and target.is_file(), (page, link)
            if target.suffix == ".md":
                assert target.name not in {
                    "project-history.md", "version-evidence.md", "Navalart_Project_Notes.md"
                }, (page, link)
                pending.append(target)
    assert all(kit / "references/project" / name in seen
               for name in tool.GUIDES if name.endswith(".md"))
