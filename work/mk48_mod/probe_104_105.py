import struct
import sys
from pathlib import Path

sys.path[:0] = [r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作\work\mk48_mod\deps"]
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

data = Path(r"D:\STEAM\steamapps\common\NavalArt\NavalArt_Data")
env = UnityPy.load(str(data / "resources.assets"))
f = env.file
gen = TypeTreeGenerator(f.unity_version)
gen.load_local_dll_folder(str(data / "Managed"))
node = gen.get_nodes_up("Assembly-CSharp.dll", "Weapon_Torpedo")
glb = UnityPy.load(str(data / "globalgamemanagers.assets")).file
scripts = {}
for pid, obj in glb.objects.items():
    if obj.type.name == "MonoScript":
        try:
            scripts[obj.read_typetree().get("m_ClassName")] = pid
        except Exception:
            pass

for part in (104, 105):
    root = None
    for pid, obj in f.objects.items():
        if obj.type.name == "GameObject":
            try:
                if obj.read().m_Name == str(part):
                    root = pid
                    break
            except Exception:
                pass
    if root is None:
        print(part, "missing")
        continue
    tree = f.objects[root].read_typetree()
    for comp in tree["m_Component"]:
        ref = comp["component"]
        if ref["m_FileID"]:
            continue
        obj = f.objects[ref["m_PathID"]]
        if obj.type.name != "MonoBehaviour":
            continue
        fid, pid2 = struct.unpack_from("<iq", obj.get_raw_data(), 16)
        src = glb.objects.get(pid2) if fid == 1 else None
        if src is None or src.type.name != "MonoScript":
            continue
        if src.read_typetree().get("m_ClassName") != "Weapon_Torpedo":
            continue
        t = obj.read_typetree(node)
        print(part, "root", root, "weapon", obj.path_id, {k: t[k] for k in (
            "rotateSpeed", "damage", "loadTime", "maxRange", "caliber", "cruiseHeight",
            "torpedoSpeed", "hasTurret")})
        raw = obj.get_raw_data()
        print("  raw len", len(raw), "tail", raw[180:220].hex())
