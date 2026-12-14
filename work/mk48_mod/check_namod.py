import sys
from pathlib import Path

sys.path[:0] = [r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作\work\mk48_mod\deps"]
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

game = Path(r"D:\STEAM\steamapps\common\NavalArt")
managed = game / "NavalArt_Data" / "Managed"
print("NAModToolCore exists:", (managed / "NAModToolCore.dll").exists())
print("Assembly-CSharp exists:", (managed / "Assembly-CSharp.dll").exists())

gen = TypeTreeGenerator("2021.3.34f1")
gen.load_local_dll_folder(str(managed))
for dll, cls in [("NAModToolCore.dll", "PartAttributeProxy"), ("Assembly-CSharp.dll", "Weapon_Torpedo")]:
    try:
        node = gen.get_nodes_up(dll, cls)
        names = [c.m_Name for c in node.m_Children]
        print(f"--- {cls}: {len(names)} fields")
        print(names)
    except Exception as e:
        print("FAILED", dll, cls, e)

p = Path(r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作\work\mk48_mod\standalone\mk48 underwater launcher.namod")
print("namod size", p.stat().st_size)
env = UnityPy.load(str(p))
for name, f in env.file.files.items():
    if hasattr(f, "objects"):
        print("file", name, "objects", len(f.objects))
        print("externals", [e.path for e in f.externals])
        for pid, obj in f.objects.items():
            if obj.type.name == "MonoBehaviour":
                t = obj.read_typetree()
                if t.get("m_Name") == "" and "partName" in t:
                    print("proxy:", {k: t[k] for k in ("id", "basePartId", "partName", "modName")})
            if obj.type.name == "AssetBundle":
                ab = obj.read_typetree()
                print("bundle:", ab["m_Name"], "container", [c[0] for c in ab["m_Container"]])
