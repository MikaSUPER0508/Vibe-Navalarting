import json
import os
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED,ZipFile

from session import CANDIDATE,GAME,HERE,INPUT,LIVE,NAME,OUT,read_full,sha

PREVIEWS=("V12_艏艉线型对照.png","V12_黄黑标与推进轴架.png")
REPORT="施里芬_V12_验收记录.md"


def write_new(path,digest):
    if path.exists():
        if sha(path)!=digest:
            raise FileExistsError(path)
        return
    pending=None
    try:
        with NamedTemporaryFile(dir=path.parent,suffix=".pending",delete=False) as f:
            pending=Path(f.name)
            f.write(CANDIDATE.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        assert sha(pending)==digest
        # On Windows, rename does not overwrite an existing file.
        os.rename(pending,path)
        pending=None
    finally:
        if pending:
            pending.unlink(missing_ok=True)


def report(plan,test):
    aft=plan["stern"]
    bow=plan["bow"]
    g=test["geometry"]
    marks=test["marks_rebuilt"]
    r=test["ring_contacts"]
    min_h=min(d["new_m"] for d in test["shaft_supports"])
    lines=[
        "# 施里芬 V12 艏艉光顺与推进轴架接合",
        "",
        f"以刚保存的 V11 为底稿。游戏存档 《{NAME}》实读 **{test['parts']:,} 件**，限额为 **2,500 件**。",
        "",
        "## 绿标艉线和末端上翘",
        "",
        f"- 共处理 {marks['green']} 件绿标。艉部收束取共用截面，纵向控制站由 {aft['old_vertical_stations']} 道减到 {aft['new_vertical_stations']} 道。",
        "- 艉缘从既有甲板交接处平缓抬升，末端顺接竖向外板。锚口周边直接接入现有整件环口。",
        "",
        "## 黄标和黑标过渡",
        "",
        f"- {marks['yellow']} 件黄标与 {marks['black']} 件黑标均重排了过渡截面。黄标两区最长新板段 {plan['yellow']['max_new_span_m']:.2f} 米。",
        "",
        "## 圆艏实心六面体",
        "",
        f"- {marks['red']} 件红标纳入实心艏段。艏区外壳由 {bow['removed_hull']} 件改为 {bow['solid_count']} 件全宽六面体。",
        "- 参考 Schlachtschiff H 和 KMS Württemberg 的分层全宽实体及渐收艏端，圆收曲线以施里芬自身的肩部、斜艏线和甲板线为依据。",
        "",
        "## 舷侧锚窝及净空",
        "",
        f"- 对照 OBJ 凹部重新取口缘和槽底，双舷锚窝内环各向船内退 {plan['pockets'][0]['entrance_recess_extra_m']:.2f} 米。"
        f"环口与承托板最小隐藏咬合 {min(q['minimum_wall_overlap_mm'] for q in r):.1f} 毫米。",
        f"- 回读确认 {test['original_deck_opening_parts']} 个甲板出口及其关联零件与手改 V11 一致。"
        "三处锚道的中心线和半径 0.09 米处的 32 条平行探线均贯通。",
        "",
        "## 推进轴支架",
        "",
        f"- 八处根部均用实际壳面复核，其中六处悬空根部补接。根部端面各取 25 点，最小横向入壳余量 {min_h*100:.1f} 厘米。",
        "",
        "| 支架 | V11 根部最小横向余量 mm | V12 最小横向余量 mm |",
        "| ---: | ---: | ---: |",
    ]
    for q in test["shaft_supports"]:
        lines.append(f"| {q['instance']} | {q['old_m']*1000:.2f} | {q['new_m']*1000:.2f} |")
    lines+=["","## 每 10 米装甲接缝","",
             f"用最终零件的实际边线沿船长逐段比较，最大三维错位 **{test['armor_max_mm']:.3f} 毫米**。","",
             "| Z 起点 m | Z 终点 m | 左舷最大错位 mm | 右舷最大错位 mm | 样本 |",
             "| ---: | ---: | ---: | ---: | ---: |"]
    for q in test["armor_intervals"]:
        if q["points"]:
            lines.append(f"| {q['a']:.3f} | {q['b']:.3f} | {q['left_mm']:.3f} | {q['right_mm']:.3f} | {q['points']} |")
        else:
            lines.append(f"| {q['a']:.3f} | {q['b']:.3f} | — | — | 0 |")
    lines+=["","## 701 朝向、吸附与勾边","",
             f"全船 {g['701_total']} 件 701 均回读验证 ABCD 面朝舰艏。施工共点最大距离 {g['max_snap_mm']:.3f} 毫米。",
             "新艏甲板与艉翘段勾边均按同一顶线构造。游戏内光照、材质和碰撞待实测。",
             "",f"成品 SHA-256 {test['sha256']}",""]
    (OUT/REPORT).write_text("\n".join(lines), encoding="utf8")


def publish():
    check=json.loads((HERE/"verification.json").read_bytes())
    plan=json.loads((HERE/"build.json").read_bytes())
    digest=check["sha256"]
    assert digest==sha(CANDIDATE) and sha(INPUT)==sha(LIVE)==check["source_sha256"]
    assert all((HERE/n).stat().st_size>1024 for n in PREVIEWS)
    OUT.mkdir(parents=True,exist_ok=True)
    report(plan,check)
    artifact=OUT/NAME
    write_new(artifact,digest)
    for n in (*PREVIEWS,"verification.json"):
        shutil.copyfile(HERE/n,OUT/n)
    target=GAME/NAME
    write_new(target,digest)
    _,p,_,_=read_full(target)
    assert len(p)==check["parts"] and sha(target)==sha(artifact)==digest and sha(LIVE)==check["source_sha256"]
    info={"installed":str(target),"parts":len(p),"source_sha256":sha(INPUT),"sha256":digest}
    (OUT/"installation.json").write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding="utf8")
    stage=OUT/"施里芬_V12_阶段恢复包.zip"
    with ZipFile(stage,"w",ZIP_DEFLATED) as z:
        for n in (NAME,*PREVIEWS,REPORT,"verification.json","installation.json"):
            z.write(OUT/n,n)
        for src in (INPUT,HERE/"build.json",HERE/"markers.json",*HERE.glob("*.py")):
            z.write(src,"work/schlieffen_v12_fairing/"+src.name)
    with ZipFile(stage) as z:
        assert z.testzip() is None and z.read(NAME)==target.read_bytes()
    print(json.dumps(info,ensure_ascii=False,indent=2))


if __name__=="__main__":
    publish()