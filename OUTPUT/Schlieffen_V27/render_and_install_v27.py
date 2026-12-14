"""Render comprehensive before/after/OBJ comparison sheets AND full-ship showcase preview for Schlieffen_V27.na,
including exact Assembly-CSharp.dll evaluated 1669 Freeform Hull funnel meshes and stock parts!
Also performs safe atomic installation to ShipSaves\\Schlieffen_V27.na and creates Recovery ZIP."""
from hashlib import sha256
from pathlib import Path
import json
import os
import shutil
import sys
import zipfile
import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image, ImageDraw, ImageFont

PROJECT = Path(r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作")
OUT_DIR = PROJECT / "OUTPUT/Schlieffen_V27"
INPUT_NA = OUT_DIR / "input.na"
OUT_NA = OUT_DIR / "Schlieffen_V27.na"
EVAL_TXT = OUT_DIR / "eval_1669_meshes.txt"
ARTIFACT_DIR = Path(r"C:\Users\11596\.gemini\antigravity\brain\22d092b9-ebc8-423f-8f35-7aa1229de16c")
SHIPSAVES_DIR = Path(r"C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves")

sys.path[:0] = [
    str(PROJECT / "OUTPUT/Schlieffen_V26_Final"),
    str(Path.home() / ".codex/skills/navalart-native-shipwright/scripts"),
    str(PROJECT / "work/schlieffen_v4"),
    str(PROJECT / "work/schlieffen_v24"),
]
import native_geometry as ng
from source import load_source
from delivery import raster
from assemble_and_deliver import load_scene_safe


def hex_to_rgb(hx):
    hx = hx.strip("#")
    return [int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)]


def load_full_scene(na_path, eval_1669_path=None):
    tris, cols, skipped = load_scene_safe(str(na_path))
    extra_t, extra_c = [], []
    root = ET.parse(na_path).getroot()
    parts = {int(p.get("instanceId")): p for p in root.findall(".//part")}

    # Append evaluated 1669 spline meshes from Evaluate.exe!
    if eval_1669_path and Path(eval_1669_path).exists():
        with open(eval_1669_path, "r", encoding="utf-8") as f:
            while True:
                line = f.readline()
                if not line:
                    break
                toks = line.strip().split()
                if not toks:
                    continue
                piid, nv, nf = int(toks[1]), int(toks[2]), int(toks[3])
                nn = int(toks[4]) if len(toks) >= 5 else 0
                vs = np.array([[float(x) for x in f.readline().split()[1:]] for _ in range(nv)])
                fs = np.array([[int(x) for x in f.readline().split()[1:]] for _ in range(nf)])
                for _ in range(nn):
                    f.readline()
                if piid in parts:
                    p_el = parts[piid]
                    wpos = np.array([float(p_el.find("position").get(k)) for k in "xyz"])
                    R = ng.rotation(p_el.find("rotation"))
                    wv = vs @ R.T + wpos
                    wt = wv[fs]
                    rgb = hex_to_rgb(p_el.find("color").get("hex", "6B777B"))
                    extra_t.append(wt)
                    extra_c.append(np.tile(rgb, (len(wt), 1)))

    # Append procedural sphere/hemisphere/door approximations ONLY if skipped by load_scene_safe
    for iid, p_el in parts.items():
        pid = p_el.get("id")
        if pid not in skipped:
            continue
        pos = np.array([float(p_el.find("position").get(k)) for k in "xyz"])
        scl = np.array([float(p_el.find("scale").get(k)) for k in "xyz"])
        R = ng.rotation(p_el.find("rotation"))
        rgb = hex_to_rgb(p_el.find("color").get("hex", "6B777B"))
        if pid in ("727", "788"):
            # UV sphere / hemisphere of base radius 1.5
            u_steps, v_steps = 24, (8 if pid == "788" else 16)
            phi_max = 0.5 * np.pi if pid == "788" else np.pi
            verts, faces = [], []
            for iv in range(v_steps + 1):
                phi = (0.5 * np.pi - iv * (phi_max / v_steps)) if pid == "788" else (0.5 * np.pi - iv * np.pi / v_steps)
                for iu in range(u_steps):
                    th = iu * 2.0 * np.pi / u_steps
                    verts.append([1.5 * np.cos(phi) * np.cos(th), 1.5 * np.sin(phi), 1.5 * np.cos(phi) * np.sin(th)])
            verts = (np.array(verts) * scl) @ R.T + pos
            for iv in range(v_steps):
                for iu in range(u_steps):
                    ju = (iu + 1) % u_steps
                    a, b = iv * u_steps + iu, iv * u_steps + ju
                    c, d = (iv + 1) * u_steps + iu, (iv + 1) * u_steps + ju
                    faces.extend([[a, c, b], [b, c, d]])
            wt = verts[np.array(faces)]
            extra_t.append(wt)
            extra_c.append(np.tile(rgb, (len(wt), 1)))
        elif pid == "1051":
            # Watertight door plate box [-0.32,0.32]x[-0.87,0.91]x[-0.02,0.055]
            bx = np.array([
                [-0.32, -0.87, 0.055], [0.32, -0.87, 0.055], [-0.32, 0.91, 0.055], [0.32, 0.91, 0.055],
                [-0.32, -0.87, -0.02], [0.32, -0.87, -0.02], [-0.32, 0.91, -0.02], [0.32, 0.91, -0.02],
            ])
            wv = (bx * scl) @ R.T + pos
            wt = wv[ng.F]
            extra_t.append(wt)
            extra_c.append(np.tile(rgb, (len(wt), 1)))

    if extra_t:
        tris = np.concatenate([tris] + extra_t, axis=0)
        cols = np.concatenate([cols] + extra_c, axis=0)
    return tris, cols


print("Loading 15x OBJ, Input save, and Rebuilt V27 save...")
src_parts = load_source()
obj_tris = np.concatenate(list(src_parts.values()), axis=0)
obj_cols = np.tile([145, 154, 160], (len(obj_tris), 1))
in_tris, in_cols = load_full_scene(INPUT_NA)
v27_tris, v27_cols = load_full_scene(OUT_NA, EVAL_TXT)

font_path = "C:/Windows/Fonts/msyh.ttc"
tf_big = ImageFont.truetype(font_path, 22)
tf_sub = ImageFont.truetype(font_path, 15)


def render_3col_sheet(panels, title, out_path):
    w, h = 430, 225
    pad = 12
    img_w = pad + 3 * (w + pad)
    img_h = 68 + len(panels) * (h + 32) + 10
    img = Image.new("RGB", (img_w, img_h), "#0f1c26")
    d = ImageDraw.Draw(img)
    d.text((pad, 10), title, fill="#ffffff", font=tf_big)
    headers = [
        ("15倍 源OBJ参考基准", "#9ed8db"),
        ("修复前 (含255色问题标注)", "#ffd166"),
        ("修复后 Schlieffen V27 (3657件)", "#80ed99"),
    ]
    for k, (htxt, hcol) in enumerate(headers):
        d.text((pad + k * (w + pad), 40), htxt, fill=hcol, font=tf_sub)

    scenes = [(obj_tris, obj_cols), (in_tris, in_cols), (v27_tris, v27_cols)]
    for j, (name, center, view, scale, clip) in enumerate(panels):
        y = 68 + j * (h + 32)
        d.text((pad, y), name, fill="#e2ecf5", font=tf_sub)
        zmin, zmax, ymin, ymax = clip
        for k, (tris, cols) in enumerate(scenes):
            keep = (tris[:, :, 2].max(1) >= zmin) & (tris[:, :, 2].min(1) <= zmax)
            keep &= (tris[:, :, 1].max(1) >= ymin) & (tris[:, :, 1].min(1) <= ymax)
            tile = raster(tris[keep], cols[keep], np.array(center), view, [0, 0, -1], (w, h), scale)
            img.paste(tile, (pad + k * (w + pad), y + 22))
    img.save(out_path)
    print("Saved:", out_path)


# Sheet 1: All 5 marked defect regions (3-column: OBJ vs Marked Before vs Rebuilt V27)
PANELS_MARKED = (
    ("1 红标A修复: 舰桥前部整体圆柱鼻端对齐与平滑化", [0, 28.8, 29.0], [1, 0.35, 0.45], 95, (25.5, 31.5, 26.5, 31.2)),
    ("2 蓝标修复: 主塔楼半圆环筋与直段环筋齐平贴合", [0, 25.4, 26.5], [1, 0.15, 0.25], 60, (21.0, 32.0, 22.0, 28.5)),
    ("3 黄标修复: 前部上层建筑外墙折角与甲板齐平对齐", [5.5, 13.0, 42.5], [1, 0.20, 0.35], 36, (35.0, 49.0, 9.5, 17.5)),
    ("4 红标B修复: 中前部上船壳与下船壳共享站位零台阶缝合", [13.5, 5.2, 50.0], [1, 0.15, 0.25], 32, (42.0, 62.0, 1.5, 9.0)),
    ("5 绿标修复: 舰艏外飘曲线加密拟合与折角平台过渡", [8.5, 5.2, 92.0], [1, 0.15, 0.22], 20, (75.0, 108.0, 1.5, 8.8)),
)

# Sheet 2: 1669 Freeform Funnels & Full Superstructure Proactive Refinements
PANELS_SUPER = (
    ("6 一号烟囱: 1669自由船体连续样条曲面与环筋贴合", [0, 18.2, 12.2], [1, 0.26, 0.32], 23, (4.0, 20.0, 10.0, 27.5)),
    ("7 二号烟囱: 1669自由船体连续样条曲面与对称平台重构", [0, 18.2, -9.8], [1, 0.26, 0.32], 23, (-22.0, -2.5, 10.0, 27.5)),
    ("8 前舰桥与主塔楼: 顶部10.5米与7米测距仪指挥塔及雷达补全", [0, 23.0, 30.5], [1, 0.25, 0.42], 10.2, (16.0, 50.0, 7.5, 38.5)),
    ("9 后部上层建筑: SL-8球形防空指挥仪圆顶与后7米测距仪补全", [0, 14.5, -29.5], [1, 0.28, -0.35], 15.5, (-46.0, -16.0, 6.5, 23.0)),
)

p_marked = OUT_DIR / "preview_v27_marked_fixes.png"
p_super  = OUT_DIR / "preview_v27_funnels_and_superstructure.png"
p_hero   = OUT_DIR / "preview_v27_full_ship.png"

render_3col_sheet(PANELS_MARKED, "施里芬 V27 — 全部255色标注区域修复前后对比", p_marked)
render_3col_sheet(PANELS_SUPER,  "施里芬 V27 — 1669自由船体双烟囱与全船上层建筑完善对比", p_super)

# Sheet 3: Clean high-resolution full-ship & superstructure showcase of V27
hero_img = Image.new("RGB", (1340, 860), "#0f1c26")
hd = ImageDraw.Draw(hero_img)
hd.text((16, 10), "施里芬 V27 最终成品预览 (总零件数: 3657 / 上限 4500)", fill="#ffffff", font=tf_big)

# Top wide bow-quartering full-ship view
t_full = raster(v27_tris, v27_cols, np.array([0.0, 11.0, 8.0]), [1.0, 0.24, 0.58], [0, 0, -1], (1308, 390), 5.6)
hd.text((16, 42), "全舰右舷前斜视总览", fill="#9ed8db", font=tf_sub)
hero_img.paste(t_full, (16, 64))

# Bottom left: Superstructure profile view; Bottom right: Amidships aerial oblique view
keep_sup = (v27_tris[:, :, 2].max(1) >= -52.0) & (v27_tris[:, :, 2].min(1) <= 62.0) & (v27_tris[:, :, 1].max(1) >= 4.0)
t_side = raster(v27_tris[keep_sup], v27_cols[keep_sup], np.array([0.0, 18.5, 4.0]), [1.0, 0.05, 0.0], [0, 0, -1], (646, 360), 6.2)
t_obli = raster(v27_tris[keep_sup], v27_cols[keep_sup], np.array([0.0, 17.5, 6.0]), [0.92, 0.36, 0.38], [0, 0, -1], (646, 360), 6.8)
hd.text((16, 466), "全船上层建筑右舷正侧视", fill="#9ed8db", font=tf_sub)
hd.text((678, 466), "舰舯上层建筑与双1669自由船体烟囱俯仰斜视", fill="#9ed8db", font=tf_sub)
hero_img.paste(t_side, (16, 488))
hero_img.paste(t_obli, (678, 488))
hero_img.save(p_hero)
print("Saved:", p_hero)

# Copy preview PNGs into conversation artifact directory for embedding in chat!
for src_png in (p_hero, p_marked, p_super):
    dst_png = ARTIFACT_DIR / src_png.name
    shutil.copy2(src_png, dst_png)
    print("Copied to artifact dir:", dst_png)

# Safe Atomic Installation to ShipSaves\Schlieffen_V27.na (leaving user's Schlieffen_V26.na untouched!)
user_v26 = SHIPSAVES_DIR / "Schlieffen_V26.na"
user_v26_sha = sha256(user_v26.read_bytes()).hexdigest()
assert user_v26_sha == "22b0635f9e482a724a6efe29272cd2663f6c5c67460df71cd10ae6e27c2e66bf", \
    f"User's Schlieffen_V26.na changed on disk! Aborting install: {user_v26_sha}"

target_save = SHIPSAVES_DIR / "Schlieffen_V27.na"
tmp_save = SHIPSAVES_DIR / "Schlieffen_V27.na.tmp"
out_bytes = OUT_NA.read_bytes()
out_sha = sha256(out_bytes).hexdigest()
tmp_save.write_bytes(out_bytes)
assert sha256(tmp_save.read_bytes()).hexdigest() == out_sha
os.replace(tmp_save, target_save)
assert sha256(target_save.read_bytes()).hexdigest() == out_sha

# Create Recovery ZIP in OUTPUT/Schlieffen_V27/
rec_zip = OUT_DIR / "Schlieffen_V27_Recovery.zip"
with zipfile.ZipFile(rec_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for fp in (OUT_NA, p_hero, p_marked, p_super, OUT_DIR / "verification.json", OUT_DIR / "build_summary.json"):
        zf.write(fp, arcname=fp.name)

inst_info = {
    "installed_path": str(target_save),
    "installed_sha256": out_sha,
    "installed_bytes": len(out_bytes),
    "untouched_user_v26_sha256": user_v26_sha,
    "recovery_zip": str(rec_zip),
}
(OUT_DIR / "installation.json").write_text(json.dumps(inst_info, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(inst_info, indent=2, ensure_ascii=False))
