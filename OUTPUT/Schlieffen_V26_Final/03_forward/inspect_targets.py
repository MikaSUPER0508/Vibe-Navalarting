import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, r"C:\Users\11596\.codex\skills\navalart-native-shipwright\scripts")
sys.path.insert(0, r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作\OUTPUT\Schlieffen_V26_Final")
from audit_na import load_model
from native_geometry import mesh
from source import load_source

BASE = Path(r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作\OUTPUT\Schlieffen_V26_Final")
m25 = load_model(BASE / "Schlieffen_V25.na")
src = load_source(BASE / "reference.obj", objects={"gsb038_schlieffen_1944_midfront_254"})
obj_tris = np.concatenate(list(src.values()))

print("=== 1. PIC 6: HINGE SHAFT 30165/30175 & SUBSTRUCTURE 11960..11964 VS PARAPET 30031..30035 ===")
for iid in [11955, 11956, 11957, 11960, 11961, 11962, 11964, 30031, 30032, 30033, 30034, 30035, 30165, 30175, 130038, 130041, 130046, 130047, 130050, 130055]:
    if iid in m25.parts:
        v, _ = mesh(m25.parts[iid])
        # print starboard/all corners for key walls
        print(f"  id={iid:6d} kind={m25.parts[iid].get('id'):3s} min={np.round(v.min(0),4).tolist()} max={np.round(v.max(0),4).tolist()}")

# Print exact starboard corners of 11962, 11964, 30031, 30033
for iid in [11961, 11962, 11964, 30031, 30033]:
    v, _ = mesh(m25.parts[iid])
    sv = v[v[:, 0] > 0]
    print(f"  stbd verts of {iid}:", np.round(sv, 4).tolist())

# Inspect OBJ around hinge shaft X in [6.5, 7.7], Y in [12.5, 16.5], Z in [38.5, 40.5]
m_hinge = (obj_tris[:, :, 0].max(1) > 6.5) & (obj_tris[:, :, 0].min(1) < 7.7) & (obj_tris[:, :, 1].max(1) > 12.5) & (obj_tris[:, :, 1].min(1) < 16.5) & (obj_tris[:, :, 2].max(1) > 38.5) & (obj_tris[:, :, 2].min(1) < 40.2)
ht = obj_tris[m_hinge].reshape(-1, 3)
print(f"  OBJ near hinge (Z 38.5..40.2, Y 12.5..16.5, X 6.5..7.7): pts={len(ht)}, min={np.round(ht.min(0),4).tolist() if len(ht) else []}, max={np.round(ht.max(0),4).tolist() if len(ht) else []}")

print("\n=== 2. PIC 2: IDENTIFY EXACT RADIAL WEDGE SEMICIRCULAR PROTRUSION ===")
# Check all parts where vertices look like radial sectors (one edge shorter than opposite, radiating around a center)
for label, ids in [
    ("Y=10.38 R-lobe", [12467, 12471, 12475, 12479, 12481, 12483, 12485, 12487, 62122, 62123, 62124, 62128, 62129, 62132]),
    ("Y=10.38 L-lobe", list(range(130007, 130029))),
    ("Y=24.78 front-lobe", [12248, 12249, 12496, 12497, 12498, 12499, 62230, 62231, 62233]),
    ("Y=27.78 front-lobe", [12347, 12348, 12349, 62249]),
    ("Y=22.38 front-lobe", [62008, 62009, 62010, 62011]),
]:
    pts = np.concatenate([mesh(m25.parts[i])[0] for i in ids if i in m25.parts])
    print(f"  {label:20s}: count={len(ids):2d} min={np.round(pts.min(0),3).tolist()} max={np.round(pts.max(0),3).tolist()}")

# Check if there is ANOTHER semicircular protrusion on bridge front (e.g. Y=17.25 or Y=19.98 or Y=24.8 or Y=15.2)
# Specifically look for ANY cluster of 701 parts with height ~0.15-0.25m forming an arc protruding toward +Z
for iid, p in sorted(m25.parts.items()):
    if p.get("id") == "701":
        v, _ = mesh(p)
        # Look for wedge right next to X=0 (x_min in [-0.05, 0.05], x_max in [0.2, 1.2], dy in [0.1, 0.3], z > 20)
        dy = float(np.ptp(v[:, 1]))
        if -0.05 <= v[:, 0].min() <= 0.05 and 0.15 <= v[:, 0].max() <= 1.2 and 0.08 <= dy <= 0.35 and v[:, 2].mean() > 15:
            print(f"  WEDGE CANDIDATE next to X=0: id={iid:6d} hex={p.find('color').get('hex')} min={np.round(v.min(0),3).tolist()} max={np.round(v.max(0),3).tolist()}")

print("\n=== 3. PIC 3: OBJ BOUNDARIES FOR 3-BAY SHIELD BOXES (X 5.2..6.8, Y 15.1..17.0, Z 32.8..38.5) ===")
m_box = (obj_tris[:, :, 0].mean(1) > 5.2) & (obj_tris[:, :, 0].mean(1) < 6.8) & (obj_tris[:, :, 1].mean(1) > 15.1) & (obj_tris[:, :, 1].mean(1) < 17.0) & (obj_tris[:, :, 2].mean(1) > 32.8) & (obj_tris[:, :, 2].mean(1) < 38.5)
bt = obj_tris[m_box].reshape(-1, 3)
print(f"  OBJ 3-bay box tris={m_box.sum()}, min={np.round(bt.min(0),4).tolist() if len(bt) else []}, max={np.round(bt.max(0),4).tolist() if len(bt) else []}")
# Check distinct Y levels and Z planes in bt
if len(bt):
    ys, yc = np.unique(np.round(bt[:, 1], 3), return_counts=True)
    print("  Top Y levels in OBJ 3-bay:", sorted(zip(ys, yc), key=lambda x: -x[1])[:12])
    zs, zc = np.unique(np.round(bt[:, 2], 3), return_counts=True)
    print("  Top Z planes in OBJ 3-bay:", sorted(zip(zs, zc), key=lambda x: -x[1])[:14])
    xs, xc = np.unique(np.round(bt[:, 0], 3), return_counts=True)
    print("  Top X planes in OBJ 3-bay:", sorted(zip(xs, xc), key=lambda x: -x[1])[:10])
