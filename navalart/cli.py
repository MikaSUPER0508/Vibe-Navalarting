"""``navalart`` 命令行入口。

子命令是对上游脚本 CLI 的稳定封装，参数语义完全沿用上游约定：

    navalart audit   FILE                 # 审计单个 .na
    navalart compare BASE CANDIDATE       # 比对底稿与候选
    navalart publish --candidate ...      # 备份 + 原子替换现场存档
    navalart doctor                       # 环境自检
    navalart sample --out DIR/FILE.na     # 复制样例存档
    navalart skill                        # 打印技能说明位置
    navalart version
"""
from __future__ import annotations

import json
import sys

import navalart
from navalart import _kit

USAGE = """navalart - NavalArt 存档离线工具

用法:
  navalart audit FILE [--out REPORT.json]
  navalart compare BASE CANDIDATE [--max-parts N] [--max-added N]
                   [--allow-changed IDS] [--allow-removed IDS]
                   [--new-decimals N | --no-precision-check]
                   [--id-map MAP.json] [--preserve-groups] [--out REPORT.json]
  navalart publish --candidate FILE --target FILE --expected-sha256 HEX
                   --backup-dir DIR [--companion FILE ...] [--out REPORT.json]
  navalart doctor
  navalart sample --out FILE.na
  navalart skill
  navalart version

约定:
  * 所有审计/比对结果以 JSON 输出，passed 字段是唯一判据。
  * 游戏内验证未执行，报告中的 game_runtime_test 恒为 false。
  * 上游脚本目录可用 NAVALART_KIT_SCRIPTS 环境变量覆盖。
"""


def _configure_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def _doctor() -> int:
    report = navalart.doctor()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


def _sample(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart sample")
    parser.add_argument("--out", required=True, help="样例存档的落盘路径")
    args = parser.parse_args(rest)
    target = navalart.copy_fixture(args.out)
    print(json.dumps({"passed": True, "source": str(navalart.fixture_path()),
                      "out": str(target)}, ensure_ascii=False, indent=2))
    return 0


def _skill() -> int:
    base = _kit.scripts_dir().parent
    candidates = [base / "SKILL.md", base / "references" / "project" / "AGENTS.md"]
    existing = [str(p) for p in candidates if p.is_file()]
    print(json.dumps({"passed": bool(existing), "skill_files": existing}, ensure_ascii=False, indent=2))
    return 0 if existing else 1


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    _configure_stdout()
    if not argv or argv[0] in {"-h", "--help", "help"}:
        print(USAGE)
        return 0

    command, rest = argv[0], argv[1:]
    if command == "version":
        print(f"navalart {navalart.__version__}  (kit: {_kit.scripts_dir()})")
        return 0
    if command == "doctor":
        return _doctor()
    if command == "sample":
        return _sample(rest)
    if command == "skill":
        return _skill()
    if command == "audit":
        return _kit.module("audit_na").cli(["inspect", *rest])
    if command == "compare":
        return _kit.module("audit_na").cli(["compare", *rest])
    if command == "publish":
        return _kit.module("publish_na").cli(rest)

    print(f"未知子命令: {command}\n", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
