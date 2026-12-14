import sys
from pathlib import Path

game = Path(r"D:\STEAM\steamapps\common\NavalArt")
data = game / "NavalArt_Data"

import UnityPy

env = UnityPy.load(str(data / "resources.assets"))
f = env.file
print("objects:", len(f.objects), "version", f.unity_version)

old = {29721: "root", 207862: "weapon", 14200: "icon", 4321: "texture", 12125: "audio",
       79352: "t79352", 106608: "t106608", 93655: "t93655", 110992: "t110992",
       112428: "t112428", 73870: "t73870", 39121: "t39121", 64779: "t64779",
       70949: "t70949", 6590: "t6590", 1028: "t1028", 11404: "t11404", 11332: "t11332"}
for pid, label in old.items():
    obj = f.objects.get(pid)
    if obj is None:
        print(f"MISSING {label} {pid}")
        continue
    try:
        name = obj.read().m_Name
    except Exception as e:
        name = f"<{e}>"
    print(f"{label:10s} {pid:8d} {obj.type.name:16s} name={name}")

# find object whose name is exactly '104'
hits = []
for pid, obj in f.objects.items():
    if obj.type.name not in ("GameObject", "MonoBehaviour"):
        continue
    try:
        if obj.read().m_Name == "104":
            hits.append((pid, obj.type.name))
    except Exception:
        pass
print("name=='104' hits:", hits)
