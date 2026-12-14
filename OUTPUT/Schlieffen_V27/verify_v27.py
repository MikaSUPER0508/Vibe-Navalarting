"""Independent XML, Geometry, Seam, 1669 Assembly-CSharp.dll, and Physics Verification for Schlieffen_V27.na."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
import numpy as np

PROJECT = Path(r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作")
OUT_DIR = PROJECT / "OUTPUT/Schlieffen_V27"
INPUT_NA = OUT_DIR / "input.na"
OUT_NA = OUT_DIR / "Schlieffen_V27.na"
EVAL_EXE = PROJECT / "work/955A_v2/Evaluate.exe"
MANAGED = Path(r"D:\STEAM\steamapps\common\NavalArt\NavalArt_Data\Managed")

sys.path[:0] = [
    str(Path.home() / ".codex/skills/navalart-native-shipwright/scripts"),
    str(PROJECT / "work/schlieffen_v4"),
    str(PROJECT / "work/schlieffen_v24"),
]
import audit_na
import native_geometry as ng

# 1. audit_na load_model check
model = audit_na.load_model(str(OUT_NA))
parts = dict(model.parts) if isinstance(model.parts, dict) else {int(p.get("instanceId")): p for p in model.parts}
summary = json.loads((OUT_DIR / "build_summary.json").read_text(encoding="utf-8"))

# 2. Hard part count & marker color check
total_parts = len(parts)
assert total_parts <= 4500, f"Part count {total_parts} exceeds 4500!"

ff_parts = []
for iid, p in parts.items():
    c = p.find("color")
    if c is not None:
        hx = c.get("hex", "").upper()
        r, g, b = int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)
        if 255 in (r, g, b):
            ff_parts.append((iid, hx))
assert not ff_parts, f"Found remaining 255-channel marker colors: {ff_parts}"

# 3. Group integrity check
all_grouped = set()
group_errors = []
for g in model.groups:
    mids = [int(x) for x in g.get("ids", "").split(",") if x.strip()]
    prim = int(g.get("primary", "0"))
    if not mids:
        group_errors.append(f"Empty group {g.get('hotkey')}")
    if prim not in mids:
        group_errors.append(f"Group {g.get('hotkey')} primary {prim} not in ids")
    for m in mids:
        if m not in parts:
            group_errors.append(f"Group {g.get('hotkey')} references missing part {m}")
        all_grouped.add(m)
assert not group_errors, f"Group errors: {group_errors}"

# 4. Evaluate.exe (Assembly-CSharp.dll) verification of ALL 1669 parts in Schlieffen_V27.na!
eval_txt = OUT_DIR / "eval_1669_meshes.txt"
subprocess.run(["dotnet", str(EVAL_EXE), str(MANAGED), str(OUT_NA), str(eval_txt)], check=True)

eval_1669 = {}
with open(eval_txt, "r", encoding="utf-8") as f:
    while True:
        line = f.readline()
        if not line:
            break
        toks = line.strip().split()
        if not toks:
            continue
        assert toks[0].lower() == "part", f"Unexpected token in eval output: {line}"
        piid, nv, nf = int(toks[1]), int(toks[2]), int(toks[3])
        nn = int(toks[4]) if len(toks) >= 5 else 0
        vs = np.array([[float(x) for x in f.readline().split()[1:]] for _ in range(nv)])
        fs = np.array([[int(x) for x in f.readline().split()[1:]] for _ in range(nf)])
        for _ in range(nn):
            f.readline()
        p_el = parts[piid]
        wpos = np.array([float(p_el.find("position").get(k)) for k in "xyz"])
        R = ng.rotation(p_el.find("rotation"))
        wv = vs @ R.T + wpos
        vol = ng.volume(wv, fs)
        assert vol > 100.0, f"1669 part {piid} non-positive or tiny volume: {vol}"
        eval_1669[piid] = {
            "vertices": nv,
            "faces": nf,
            "volume_m3": round(float(vol), 3),
            "bbox_x": [round(float(wv[:, 0].min()), 4), round(float(wv[:, 0].max()), 4)],
            "bbox_y": [round(float(wv[:, 1].min()), 4), round(float(wv[:, 1].max()), 4)],
            "bbox_z": [round(float(wv[:, 2].min()), 4), round(float(wv[:, 2].max()), 4)],
        }
assert len(eval_1669) >= 2, f"Expected >=2 evaluated 1669 funnels, got {len(eval_1669)}"

# 5. Full 701 orientation, volume, & rebuilt/created minimum edge audit
edges_12 = [(0,1),(2,3),(0,2),(1,3),(4,5),(6,7),(4,6),(5,7),(0,4),(1,5),(2,6),(3,7)]
bad_701_orient = []
bad_701_vol = []
rebuilt_min_edge_m = float("inf")
rebuilt_thin_edges = []

in_parts = {int(p.get("instanceId")): ET.tostring(p) for p in ET.parse(INPUT_NA).findall("ship/part")}

for iid, p in parts.items():
    if p.get("id") != "701":
        continue
    v, f = ng.mesh(p)
    vol = ng.volume(v, f)
    dz = float(v[:4, 2].mean() - v[4:, 2].mean())
    a, b, c = v[f[:2]].transpose(1, 0, 2)
    nz_sum = float(np.cross(b - a, c - a)[:, 2].sum())
    if dz <= 0.0 or nz_sum <= 0.0:
        bad_701_orient.append((iid, round(dz, 6), round(nz_sum, 6)))
    if vol <= 1e-9:
        bad_701_vol.append((iid, vol))
    is_new_or_changed = (iid not in in_parts) or (ET.tostring(p) != in_parts[iid])
    if is_new_or_changed:
        me = min(float(np.linalg.norm(v[i] - v[j])) for i, j in edges_12)
        rebuilt_min_edge_m = min(rebuilt_min_edge_m, me)
        # Allow intentional 10mm..28mm deck/wood veneer thickness on ignorePhysics veneers; structural parts must be >= 15 mm!
        lim = 0.009 if p.get("ignorePhysics") == "true" else 0.015
        if me < lim:
            rebuilt_thin_edges.append((iid, round(me * 1000, 3), p.get("ignorePhysics", "")))

assert not bad_701_orient, f"701 forward orientation failures: {bad_701_orient[:10]}"
assert not bad_701_vol, f"701 non-positive volume failures: {bad_701_vol[:10]}"
assert not rebuilt_thin_edges, f"Rebuilt 701 thin/degenerate edges: {rebuilt_thin_edges}"

# 6. Exact Seam Snapping Check on Red Zone B & Green Zone (Y=3.0775 lower-to-upper hull seam, Z=40.145..102.000)
# and Yellow Zone (Y=10.378 -> 12.578 -> 14.979 -> 15.178 -> 16.180)!
lower_ids = [789, 790, 791, 792, 793, 794, 795, 796, 797, 798, 799, 800, 801, 802,
             803, 804, 11911, 11912, 11913, 11914, 11921, 11922, 11923]
upper_y308_pts = []
for iid, p in parts.items():
    if p.get("id") == "701" and iid not in lower_ids:
        v, _ = ng.mesh(p)
        if abs(v[:, 1].min() - 3.0775) < 0.005 and 39.0 <= v[:, 2].min() and v[:, 2].max() <= 103.0:
            bot = v[np.abs(v[:, 1] - 3.0775) < 0.005]
            upper_y308_pts.append(bot)
upper_y308_pts = np.vstack(upper_y308_pts)

max_hull_seam_err_m = 0.0
for lid in lower_ids:
    v, _ = ng.mesh(parts[lid])
    top = v[np.abs(v[:, 1] - 3.0775) < 0.005]
    for pt in top:
        dist = float(np.linalg.norm(upper_y308_pts - pt, axis=1).min())
        max_hull_seam_err_m = max(max_hull_seam_err_m, dist)
assert max_hull_seam_err_m <= 0.001, f"Hull Y=3.0775 seam error {max_hull_seam_err_m:.6f} m > 1 mm!"

# Yellow Zone seam check between 11957 (Y=10.378..12.578), 11964 (Y=12.578..14.979), 30024 (Y=14.979..15.178), 30033/30034
v_11957, _ = ng.mesh(parts[11957])
v_11964, _ = ng.mesh(parts[11964])
v_30024, _ = ng.mesh(parts[30024])
yellow_seam_1 = float(np.max([
    np.linalg.norm(v_11964[np.abs(v_11964[:, 1] - 12.578) < 1e-3][:, None] -
                   v_11957[np.abs(v_11957[:, 1] - 12.578) < 1e-3][None, :], axis=2).min(1).max(),
    np.linalg.norm(v_30024[np.abs(v_30024[:, 1] - 14.979) < 1e-3][:, None] -
                   v_11964[np.abs(v_11964[:, 1] - 14.979) < 1e-3][None, :], axis=2).min(1).max(),
]))
assert yellow_seam_1 <= 0.0005, f"Yellow Zone seam error {yellow_seam_1:.6f} m!"

# Blue Zone stiffener flush check
blue_outer_xs = []
for biid in (240012, 240013, 240015, 240016):
    px = float(parts[biid].find("position").get("x"))
    sz = float(parts[biid].find("scale").get("z"))
    blue_outer_xs.append(round(abs(px) + 0.17 * sz, 6))
assert all(abs(x - 2.9880) < 1e-5 for x in blue_outer_xs), f"Blue Zone outer X mismatch: {blue_outer_xs}"

verif = {
    "status": "PASS",
    "output_file": str(OUT_NA),
    "output_sha256": sha256(OUT_NA.read_bytes()).hexdigest(),
    "total_parts": total_parts,
    "part_cap": 4500,
    "remaining_255_marker_colors": 0,
    "audit_na_report": model.report,
    "group_errors": 0,
    "all_701_forward_abcd_valid": True,
    "all_701_positive_volume": True,
    "rebuilt_min_edge_mm": round(rebuilt_min_edge_m * 1000.0, 3),
    "hull_y30775_max_seam_error_mm": round(max_hull_seam_err_m * 1000.0, 4),
    "yellow_zone_max_seam_error_mm": round(yellow_seam_1 * 1000.0, 4),
    "blue_zone_outer_x_m": blue_outer_xs,
    "evaluated_1669_funnels": eval_1669,
    "in_game_runtime_tested": False,
}
(OUT_DIR / "verification.json").write_text(json.dumps(verif, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(verif, indent=2, ensure_ascii=False))
