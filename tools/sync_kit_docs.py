"""同步「根目录权威文档」→「技能包快照」，并检测漂移。

背景：`NavalArt_Agent_Kit/.../references/project/` 里存有根目录几份文档的导出快照，
用于把技能包整体拷到别处时仍自足。两份并存会漂移（实测曾有 3/4 份不一致），
对 Agent 来说等于同一份资料有两个版本。

因此定为：**根目录是唯一权威**，技能包副本是「根目录 + 链接扁平化」的生成产物。
扁平化规则（已用现有快照逐字符验证）：

* 指向 ``.md`` / ``.csv`` 的链接**保留**——这些文件随技能包一起发布，链接有效。
* 指向图片 / 脚本 / 存档等其它本地文件的链接改成
  ``文本（原工程 `路径`）``，避免技能包被单独拷走时出现断链。
* ``http(s)`` 外链保持原样。

CI 用 ``--check`` 拦截任何单边修改。

用法：
    python tools/sync_kit_docs.py --write --skill-dir PATH  # 仅导出工程指南
    python tools/sync_kit_docs.py --check   # 一致则 0，漂移则 1
    python tools/sync_kit_docs.py --write   # 按规则重生成快照
    python tools/sync_kit_docs.py --diff     # 打印差异，不写文件
"""
from __future__ import annotations

import argparse
import difflib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = Path("NavalArt_Agent_Kit") / "navalart-native-shipwright"
SNAPSHOT_DIR = KIT / "references" / "project"

#: (根目录权威文件, 技能包快照相对路径)
GUIDES = (
    "docs/零件模型索引调用.md",
    "docs/桅杆制作与验收.md",
    "docs/炮塔贴片涂装.md",
    "docs/烟囱与烟囱帽.md",
    "docs/独立吊机与结构装配.md",
    "docs/浮雕与徽章制作.md",
    "docs/锈迹制作与验收.md",
    "docs/装甲盒构造与验收.md",
    "docs/脚本调用与验收.md",
    "docs/Agent执行规范.md",
    "docs/甲板与勾边.md",
    "docs/USD-HD.md",
    "docs/工程经验索引.md",
    "docs/船体写字与涂装.md",
    "docs/waterline-adjustment-guide.md",
    "docs/船体与锚洞指南/指南.md",
    "docs/船体与锚洞指南/切面示意.svg",
    "docs/船体与锚洞指南/验收模板.md",
)
PAIRS = (
    ("AGENTS.md", SNAPSHOT_DIR / "AGENTS.md"),
    *((name, SNAPSHOT_DIR / name) for name in GUIDES),
    ("Navalart_Project_Notes.md", SNAPSHOT_DIR / "Navalart_Project_Notes.md"),
    ("Navalart_Building_Handbook.md", SNAPSHOT_DIR / "Navalart_Building_Handbook.md"),
    ("Navalart_Livery_Study.md", SNAPSHOT_DIR / "Navalart_Livery_Study.md"),
    ("Navalart_Stock_Construction_Parts.csv", SNAPSHOT_DIR / "Navalart_Stock_Construction_Parts.csv"),
)

BOM = b"\xef\xbb\xbf"
_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
#: 这些扩展名随技能包一起发布，链接保持可用，不做扁平化
_KEEP_SUFFIXES = {".md", ".csv"}
#: 站点外链与页内锚点不指向仓库文件，保持原样
_KEEP_PREFIXES = ("http://", "https://", "mailto:", "#")


def flatten_links(text: str) -> str:
    """把指向不可携带资源的 Markdown 链接改成「（原工程 `路径`）」形式。"""

    def replace(match: re.Match) -> str:
        label, target = match.group(1), match.group(2)
        if target.startswith(_KEEP_PREFIXES) or target in {"切面示意.svg", "船体与锚洞指南/切面示意.svg"}:
            return match.group(0)
        suffix = Path(target.split("#")[0]).suffix.lower()
        if suffix in _KEEP_SUFFIXES:
            return match.group(0)
        return f"{label}（原工程 `{target}`）"

    return _LINK.sub(replace, text)


def _read(path: Path) -> tuple[str, bool]:
    raw = path.read_bytes()
    has_bom = raw.startswith(BOM)
    return raw.decode("utf-8-sig"), has_bom


def _render(root_path: Path) -> tuple[bytes, str]:
    text, has_bom = _read(root_path)
    rendered = flatten_links(text)
    payload = rendered.encode("utf-8")
    return (BOM + payload if has_bom else payload), rendered


def check(pairs=PAIRS) -> int:
    failures = 0
    for source, snapshot in pairs:
        src, dst = ROOT / source, ROOT / snapshot
        if not src.is_file():
            print(f"MISSING-SOURCE {source}")
            failures += 1
            continue
        if not dst.is_file():
            print(f"MISSING-SNAPSHOT {snapshot}")
            failures += 1
            continue
        expected, _ = _render(src)
        if expected == dst.read_bytes():
            print(f"OK    {source}")
        else:
            print(f"DRIFT {source}  (生成 {len(expected)} B / 现有 {dst.stat().st_size} B)")
            failures += 1
    return 0 if failures == 0 else 1


def write(pairs=PAIRS) -> int:
    for source, snapshot in pairs:
        src, dst = ROOT / source, ROOT / snapshot
        if not src.is_file():
            print(f"MISSING-SOURCE {source}")
            return 1
        payload, _ = _render(src)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(payload)
        print(f"WROTE {snapshot}")
    return 0


def show_diff(pairs=PAIRS) -> int:
    drifted = 0
    for source, snapshot in pairs:
        src, dst = ROOT / source, ROOT / snapshot
        if not src.is_file() or not dst.is_file():
            drifted += 1
            print(f"MISSING pair for {source}")
            continue
        expected, _ = _render(src)
        if expected == dst.read_bytes():
            continue
        drifted += 1
        current, _ = _read(dst)
        rendered = expected.decode("utf-8-sig")
        delta = difflib.unified_diff(
            current.splitlines(keepends=True),
            rendered.splitlines(keepends=True),
            fromfile=f"snapshot:{snapshot.name}",
            tofile=f"generated from root:{source}",
            n=2,
        )
        print("".join(delta))
    return 0 if drifted == 0 else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="只检查，漂移则退出码 1")
    group.add_argument("--write", action="store_true", help="按规则重生成技能包快照")
    group.add_argument("--diff", action="store_true", help="打印 unified diff")
    parser.add_argument("--skill-dir", type=Path, help="仅同步独立技能的工程指南到 references/project/docs")
    args = parser.parse_args(argv)
    pairs = PAIRS
    if args.skill_dir:
        if not (args.skill_dir / "SKILL.md").is_file():
            parser.error("缺少 SKILL.md")
        pairs = tuple((name, args.skill_dir.resolve() / "references/project" / name) for name in GUIDES)
    if args.check:
        return check(pairs)
    if args.write:
        return write(pairs)
    return show_diff(pairs)

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
