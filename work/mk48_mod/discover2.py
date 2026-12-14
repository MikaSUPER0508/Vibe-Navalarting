import struct
import sys
from pathlib import Path

import UnityPy

game = Path(r"D:\STEAM\steamapps\common\NavalArt")
data = game / "NavalArt_Data"

res = UnityPy.load(str(data / "resources.assets")).file
glb = UnityPy.load(str(data / "globalgamemanagers.assets")).file
print("resources objects", len(res.objects), "globals", len(glb.objects))

# MonoScript class name -> path id (file that m_Script with fileID 1 points into)
scripts = {}
for pid, obj in glb.objects.items():
    if obj.type.name != "MonoScript":
        continue
    try:
        t = obj.read_typetree()
    except Exception:
        continue
    scripts[t.get("m_ClassName")] = pid
print("globals MonoScript count", len(scripts))
for name in ("Weapon_Torpedo", "PartAttribute", "Part_Dyk"):
    print("  ", name, scripts.get(name))

root_id = 31247
root = res.objects[root_id].read_typetree()
print("root", root["m_Name"])
for comp in root["m_Component"]:
    ptr = comp["component"]
    if ptr["m_FileID"] != 0:
        print("  external", ptr)
        continue
    o = res.objects[ptr["m_PathID"]]
    if o.type.name != "MonoBehaviour":
        print(f"  {o.type.name:14s} {ptr['m_PathID']}")
        continue
    raw = o.get_raw_data()
    file_id, path_id = struct.unpack_from("<iq", raw, 16)
    cls = "?"
    if file_id == 1:
        src = glb.objects.get(path_id)
        if src is not None and src.type.name == "MonoScript":
            cls = src.read_typetree().get("m_ClassName", "?")
    print(f"  MonoBehaviour {ptr['m_PathID']:8d} script=({file_id},{path_id}) class={cls} rawlen={len(raw)}")

# icon lookup
names = {}
for pid, obj in res.objects.items():
    if obj.type.name not in ("Sprite", "Texture2D"):
        continue
    try:
        n = obj.read().m_Name
    except Exception:
        continue
    names.setdefault((obj.type.name, n), []).append(pid)
for key in sorted(names):
    if key[1] in ("p104", "104", "p104_icon", "104_icon"):
        print("icon candidate", key, names[key])
print("sprite total", sum(1 for k in names if k[0] == "Sprite"))
