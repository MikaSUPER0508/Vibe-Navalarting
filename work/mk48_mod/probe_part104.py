import sys
from pathlib import Path

import UnityPy

game = Path(r"D:\STEAM\steamapps\common\NavalArt")
data = game / "NavalArt_Data"

env = UnityPy.load(str(data / "resources.assets"))
f = env.file
root_id = 31247
root = f.objects[root_id].read_typetree()
print("root name", root["m_Name"], "components", len(root["m_Component"]))
for c in root["m_Component"]:
    ptr = c["component"]
    if ptr["m_FileID"] != 0:
        print("  external component", ptr)
        continue
    o = f.objects.get(ptr["m_PathID"])
    if o is None:
        print("  missing", ptr)
        continue
    t = o.read_typetree()
    if o.type.name == "MonoBehaviour":
        script = t.get("m_Script", {})
        s = f.objects.get(script.get("m_PathID")) if script.get("m_FileID") == 0 else None
        cls = s.read_typetree().get("m_ClassName") if s else "?"
        print(f"  {o.type.name} {ptr['m_PathID']} script={cls}")
    else:
        name = t.get("m_Name", "")
        print(f"  {o.type.name} {ptr['m_PathID']} name={name}")

# sprites named p104 / 104
for pid, o in f.objects.items():
    if o.type.name != "Sprite":
        continue
    try:
        n = o.read().m_Name
    except Exception:
        continue
    if n in ("p104", "104"):
        print("sprite candidate", pid, n)
