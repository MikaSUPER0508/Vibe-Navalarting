import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, r"C:\Users\11596\.codex\skills\navalart-native-shipwright\scripts")
from audit_na import load_model
from native_geometry import mesh

m25 = load_model(Path(r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作\OUTPUT\Schlieffen_V26_Final\Schlieffen_V25.na"))
found = []
for iid, p in sorted(m25.parts.items()):
    if p.get("id") in ("701", "0"):
        v, _ = mesh(p)
        if v[:, 2].max() > -35 and v[:, 2].min() < -27.5 and v[:, 1].max() > 8.0 and v[:, 1].min() < 12.8 and np.abs(v[:, 0]).min() > 3.5 and np.abs(v[:, 0]).max() < 6.2:
            if not (42013 <= iid <= 42084) and iid not in (9603, 9604, 9750, 9751, 9753, 9754):
                found.append((iid, p.get("id"), np.round(v.min(0), 3).tolist(), np.round(v.max(0), 3).tolist()))
print(f"Total handmade aft stair parts: {len(found)}")
if found:
    print("IDs:", [x[0] for x in found])
    for x in found[:12]:
        print(" ", x)
    print("  ...")
    for x in found[-8:]:
        print(" ", x)
# Compute exact bounding box of lower & upper flight on starboard side (X > 0)
lower_pts = np.concatenate([mesh(m25.parts[x[0]])[0] for x in found if x[2][0] > 0 and x[2][1] < 10.35]) if found else np.zeros((1,3))
upper_pts = np.concatenate([mesh(m25.parts[x[0]])[0] for x in found if x[2][0] > 0 and x[2][1] >= 10.35]) if found else np.zeros((1,3))
print("Stbd lower flight bbox:", np.round(lower_pts.min(0), 3).tolist(), "->", np.round(lower_pts.max(0), 3).tolist())
print("Stbd upper flight bbox:", np.round(upper_pts.min(0), 3).tolist(), "->", np.round(upper_pts.max(0), 3).tolist())
