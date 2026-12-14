import sys
from pathlib import Path

sys.path[:0] = [r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作\work\mk48_mod\deps"]
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

game = Path(r"D:\STEAM\steamapps\common\NavalArt")
data = game / "NavalArt_Data"
managed = data / "Managed"

env = UnityPy.load(str(data / "resources.assets"))
res = env.file
print("externals:")
for i, e in enumerate(res.externals):
    print(" ", i, e.path, getattr(e, "type", None))

gen = TypeTreeGenerator(res.unity_version)
gen.load_local_dll_folder(str(managed))
node = gen.get_nodes_up("Assembly-CSharp.dll", "Weapon_Torpedo")
weapon = res.objects[230315]
data_tree = weapon.read_typetree(node)
for key in ("m_Name", "hasTurret", "rotateSpeed", "damage", "loadTime", "maxRange",
            "caliber", "cruiseHeight", "torpedoSpeed", "fire", "flame", "turret",
            "muzzles", "m_Script", "m_GameObject"):
    print(" ", key, "=", data_tree.get(key))

attr_node = gen.get_nodes_up("Assembly-CSharp.dll", "PartAttribute")
attr = res.objects[255402].read_typetree(attr_node)
print("part attribute:", {k: attr.get(k) for k in ("id", "basePartId", "basePartModName", "armor",
                                                    "density", "volume", "price", "partName",
                                                    "partDescription", "builderClass", "weaponType",
                                                    "nation", "modName")})
