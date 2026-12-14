import sys
from pathlib import Path

sys.path[:0] = [r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作\work\mk48_mod\deps"]
import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

data = Path(r"D:\STEAM\steamapps\common\NavalArt\NavalArt_Data")
asset = data / "resources.assets"
backup = data / "resources.assets.orig_build27281328"

env = UnityPy.load(str(asset))
f = env.file
gen = TypeTreeGenerator(f.unity_version)
gen.load_local_dll_folder(str(data / "Managed"))
node = gen.get_nodes_up("Assembly-CSharp.dll", "Weapon_Torpedo")
tree = f.objects[230315].read_typetree(node)
print("part 104 now:", {k: tree[k] for k in ("damage", "maxRange", "torpedoSpeed", "loadTime",
                                             "caliber", "cruiseHeight", "rotateSpeed", "hasTurret")})
assert (tree["damage"], tree["maxRange"], tree["torpedoSpeed"], tree["loadTime"]) == (
    30000.0, 45000.0, 65.0, 30.0), tree

orig = UnityPy.load(str(backup)).file
old_tree = orig.objects[230315].read_typetree(node)
print("backup 104 :", {k: old_tree[k] for k in ("damage", "maxRange", "torpedoSpeed", "loadTime")})

# how many bytes differ between the patched file and the backup
with asset.open("rb") as a, backup.open("rb") as b:
    a.seek(470748944)
    b.seek(470748944)
    new = a.read(272)
    old = b.read(272)
diff = [i for i in range(272) if new[i] != old[i]]
print("changed object bytes:", len(diff), "range", (min(diff), max(diff)) if diff else None)
print("size match:", asset.stat().st_size == backup.stat().st_size)
