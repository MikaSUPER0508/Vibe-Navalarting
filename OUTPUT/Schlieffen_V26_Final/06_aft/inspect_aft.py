import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, r"C:\Users\11596\.codex\skills\navalart-native-shipwright\scripts")
from audit_na import load_model
from native_geometry import mesh

BASE = Path(r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作\OUTPUT\Schlieffen_V26_Final")
m25 = load_model(BASE / "Schlieffen_V25.na")

print("=== 1. EXISTING STOCK STAIRS 318 IN V25 (reference orientation & scale) ===")
for iid, p in sorted(m25.parts.items()):
    if p.get("id") in ("318", "1245", "794", "797"):
        pos = {k: p.find("position").get(k) for k in "xyz"}
        rot = {k: p.find("rotation").get(k) for k in "xyz"}
        scl = {k: p.find("scale").get(k) for k in "xyz"}
        print(f"  ref id={iid:6d} kind={p.get('id'):4s} pos={pos} rot={rot} scale={scl}")

print("\n=== 2. ALL PARTS AROUND AFT SWITCHBACK STAIRS (Z -35..-25, Y 7.5..13.5, |X| 3.5..6.5) ===")
for iid, p in sorted(m25.parts.items()):
    kind = p.get("id")
    if kind in ("701", "0"):
        v, _ = mesh(p)
        if v[:, 2].max() > -35 and v[:, 2].min() < -25 and v[:, 1].max() > 7.5 and v[:, 1].min() < 13.5 and np.abs(v[:, 0]).max() > 3.5:
            # Skip huge main hull/superstructure blocks
            if np.ptp(v[:, 2]) < 7.0 and np.ptp(v[:, 0]) < 4.0:
                print(f"  part id={iid:6d} kind={kind:3s} min={np.round(v.min(0),3).tolist()} max={np.round(v.max(0),3).tolist()}")
    else:
        pos = p.find("position")
        if pos is not None:
            px, py, pz = [float(pos.get(k)) for k in "xyz"]
            if -35 < pz < -25 and 7.5 < py < 13.5 and 3.5 < abs(px) < 6.5:
                rot = [float(p.find("rotation").get(k)) for k in "xyz"]
                scl = [float(p.find("scale").get(k)) for k in "xyz"]
                print(f"  stock id={iid:6d} kind={kind:4s} pos=({px:.3f},{py:.3f},{pz:.3f}) rot={np.round(rot,1).tolist()} scale={np.round(scl,3).tolist()}")

print("\n=== 3. AFT GUARD WALLS (42013..42040) VS UNDERLYING DECK EDGE ===")
for iid in range(42013, 42041, 2):
    v, _ = mesh(m25.parts[iid])
    bot = v[np.isclose(v[:, 1], 12.578, atol=0.01)]
    print(f"  guard {iid}: x=[{bot[:,0].min():.4f},{bot[:,0].max():.4f}] z=[{bot[:,2].min():.4f},{bot[:,2].max():.4f}]")

# Underlying aft deck slabs at Y=12.578..12.778, Z in -36..-19
print("  Underlying aft deck slabs (Y~12.58..12.78, Z -36..-19):")
for iid, p in sorted(m25.parts.items()):
    if p.get("id") == "701" and not (42013 <= iid <= 42040):
        v, _ = mesh(p)
        if v[:, 2].min() < -19 and v[:, 2].max() > -36 and 12.4 < v[:, 1].max() < 12.85 and np.ptp(v[:, 1]) < 0.5:
            print(f"    slab {iid:6d} hex={p.find('color').get('hex')} y=[{v[:,1].min():.3f},{v[:,1].max():.3f}] x=[{v[:,0].min():.4f},{v[:,0].max():.4f}] z=[{v[:,2].min():.4f},{v[:,2].max():.4f}]")
