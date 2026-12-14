import json
import os
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from common import CANDIDATE, GAME, HERE, INPUT, LIVE, NAME, OUT, V10, read_full, sha

IMAGE = "锚洞环口与内构剖面.png"
REPORT = "施里芬_V11_验收记录.md"


def install(path, digest):
    if path.exists():
        if sha(path) != digest:
            raise FileExistsError(path)
        return
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, suffix=".pending", delete=False) as f:
            temporary = Path(f.name)
            f.write(CANDIDATE.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        assert sha(temporary)==digest
        os.rename(temporary,path)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def report_text(report):
    u = report["underwater"]
    g = report["native_701"]
    w = min(x["minimum_wall_overlap_mm"] for x in report["ring_seats"])
    msg = [
        "# 施里芬 V11 水下中段与锚洞内构",
        "",
        f"存档《{NAME}》实读 **{report['pieces']:,} 件**。V10 为 {report['baseline_pieces']:,} 件。",
        "",
        "## 水下中段曲线",
        "",
        f"在 Z 约 −73.94 至 +63.35 米间合并曲率变化较小的外板，相关零件由 {u['parts_before']} 减至 {u['parts_after']} 件。",
        f"对比 V10 外表面，{u['probes']:,} 个样本最大半宽变化 **{u['max_m']*1000.:.1f} 毫米**。",
        f"改动区 {u['shared_edges']} 组共边最大错位 {u['edge_error_mm']:.3f} 毫米。",
        "",
        "## 进出口整件环口与内部结构",
        "",
        "双艏锚穴的承托槽底、艉锚口斜面和三处甲板口按源模型定位。"
        "三个舷外口及三个甲板口各用一件原版 1148 通孔件，三根内管也各为一件。",
        f"环口、过渡座与内管的连接采样均落在管壁内，最小隐蔽咬合为 **{w:.1f} 毫米**。",
        "三条通道的中心线和半径 0.15 米处各 32 条平行探线全部贯通。",
        "",
        "## 10 米装甲接缝",
        "",
        f"按成品世界坐标每 10 米分段并在段内加密抽查。双舷装甲带最大错位 **{report['armor_max_mm']:.3f} 毫米**。",
        "",
        "| Z 起点 m | Z 终点 m | 右舷最大错位 mm | 左舷最大错位 mm |",
        "| ---: | ---: | ---: | ---: |"
    ]
    for row in report["armor_10m"]["intervals"]:
        r = [f"{e:.3f}" if n else "—" for e,n in zip(row["max_mm"],row["samples"])]
        msg.append(f"| {row['from_z_m']:.3f} | {row['to_z_m']:.3f} | {r[0]} | {r[1]} |")
    msg += [
        "",
        "## 701 朝向与吸附",
        "",
        f"逐件复核 {g['701_total']:,} 件 701。ABCD 面均朝舰艏，共用顶点最大读回误差 {g['max_snap_mm']:.3f} 毫米。",
        "",
        "环口和内管采用原版通孔网格。游戏内的材质、光照和碰撞待实测。",
        "",
        f"成品 SHA-256 {report['final_sha256']}",
        ""
    ]
    return "\n".join(msg)


def main():
    report = json.loads((HERE/"verification.json").read_bytes())
    digest = report["final_sha256"]
    assert digest==sha(CANDIDATE) and report["baseline_sha256"]==sha(INPUT)==sha(LIVE)
    OUT.mkdir(parents=True,exist_ok=True)
    assert (HERE/IMAGE).stat().st_size>1024
    path = OUT/NAME
    if path.exists() and sha(path)!=digest:
        raise FileExistsError(path)
    shutil.copyfile(CANDIDATE,path)
    for name in (IMAGE,"verification.json"):
        shutil.copyfile(HERE/name,OUT/name)
    (OUT/REPORT).write_text(report_text(report),encoding="utf-8")
    target = GAME/NAME
    install(target,digest)
    assert sha(target)==sha(path)==digest and sha(LIVE)==report["baseline_sha256"]
    _, parts, _, _ = read_full(target)
    assert len(parts)==report["pieces"]
    info = {"new_save":str(target),"workspace_copy":str(path),"parts":len(parts),"sha256":digest}
    (OUT/"installation.json").write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding="utf-8")
    with ZipFile(OUT/"施里芬_V11_阶段恢复包.zip","w",ZIP_DEFLATED) as z:
        for name in (NAME,IMAGE,REPORT,"verification.json","installation.json"):
            z.write(OUT/name,name)
        for name in ("V10_Input.na","build.json","common.py","underwater.py","hawse.py","build.py",
                     "check.py","render_hawse.py","publish.py"):
            z.write(HERE/name,f"work/schlieffen_v11_hawse/{name}")
        z.write(V10/"build.json","work/schlieffen_v10_fair_hull/build.json")
    with ZipFile(OUT/"施里芬_V11_阶段恢复包.zip") as z:
        assert z.testzip() is None and z.read(NAME)==target.read_bytes()
    print(json.dumps(info,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()