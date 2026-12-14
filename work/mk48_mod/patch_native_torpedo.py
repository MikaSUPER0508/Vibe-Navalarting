"""Rewrite the stock underwater torpedo launcher stats inside the game's resources.assets.

Targets the Weapon_Torpedo objects of base parts 104/105 (水下鱼雷发射管 I/II, G7a T1):
    damage      20000 -> 30000
    maxRange     8000 -> 45000
    torpedoSpeed   40 -> 65
    loadTime       60 -> 30

Only 28 bytes of the 477 MB asset file change, in place. The original file is copied to
resources.assets.orig_build27281328 once, before the first write.

Usage:
    python patch_native_torpedo.py            # dry run
    python patch_native_torpedo.py --apply    # write
"""
import shutil
import struct
import sys
from pathlib import Path

import UnityPy

game = Path(r"D:\STEAM\steamapps\common\NavalArt")
data = game / "NavalArt_Data"
asset = data / "resources.assets"
backup = data / "resources.assets.orig_build27281328"
apply_changes = "--apply" in sys.argv

BEFORE = struct.pack("<7f", 30, 20000, 60, 8000, 533, -2, 40)
AFTER = struct.pack("<7f", 30, 30000, 30, 45000, 533, -2, 65)

env = UnityPy.load(str(asset))
f = env.file

# MonoScript class lookup so we can recognise the torpedo components of a part prefab.
globals_env = UnityPy.load(str(data / "globalgamemanagers.assets"))
scripts = {}
for pid, obj in globals_env.file.objects.items():
    if obj.type.name != "MonoScript":
        continue
    try:
        scripts[obj.read_typetree().get("m_ClassName")] = pid
    except Exception:
        continue

def weapon_of_part(part_id):
    root_id = None
    for pid, obj in f.objects.items():
        if obj.type.name != "GameObject":
            continue
        try:
            if obj.read().m_Name == str(part_id):
                root_id = pid
                break
        except Exception:
            continue
    if root_id is None:
        raise SystemExit(f"part {part_id} prefab not found")
    tree = f.objects[root_id].read_typetree()
    for comp in tree["m_Component"]:
        ref = comp["component"]
        if ref["m_FileID"] != 0:
            continue
        obj = f.objects[ref["m_PathID"]]
        if obj.type.name != "MonoBehaviour":
            continue
        file_id, path_id = struct.unpack_from("<iq", obj.get_raw_data(), 16)
        if file_id != 1:
            continue
        src = globals_env.file.objects.get(path_id)
        if src is None or src.type.name != "MonoScript":
            continue
        if src.read_typetree().get("m_ClassName") == "Weapon_Torpedo":
            return root_id, obj
    raise SystemExit(f"part {part_id} has no Weapon_Torpedo")

patches = []
for part_id in (104,):  # 105 is a different 600 mm launcher
    root_id, weapon = weapon_of_part(part_id)
    raw = weapon.get_raw_data()
    if raw.count(BEFORE) != 1:
        raise SystemExit(f"part {part_id}: signature found {raw.count(BEFORE)} times")
    start = weapon.byte_start
    assert len(raw) == weapon.byte_size
    patches.append((part_id, root_id, weapon.path_id, start, start + raw.index(BEFORE)))
    print(f"part {part_id}: root {root_id} weapon {weapon.path_id} at {start} "
          f"(0x{start:x}), float block at +{raw.index(BEFORE)}")

if not apply_changes:
    print("dry run; pass --apply to write")
    raise SystemExit(0)

if not backup.exists():
    shutil.copy2(asset, backup)
    print("backup written:", backup, backup.stat().st_size)

with asset.open("r+b") as handle:
    for part_id, _, _, _, offset in patches:
        handle.seek(offset)
        handle.write(AFTER)
    handle.flush()

# verify
env2 = UnityPy.load(str(asset))
for part_id, _, weapon_id, _, _ in patches:
    tree = env2.file.objects[weapon_id].read_typetree()
    got = {k: tree[k] for k in ("damage", "maxRange", "torpedoSpeed", "loadTime")}
    print("part", part_id, got)
    assert (tree["damage"], tree["maxRange"], tree["torpedoSpeed"], tree["loadTime"]) == (
        30000.0, 45000.0, 65.0, 30.0), got
print("patched", len(patches), "torpedo launchers")
