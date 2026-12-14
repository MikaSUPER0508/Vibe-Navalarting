"""最小可运行的造船示例：生成 0 号与 701 号零件，写出 .na 并自检。

用法：
    python examples/build_demo_ship.py out.na

产物是一个 10 m 长的演示船体（两段 701 共享截面 + 一个 0 号烟囱）。
它展示的是「造船主线」的最短闭环：选件 -> 构造 -> 审计。
渲染用 `navalart render out.na --out previews`（需要 Blender）。
"""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import navalart


def section(z: float, half_width: float, y_bottom: float, y_top: float):
    """一个 701 截面：A(+x 上)、B(-x 上)、C(+x 下)、D(-x 下)（z 为站位）。

    项目约定：AB 在上、CD 在下；I II 在上，III IV 在下。
    """
    return [
        (half_width, y_top, z),
        (-half_width, y_top, z),
        (half_width, y_bottom, z),
        (-half_width, y_bottom, z),
    ]


def build(out_path: Path) -> dict:
    geometry = navalart.geometry()
    aft = section(0.0, 2.2, -1.2, 0.8)
    mid = section(5.0, 2.0, -1.1, 0.8)
    bow = section(10.0, 0.4, -0.6, 0.8)

    # 701 顶点顺序：ABCD 为前向面（a,b,c,d），I–IV 为对侧面（i,ii,iii,iv）。
    aft_part = geometry.make_vertex_hull(1, [*mid, *aft])   # mid 在前(+Z)，aft 在后
    bow_part = geometry.make_vertex_hull(2, [*bow, *mid])   # bow 在前(+Z)，mid 在后
    funnel = geometry.make_round_hull(
        3, (0.0, 0.8, 3.0), 0.5, (0.0, 3.2, 3.0), 0.35,
        color="2B2B2B", armor=20,
    )

    root = ET.Element("root")
    ship = ET.SubElement(root, "ship")
    ship.extend((aft_part, bow_part, funnel))

    with out_path.open("wb") as stream:
        ET.ElementTree(root).write(stream, encoding="utf-8", xml_declaration=True)

    return navalart.summary(out_path)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="输出 .na 路径（不能是已存在的文件）")
    args = parser.parse_args(argv)
    if args.out.exists():
        parser.error(f"输出文件已存在: {args.out}")
    report = build(args.out)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("passed") else 1


if __name__ == "__main__":
    sys.exit(main())
