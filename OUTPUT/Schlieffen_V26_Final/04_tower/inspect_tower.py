import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, r"C:\Users\11596\.codex\skills\navalart-native-shipwright\scripts")
from audit_na import load_model
from native_geometry import mesh

BASE = Path(r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作\OUTPUT\Schlieffen_V26_Final")
m25 = load_model(BASE / "Schlieffen_V25.na")

print("=== 1. PLATFORM #12021..12030 & YELLOW BULWARK #12077..12094 & BLUE CYL #62006/62007 ===")
for iid in [12021, 12022, 12023, 12024, 12025, 12026, 12027, 12028, 12029, 12030, 12077, 12079, 12080, 12082, 12085, 12088, 12089, 12092, 12093, 12094, 62006, 62007]:
    if iid in m25.parts:
        v, _ = mesh(m25.parts[iid])
        sv = v[v[:, 0] >= 0] if v[:, 0].max() > 0 else v
        top_v = sv[np.isclose(sv[:, 1], sv[:, 1].max(), atol=0.01)]
        bot_v = sv[np.isclose(sv[:, 1], sv[:, 1].min(), atol=0.01)]
        print(f"  id={iid:6d} kind={m25.parts[iid].get('id'):3s} y=[{v[:,1].min():.3f},{v[:,1].max():.3f}] x=[{v[:,0].min():.3f},{v[:,0].max():.3f}] z=[{v[:,2].min():.3f},{v[:,2].max():.3f}]")
        if iid in (12030, 12079, 12082, 12088, 12092, 12094):
            print(f"    top_stbd_xz={np.round(top_v[:,[0,2]], 4).tolist()}")

print("\n=== 2. TOWER BODY CROSS-SECTIONS AT RING BAND HEIGHTS (Y=17.3, 18.9, 20.5, 21.62, 24.6, 26.2) ===")
for iid in [62001, 30067, 30068, 30069, 12250, 12251, 12252, 12253, 12254, 12255, 12256, 12257]:
    if iid in m25.parts:
        v, _ = mesh(m25.parts[iid])
        print(f"  body id={iid:6d} kind={m25.parts[iid].get('id'):3s} min={np.round(v.min(0),3).tolist()} max={np.round(v.max(0),3).tolist()}")

print("\n=== 3. EXISTING STOCK RING 1515 & 1530 SAMPLES IN V25 (AND STOCK.NPZ) ===")
for iid, p in list(m25.parts.items()):
    if p.get("id") in ("1515", "1530"):
        pos = {k: p.find("position").get(k) for k in "xyz"}
        rot = {k: p.find("rotation").get(k) for k in "xyz"}
        scl = {k: p.find("scale").get(k) for k in "xyz"}
        print(f"  sample id={iid:6d} kind={p.get('id')} pos={pos} rot={rot} scale={scl} color={p.find('color').get('hex')}")
        if iid > 150245:
            break

# Also inspect stock.npz bounding boxes for 1515 & 1530
npz_p = Path(r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作\OUTPUT\Schlieffen_V26_Rework\05_funnels\stock.npz")
if npz_p.exists():
    d = np.load(npz_p)
    for k in d.files:
        arr = d[k]
        print(f"  stock.npz[{k}]: min={np.round(arr.min((0,1)), 4).tolist()} max={np.round(arr.max((0,1)), 4).tolist()}")
