import json
import os
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from edit import CANDIDATE, FINAL_NAME, HERE, OUTPUT
from inspect_inputs import BASE, GAME, INPUT, load, sha

PREVIEWS = ["艉部竖板对照.png", "艏艉线型对照.png", "锚洞对照.png", "整船侧视与俯视.png"]
REPORT = "施里芬_V10_验收.md"


def write_report(report):
    intervals = report["armor_10m"]["intervals"]
    worst = max(max(r["max_mm"]) for r in intervals)
    count = sum(sum(r["samples"]) for r in intervals)
    geom = report["geometry"]
    mid = sum(report["midship_merge"].values())
    counter = report["counter"]
    lines = [
        "# 施里芬 V10 船体返工验收",
        "",
        f"成品存档为《{FINAL_NAME}》。实际共 **{report['parts']:,} 件**，上限为 **3,000 件**。",
        "",
        "## 艉部竖向分段和中段减件",
        "",
        f"- 艉区由 **482 件减至 {report['added_stern']} 件**。{counter['vertical_slabs']} 件竖向外板沿对应的甲板和水线切向分段，锚口附近局部开孔。"
        f"竖板外露面的两个原生三角面最大夹角为 {counter['max_triangle_angle_deg']:.2f}°。",
        f"- 中段合并 **{mid} 件**，包括船壳 42、勾边 40、甲板底板 20、甲板饰面 20。合板沿用原件的颜色、装甲、物理属性和编组。",
        "- 艏柱沿原模斜艏取斜截面，末端补曲率控制线。锚穴外板和艉部竖板均由八顶点闭合实体构成。",
        "",
        "## 每 10 米装甲接缝",
        "",
        f"以存档舰艏为 +Z。在整船范围内按世界坐标 10 米分段，艏艉余段独列。段内间距 0.10 米，并检查装甲带转折端点。"
        f"双舷共 {count:,} 次对照，五条接线最大外板错位 **{worst:.3f} mm**。",
        "",
        "| Z 起点 m | Z 终点 m | 右舷最大错位 mm | 左舷最大错位 mm | 双舷样本数 |",
        "| ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in intervals:
        right, left = row["max_mm"]
        a, b = row["from_z_m"], row["to_z_m"]
        rc, lc = row["samples"]
        r = f"{right:.3f}" if rc else "—"
        l = f"{left:.3f}" if lc else "—"
        lines.append(f"| {a:.3f} | {b:.3f} | {r} | {l} | {rc+lc} |")
    lines.extend([
        "",
        "有数值的区间包含四层装甲带接缝。前端余段已升入装甲带之上的艏柱。",
        "",
        "## 甲板与勾边",
        "",
    ])
    for zone, values in report["flush_deck_rim"].items():
        name = {"艏": "艏部", "艉": "艉部", "中段": "中段"}[zone]
        lines.append(f"- {name}双舷 {values['samples_both_sides']} 点，最大边界距离 {values['max_gap_mm']:.3f} mm。")
    lines.extend(["", "## 锚洞", ""])
    for opening in report["openings"]:
        radii = [float(r) for r, result in opening["radial_probes"].items() if result["blocked"] == 0]
        lines.append(f"- {opening['name']}锚洞贯通舷外与甲板口。离线中心线与半径 {max(radii):.2f} 米的 32 条平行探线均无阻挡。")
    lines.extend([
        "",
        "## 701 朝向与吸附",
        "",
        f"全船 {geom['701_total']:,} 件 701 逐件回读。ABCD 面均朝舰艏，且平均 Z 大于 I–IV 面。"
        f"{geom['shared_vertex_pairs']:,} 对施工共点的实际单精度最大距离为 {geom['max_snap_mm']:.3f} mm，项目容差 1 mm。",
        "",
        "## 几何依据",
        "",
        "- 以 V8 整合档为编辑底稿。OBJ 按 15 倍入米制存档。BLEND 的坐标映射为 X=x、Y=z、Z=133.31664−y。",
        "- OBJ 和 BLEND 的锚区 48 个关键点一一对应，最大距离约 0.015 mm。",
        "- Schlachtschiff H 的长截面外板和 KMS Württemberg 的跨舷船体、勾边接合用于构造参考。",
        "- 检查基于成品 XML 和离线几何。游戏内光照、材质和碰撞待实测。",
        "",
        f"成品 SHA-256 {report['ship_sha256']}",
        "",
    ])
    (OUTPUT / REPORT).write_text("\n".join(lines), encoding="utf-8")


def install(target, expected):
    if target.exists():
        if sha(target) != expected:
            raise FileExistsError(target)
        return
    pending = None
    try:
        with NamedTemporaryFile(dir=target.parent, suffix=".pending", delete=False) as stream:
            pending = Path(stream.name)
            stream.write(CANDIDATE.read_bytes())
            stream.flush()
            os.fsync(stream.fileno())
        if sha(pending) != expected:
            raise ValueError("temporary save was not copied correctly")
        # Windows rename fails if a user-created save appears at this path.
        os.rename(pending, target)
        pending = None
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)


def deliver():
    report = json.loads((HERE / "verification.json").read_bytes())
    build = json.loads((HERE / "build.json").read_bytes())
    expected = report["ship_sha256"]
    assert expected == sha(CANDIDATE) == build["final"]
    assert sha(BASE) == sha(INPUT) == build["baseline"]
    assert all((HERE / name).stat().st_size > 1024 for name in PREVIEWS)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    artifact = OUTPUT / FINAL_NAME
    if artifact.exists() and sha(artifact) != expected:
        raise FileExistsError(artifact)
    shutil.copyfile(CANDIDATE, artifact)
    target = GAME / FINAL_NAME
    install(target, expected)
    assert sha(BASE) == build["baseline"]
    assert sha(target) == sha(artifact) == expected
    _, parts, _, _ = load(target)
    assert len(parts) == report["parts"]
    for name in PREVIEWS + ["verification.json"]:
        shutil.copyfile(HERE / name, OUTPUT / name)
    write_report(report)
    installation = {"installed": str(target), "baseline": str(BASE), "baseline_sha256": sha(BASE),
                    "artifact": str(artifact), "sha256": expected, "parts": len(parts)}
    (OUTPUT / "installation.json").write_text(json.dumps(installation, ensure_ascii=False, indent=2), encoding="utf-8")
    recovery = OUTPUT / "施里芬_V10_阶段恢复包.zip"
    with ZipFile(recovery, "w", ZIP_DEFLATED) as z:
        for p in [artifact, OUTPUT / REPORT, OUTPUT / "installation.json", *[OUTPUT / name for name in PREVIEWS]]:
            z.write(p, p.name)
        for name in ["V8_Input.na", "inputs.json", "build.json", "verification.json",
                     "inspect_inputs.py", "inspect_blend.py", "edit.py", "loft.py", "stern.py",
                     "apertures.py", "build.py", "verify.py", "preview.py", "deliver.py"]:
            z.write(HERE / name, f"work/schlieffen_v10_fair_hull/{name}")
    with ZipFile(recovery) as z:
        assert z.testzip() is None
        assert z.read(FINAL_NAME) == target.read_bytes()
        assert z.read("work/schlieffen_v10_fair_hull/V8_Input.na") == INPUT.read_bytes()
    print(json.dumps(installation, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    deliver()
