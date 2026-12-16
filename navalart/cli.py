"""``navalart`` 命令行入口。

子命令是对上游脚本 CLI 的稳定封装，参数语义完全沿用上游约定：

    navalart audit   FILE                 # 审计单个 .na
    navalart compare BASE CANDIDATE       # 比对底稿与候选
    navalart publish --candidate ...      # 备份 + 原子替换现场存档
    navalart parts [--search 文本]        # 查原版构件索引
    navalart part 1669                    # 取单个构件详情
    navalart summary FILE                 # 陌生存档快速定向
    navalart verify FILE|DIR ...          # 验收闸门：结构+701朝向/体积+件数上限（支持批量）
    navalart loft OBJ OUT                 # OBJ 切站放样为 701 或 1669
    navalart batch verify PATH...         # 并行批量验收（多存档）
    navalart batch loft SRC OUT           # 并行批量放样（多 OBJ）
    navalart history [--ship NAME]        # 查看同舰迭代版本链
    navalart new-case SHIP VERSION        # 创建下一版迭代目录与 STATE.md
    navalart acceptance CANDIDATE         # 生成验收记录（离线结果 + 游戏内待测清单）
    navalart version-diff SHIP            # 相邻版本差异摘要
    navalart game info                    # 定位游戏核心文件（可选）
    navalart render FILE --out DIR        # Blender 离线渲染 0/701 几何（可选）
    navalart sim ap …                     # 装甲/穿深公式复算（离线）
    navalart sim torpedo …                # 鱼雷爆炸公式复算（离线）
    navalart doctor                       # 环境自检
    navalart sample --out X.na [--preset minimal|seam701]
    navalart skill                        # 打印技能说明位置
    navalart version
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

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
                   [--skip-verify] [--forward X Y Z]
                   [--check-seams] [--check-livery] [--check-cables] [--check-anchor-chain]
  navalart parts [--search TEXT] [--category CAT] [--purpose TEXT] [--limit N | --all]
  navalart part ID
  navalart summary FILE [--out REPORT.json]
  navalart verify PATH [PATH ...] [--forward X Y Z] [--max-parts N]
                  [--no-recursive] [--limit N] [--out REPORT.json]
                  [--check-seams] [--check-livery] [--check-cables] [--check-anchor-chain]
  navalart loft OBJ OUT [--stations N] [--mode 701|1669|both]
                  [--method uniform|adaptive|feature] [--tolerance M]
                  [--layers N] [--concave] [--asymmetric] [--overwrite]
                  [--scale S] [--color HEX] [--armor N] [--gloss N]
  navalart place BASE OUT --id ID [--instance-id N] [--position X Y Z]
                  [--rotation X Y Z] [--scale X Y Z] [--color HEX] [--gloss G]
                  [--armor A] [--template SAVE] [--group NAME] [--overwrite]
  navalart batch verify PATH... [--workers N] [--out REPORT.json] [check flags]
  navalart batch loft SRC_DIR OUT_DIR [--workers N] [--pattern GLOB] [loft flags]
  navalart history [--ship NAME] [--out REPORT.json]
                   [--check]
  navalart new-case SHIP VERSION [--note TEXT] [--base TEXT] [--from DIR]
                       [--work-root work]
  navalart acceptance CANDIDATE [--base BASE] [--out DIR] [--max-parts N]
                       [--game-tested NOTE] [--game-check NAME ...] [--note TEXT]
                       [--evidence FILE ...]
  navalart version-diff SHIP [--from NAME] [--to NAME] [--saves]
                       [--out REPORT.json] [--markdown REPORT.md]
  navalart game info [--install PATH] [--hash]
  navalart render FILE --out DIR [--views-json FILE] [--prefix NAME]
                   [--save-blend] [--blender PATH]
  navalart sim ap --penetration MM --thickness MM [--angle DEG] [--caliber MM]
                  [--mass KG --caliber MM --speed MPS [--k FACTOR]]
  navalart sim torpedo --damage D [--distance M] [--armor MM]
  navalart doctor
  navalart sample --out FILE.na [--preset minimal|seam701|freeform1669]
  navalart skill
  navalart version

约定:
  * 所有审计/比对结果以 JSON 输出，passed 字段是唯一判据。
  * 退出码: 0 通过 / 1 审计失败 / 2 用法错误 / 3 查询对象不存在。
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
    parser.add_argument("--preset", default="minimal", choices=sorted(navalart.SAMPLE_PRESETS),
                        help="minimal=单个 0 号；seam701=两个 701 件共享截面")
    args = parser.parse_args(rest)
    target = navalart.sample_preset(args.preset, args.out)
    print(json.dumps({"passed": True, "preset": args.preset, "out": str(target)},
                     ensure_ascii=False, indent=2))
    return 0


def _parts(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart parts")
    parser.add_argument("--search", help="匹配原版 ID / 中英文名 / 用途 / 资源路径")
    parser.add_argument("--category", help="分类子串，例如 Hull、隐藏")
    parser.add_argument("--purpose", help="项目用途子串，例如 锚与系泊、栏杆、围板与挡浪结构")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--all", action="store_true", help="不限制返回条数")
    args = parser.parse_args(rest)
    result = navalart.parts.search(args.search, args.category, args.purpose,
                                   None if args.all else args.limit)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def _part(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart part")
    parser.add_argument("id", type=int)
    args = parser.parse_args(rest)
    record = navalart.parts.get(args.id)
    if record is None:
        print(json.dumps({"passed": False, "error": f"未找到构件 {args.id}"},
                         ensure_ascii=False, indent=2))
        return 3
    print(json.dumps({"passed": True, "item": record}, ensure_ascii=False, indent=2))
    return 0


def _summary(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart summary")
    parser.add_argument("file")
    parser.add_argument("--out")
    args = parser.parse_args(rest)
    try:
        report = navalart.summary(args.file)
    except Exception as exc:  # noqa: BLE001 - 与上游 CLI 一致：失败也要输出可判定 JSON
        report = {"passed": False, "errors": [f"{type(exc).__name__}: {exc}"],
                  "game_runtime_test": False}
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report.get("passed") else 1


def _verify(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart verify")
    parser.add_argument("paths", nargs="+", help=".na 文件或目录（目录默认递归）")
    parser.add_argument("--forward", nargs=3, type=float, default=[0.0, 0.0, 1.0],
                        metavar=("X", "Y", "Z"), help="朝向基准，默认 +Z")
    parser.add_argument("--max-parts", type=int)
    parser.add_argument("--no-recursive", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--out")
    parser.add_argument("--check-seams", action="store_true",
                        help="701 跨件顶点近邻检查（容差默认 0.001 m）")
    parser.add_argument("--seam-tolerance", type=float, default=0.001)
    parser.add_argument("--seam-band", type=float, default=0.005)
    parser.add_argument("--seam-allow-gap", type=float, default=0.0,
                        help="刻意预留的缝隙上限（米）：容差到该值之间不计失败")
    parser.add_argument("--check-livery", action="store_true",
                        help="薄片状 0/701 件必须 ignorePhysics=true")
    parser.add_argument("--livery-max-thickness", type=float, default=0.02)
    parser.add_argument("--livery-max-size", type=float, default=3.5)
    parser.add_argument("--livery-min-y", type=float, default=0.0,
                        help="只检查位置高于该值的零件（默认 0，水线以上）")
    parser.add_argument("--livery-max-armor-0", type=float, default=5.0)
    parser.add_argument("--livery-max-armor-701", type=float, default=32.0)
    parser.add_argument("--livery-max-volume-0", type=float, default=0.125)
    parser.add_argument("--livery-max-volume-701", type=float, default=1.5)
    parser.add_argument("--check-cables", action="store_true",
                        help="细长 0/701 件疑似缆线（应改用 251 号件）")
    parser.add_argument("--cable-max-diameter", type=float, default=0.05)
    parser.add_argument("--cable-min-length", type=float, default=1.0)
    parser.add_argument("--check-anchor-chain", action="store_true",
                        help="疑似用 0/701 小件堆砌锚链（应改用原版链节件）")
    parser.add_argument("--anchor-chain-min-group", type=int, default=6)
    parser.add_argument("--anchor-chain-max-size", type=float, default=0.5)
    args = parser.parse_args(rest)

    report = navalart.verify.verify_paths(
        args.paths, forward=tuple(args.forward), max_parts=args.max_parts,
        recursive=not args.no_recursive, limit=args.limit,
        check_seams=args.check_seams, seam_tolerance=args.seam_tolerance,
        seam_band=args.seam_band, seam_allow_gap=args.seam_allow_gap,
        check_livery=args.check_livery,
        livery_max_thickness=args.livery_max_thickness,
        livery_max_size=args.livery_max_size,
        livery_min_y=args.livery_min_y,
        livery_max_armor_0=args.livery_max_armor_0,
        livery_max_armor_701=args.livery_max_armor_701,
        livery_max_volume_0=args.livery_max_volume_0,
        livery_max_volume_701=args.livery_max_volume_701,
        check_cables=args.check_cables,
        cable_max_diameter=args.cable_max_diameter,
        cable_min_length=args.cable_min_length,
        check_anchor_chain=args.check_anchor_chain,
        anchor_chain_min_group=args.anchor_chain_min_group,
        anchor_chain_max_size=args.anchor_chain_max_size,
    )
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report.get("passed") else 1


def _game(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart game")
    sub = parser.add_subparsers(dest="action", required=True)
    info = sub.add_parser("info", help="定位安装并列出核心文件")
    info.add_argument("--install", help="显式指定安装目录")
    info.add_argument("--hash", action="store_true", help="计算核心文件 SHA-256（较慢）")
    args = parser.parse_args(rest)

    report = navalart.game.info(args.install, hashes=args.hash)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("passed") else 1


def _loft(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart loft")
    parser.add_argument("obj")
    parser.add_argument("out")
    parser.add_argument("--stations", type=int, default=12)
    parser.add_argument("--mode", choices=["701", "1669", "both"], default="701")
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--color", default="717C83")
    parser.add_argument("--armor", type=float, default=20)
    parser.add_argument("--gloss", type=float, default=0)
    parser.add_argument("--method", choices=["uniform", "adaptive", "feature"], default="uniform")
    parser.add_argument("--tolerance", type=float, default=0.02)
    parser.add_argument("--layers", type=int, default=1,
                        help="竖直分层数（多层 701 / 1669 逼近曲面）")
    parser.add_argument("--concave", action="store_true",
                        help="直接用真实网格交线求宽，保留内倾/凹颈等凹特征")
    parser.add_argument("--asymmetric", action="store_true",
                        help="保留非对称 X 范围（适合舰桥/岛式上层建筑）")
    parser.add_argument("--overwrite", action="store_true",
                        help="允许覆盖已存在的输出 .na 文件")
    args = parser.parse_args(rest)
    try:
        report = navalart.loft.build_from_obj(
            args.obj, args.out, stations=args.stations, mode=args.mode,
            scale=args.scale, color=args.color, armor=args.armor, gloss=args.gloss,
            method=args.method, tolerance=args.tolerance,
            layers=args.layers, overwrite=args.overwrite,
            asymmetric=args.asymmetric, concave=args.concave,
        )
    except Exception as exc:  # noqa: BLE001 - 保持 JSON 输出约定
        print(json.dumps({"passed": False, "errors": [f"{type(exc).__name__}: {exc}"]},
                         ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("passed") else 1


def _batch(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart batch")
    sub = parser.add_subparsers(dest="action", required=True)

    verify_parser = sub.add_parser("verify", help="并行批量验收")
    verify_parser.add_argument("paths", nargs="+")
    verify_parser.add_argument("--workers", type=int)
    verify_parser.add_argument("--max-parts", type=int)
    verify_parser.add_argument("--no-recursive", action="store_true")
    verify_parser.add_argument("--limit", type=int)
    verify_parser.add_argument("--check-seams", action="store_true")
    verify_parser.add_argument("--check-livery", action="store_true")
    verify_parser.add_argument("--check-cables", action="store_true")
    verify_parser.add_argument("--check-anchor-chain", action="store_true")
    verify_parser.add_argument("--out")

    loft_parser = sub.add_parser("loft", help="并行批量放样")
    loft_parser.add_argument("src")
    loft_parser.add_argument("out")
    loft_parser.add_argument("--workers", type=int)
    loft_parser.add_argument("--pattern", default="*.obj")
    loft_parser.add_argument("--stations", type=int, default=12)
    loft_parser.add_argument("--mode", choices=["701", "1669", "both"], default="701")
    loft_parser.add_argument("--method", choices=["uniform", "adaptive", "feature"], default="uniform")
    loft_parser.add_argument("--tolerance", type=float, default=0.02)
    loft_parser.add_argument("--layers", type=int, default=1)
    loft_parser.add_argument("--concave", action="store_true")
    loft_parser.add_argument("--asymmetric", action="store_true")
    loft_parser.add_argument("--scale", type=float, default=1.0)
    loft_parser.add_argument("--out-file")

    args = parser.parse_args(rest)
    if args.action == "verify":
        report = navalart.batch.verify_many(
            args.paths, workers=args.workers, recursive=not args.no_recursive,
            limit=args.limit, max_parts=args.max_parts,
            check_seams=args.check_seams, check_livery=args.check_livery,
            check_cables=args.check_cables, check_anchor_chain=args.check_anchor_chain,
        )
    else:
        report = navalart.batch.loft_many(
            args.src, args.out, pattern=args.pattern, workers=args.workers,
            stations=args.stations, mode=args.mode, method=args.method,
            tolerance=args.tolerance, scale=args.scale,
            layers=args.layers, concave=args.concave, asymmetric=args.asymmetric,
        )
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out_file if args.action == "loft" else args.out:
        target = args.out_file if args.action == "loft" else args.out
        Path(target).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report.get("passed") else 1


def _history(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart history")
    parser.add_argument("--ship")
    parser.add_argument("--out")
    parser.add_argument("--check", action="store_true", help="版本链完整性检查")
    args = parser.parse_args(rest)
    if args.check:
        report = navalart.history.check()
    else:
        report = navalart.history.history(ship=args.ship)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report.get("passed", True) else 1


def _new_case(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart new-case")
    parser.add_argument("ship")
    parser.add_argument("version", type=int)
    parser.add_argument("--note", default="")
    parser.add_argument("--base", default="")
    parser.add_argument("--from", dest="copy_from", default=None)
    parser.add_argument("--work-root", default="work")
    args = parser.parse_args(rest)
    try:
        report = navalart.history.new_case(
            args.ship, args.version, note=args.note, base=args.base,
            copy_from=args.copy_from, work_root=args.work_root,
        )
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"passed": False, "errors": [f"{type(exc).__name__}: {exc}"]},
                         ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("passed", True) else 1


def _acceptance(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart acceptance")
    parser.add_argument("candidate")
    parser.add_argument("--base")
    parser.add_argument("--out")
    parser.add_argument("--max-parts", type=int)
    parser.add_argument("--game-tested", help="人类在游戏内实测后的结论记录")
    parser.add_argument("--game-check", action="append", default=[],
                        help="按项标记已实测通过的游戏检查（可重复，支持子串匹配如 '加载'、'浮力'）")
    parser.add_argument("--note", default="")
    parser.add_argument("--evidence", action="append", default=[],
                        help="游戏内实测证据（截图/日志等），复制进 acceptance/evidence 并记哈希")
    args = parser.parse_args(rest)
    try:
        record = navalart.acceptance.acceptance(
            args.candidate, base=args.base, out_dir=args.out,
            max_parts=args.max_parts, game_tested=args.game_tested, note=args.note,
            evidence=args.evidence, game_passed_checks=args.game_check,
        )
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"passed": False, "errors": [f"{type(exc).__name__}: {exc}"]},
                         ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({k: record.get(k) for k in
                      ("passed", "sha256", "parts", "type_counts", "offline",
                       "compare", "game_runtime_test", "game_test_note", "files")},
                     ensure_ascii=False, indent=2))
    return 0 if record.get("passed") else 1


def _version_diff(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart version-diff")
    parser.add_argument("ship", nargs="?")
    parser.add_argument("--from", dest="from_name")
    parser.add_argument("--to", dest="to_name")
    parser.add_argument("--saves", action="store_true", help="比较两侧同名 .na 存档")
    parser.add_argument("--out")
    parser.add_argument("--markdown")
    args = parser.parse_args(rest)
    try:
        report = navalart.history.diff_versions(
            args.ship, from_name=args.from_name, to_name=args.to_name,
            include_saves=args.saves,
        )
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"passed": False, "errors": [f"{type(exc).__name__}: {exc}"]},
                         ensure_ascii=False, indent=2))
        return 1
    if args.markdown:
        Path(args.markdown).write_text(navalart.history.render_diff_markdown(report), encoding="utf-8")
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


def _place(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart place")
    parser.add_argument("base")
    parser.add_argument("out")
    parser.add_argument("--id", dest="part_id", type=int, required=True)
    parser.add_argument("--instance-id", type=int, default=None,
                        help="零件实例号（省略时自动分配为当前最大值 + 1）")
    parser.add_argument("--position", nargs=3, type=float, default=[0.0, 0.0, 0.0])
    parser.add_argument("--rotation", nargs=3, type=float, default=[0.0, 0.0, 0.0])
    parser.add_argument("--scale", nargs=3, type=float, default=[1.0, 1.0, 1.0])
    parser.add_argument("--color", default="717C83")
    parser.add_argument("--gloss", type=float, default=0)
    parser.add_argument("--armor", type=float)
    parser.add_argument("--template", help="从该存档取同型号样件作为模板（保留功能字段）")
    parser.add_argument("--group", help="可选：把新件加入指定名称的编组")
    parser.add_argument("--overwrite", action="store_true", help="允许覆盖已存在的输出文件")
    args = parser.parse_args(rest)
    try:
        resolved_id = (
            navalart.stock.next_instance_id(args.base)
            if args.instance_id is None else args.instance_id
        )
        path = navalart.stock.place(
            args.base, args.out, args.part_id, resolved_id,
            position=tuple(args.position), rotation=tuple(args.rotation),
            scale=tuple(args.scale), color=args.color, gloss=args.gloss,
            armor=args.armor, template=args.template,
            group=args.group, overwrite=args.overwrite,
        )
        summary = navalart.summary(path)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"passed": False, "errors": [f"{type(exc).__name__}: {exc}"]},
                         ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({
        "passed": summary.get("passed", False),
        "out": str(path),
        "part_id": args.part_id,
        "instance_id": resolved_id,
        "parts": summary.get("parts"),
        "type_counts": summary.get("type_counts"),
        "game_runtime_test": False,
    }, ensure_ascii=False, indent=2))
    return 0 if summary.get("passed") else 1


def _render(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart render")
    parser.add_argument("file")
    parser.add_argument("--out", required=True, help="预览图输出目录")
    parser.add_argument("--views-json")
    parser.add_argument("--prefix", default="view")
    parser.add_argument("--save-blend", action="store_true")
    parser.add_argument("--blender", help="显式指定 blender 可执行文件")
    args = parser.parse_args(rest)
    report = navalart.render.render(
        args.file, args.out, views_json=args.views_json, prefix=args.prefix,
        save_blend=args.save_blend, blender=args.blender,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("passed") else 1


def _sim(rest: list[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="navalart sim")
    sub = parser.add_subparsers(dest="kind", required=True)

    ap = sub.add_parser("ap", help="装甲与穿深复算")
    ap.add_argument("--penetration", type=float, help="初始穿深 (mm)")
    ap.add_argument("--mass", type=float, help="弹重 (kg)")
    ap.add_argument("--caliber", type=float, help="口径 (mm)")
    ap.add_argument("--speed", type=float, help="弹速 (m/s)")
    ap.add_argument("--k", type=float, default=1.0, help="炮塔穿深系数")
    ap.add_argument("--thickness", type=float, required=True, help="标称装甲 (mm)")
    ap.add_argument("--angle", type=float, default=0.0, help="入射角，自法线计 (度)")

    tor = sub.add_parser("torpedo", help="鱼雷爆炸复算")
    tor.add_argument("--damage", type=float, required=True, help="爆炸伤害基准 D")
    tor.add_argument("--distance", type=float, help="距爆心距离 (m)")
    tor.add_argument("--armor", type=float, help="途经装甲 (mm)")

    args = parser.parse_args(rest)

    if args.kind == "ap":
        if args.penetration is None:
            if None in (args.mass, args.caliber, args.speed):
                print(json.dumps({"passed": False, "errors": ["需提供 --penetration，或同时提供 --mass --caliber --speed"]},
                                 ensure_ascii=False, indent=2))
                return 2
            penetration = navalart.sim.ap_penetration_mm(args.mass, args.caliber, args.speed, args.k)
        else:
            penetration = args.penetration
        effective = navalart.sim.effective_armor_mm(args.thickness, args.angle)
        after = navalart.sim.ap_after_armor(penetration, effective)
        report = {
            "passed": True,
            "effective_armor_mm": effective,
            "penetration_mm": penetration,
            **after,
            "fuse": navalart.sim.ap_fuse(args.caliber, effective) if args.caliber else None,
            "game_runtime_test": False,
        }
    else:
        radius = navalart.sim.torpedo_radius_m(args.damage)
        report = {
            "passed": True,
            "radius_m": radius,
            "game_runtime_test": False,
        }
        if args.distance is not None:
            weight = navalart.sim.explosion_weight(args.distance, radius)
            report["weight"] = weight
            report["module_damage"] = navalart.sim.module_damage(args.damage, args.distance, radius)
        if args.armor is not None:
            report["armor_decay_remaining"] = navalart.sim.torpedo_armor_decay(args.damage, args.armor)
            report["overmatch_remaining"] = navalart.sim.explosion_overmatch_remaining(args.damage, args.armor)

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def _skill() -> int:
    base = _kit.scripts_dir().parent
    candidates = [base / "SKILL.md", base / "references" / "project" / "AGENTS.md"]
    existing = [str(p) for p in candidates if p.is_file()]
    print(json.dumps({"passed": bool(existing), "skill_files": existing}, ensure_ascii=False, indent=2))
    return 0 if existing else 1


def _publish(rest: list[str]) -> int:
    import argparse

    if any(flag in rest for flag in ("-h", "--help")):
        return _kit.module("publish_na").cli(rest)

    gate = argparse.ArgumentParser(add_help=False)
    gate.add_argument("--skip-verify", action="store_true")
    gate.add_argument("--forward", nargs=3, type=float, default=[0.0, 0.0, 1.0])
    gate.add_argument("--check-seams", action="store_true")
    gate.add_argument("--check-livery", action="store_true")
    gate.add_argument("--check-cables", action="store_true")
    gate.add_argument("--check-anchor-chain", action="store_true")
    gate_args, remaining = gate.parse_known_args(rest)

    if not gate_args.skip_verify:
        peek = argparse.ArgumentParser(add_help=False)
        peek.add_argument("--candidate")
        peek_args, _ = peek.parse_known_args(remaining)
        if peek_args.candidate:
            vrep = navalart.verify.verify_file(
                peek_args.candidate,
                forward=tuple(gate_args.forward),
                check_seams=gate_args.check_seams,
                check_livery=gate_args.check_livery,
                check_cables=gate_args.check_cables,
                check_anchor_chain=gate_args.check_anchor_chain,
            )
            if not vrep.get("passed"):
                print(json.dumps({
                    "passed": False,
                    "errors": ["Candidate failed verify gate"] + list(vrep.get("errors", [])),
                    "verify": vrep,
                    "game_runtime_test": False,
                }, ensure_ascii=False, indent=2))
                return 1
    return _kit.module("publish_na").cli(remaining)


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
    if command == "parts":
        return _parts(rest)
    if command == "part":
        return _part(rest)
    if command == "summary":
        return _summary(rest)
    if command == "verify":
        return _verify(rest)
    if command == "game":
        return _game(rest)
    if command == "loft":
        return _loft(rest)
    if command == "batch":
        return _batch(rest)
    if command == "history":
        return _history(rest)
    if command == "new-case":
        return _new_case(rest)
    if command == "acceptance":
        return _acceptance(rest)
    if command == "version-diff":
        return _version_diff(rest)
    if command == "place":
        return _place(rest)
    if command == "render":
        return _render(rest)
    if command == "sim":
        return _sim(rest)
    if command == "skill":
        return _skill()
    if command == "audit":
        return _kit.module("audit_na").cli(["inspect", *rest])
    if command == "compare":
        return _kit.module("audit_na").cli(["compare", *rest])
    if command == "publish":
        return _publish(rest)

    print(f"未知子命令: {command}\n", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
