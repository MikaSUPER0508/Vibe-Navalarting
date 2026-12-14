"""Rebuild the Mk 48 torpedo launcher .namod against the current NavalArt build.

Same pipeline as build_standalone.py, but every game object id is discovered from the
installed build instead of being hard-coded, because the 27281328 update reshuffled
resources.assets path ids.
"""
import copy
import struct
import sys
from pathlib import Path
from uuid import uuid5, NAMESPACE_URL
from xml.etree import ElementTree as ET

sys.path[:0] = [str(Path(__file__).with_name("deps"))]
import UnityPy
from UnityPy.enums import ClassIDType
from UnityPy.files.ObjectReader import get_typetree_node
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
from UnityPy.helpers import TypeTreeHelper
from UnityPy.streams import EndianBinaryReader, EndianBinaryWriter

game = Path(sys.argv[1] if len(sys.argv) > 1 else r"D:\STEAM\steamapps\common\NavalArt")
data = game / "NavalArt_Data"
output = Path(sys.argv[2] if len(sys.argv) > 2 else Path(__file__).with_name("standalone"))
part_id = 4840104
bundle_name = "mk48 underwater launcher.namod"
part_name = "Mk 48 水下鱼雷发射管"
description = "原版正向水下鱼雷发射管 I 的独立 Mk 48 变体。"
base_path = "assets/mk48/"
base_part_id = 104

resource_env = UnityPy.load(str(data / "resources.assets"))
assets = resource_env.file
global_assets = UnityPy.load(str(data / "globalgamemanagers.assets")).file
donor_path = data / "Mods" / "Weapon Collection" / "weapon collection.namod"
donor = UnityPy.load(str(donor_path)).file
example = UnityPy.load(str(data / "Mods" / "Weapon Collection" / "Weapon Collection")).file
ab_template = next(obj for obj in donor.environment.objects if obj.type.name == "AssetBundle")

# ---- discovery -------------------------------------------------------------
root_id = None
for pid, obj in assets.objects.items():
    if obj.type.name != "GameObject":
        continue
    try:
        if obj.read().m_Name == str(base_part_id):
            root_id = pid
            break
    except Exception:
        continue
assert root_id is not None, "base part GameObject not found"

script_classes = {}
for pid, obj in global_assets.objects.items():
    if obj.type.name != "MonoScript":
        continue
    try:
        script_classes[obj.read_typetree().get("m_ClassName")] = pid
    except Exception:
        continue
weapon_script_id = script_classes["Weapon_Torpedo"]

root_tree = assets.objects[root_id].read_typetree()
weapon_id = None
attribute_id = None
for comp in root_tree["m_Component"]:
    ptr_ref = comp["component"]
    if ptr_ref["m_FileID"] != 0:
        continue
    obj = assets.objects[ptr_ref["m_PathID"]]
    if obj.type.name != "MonoBehaviour":
        continue
    file_id, path_id = struct.unpack_from("<iq", obj.get_raw_data(), 16)
    if file_id != 1:
        continue
    src = global_assets.objects.get(path_id)
    if src is None or src.type.name != "MonoScript":
        continue
    cls = src.read_typetree().get("m_ClassName")
    if cls == "Weapon_Torpedo":
        weapon_id = ptr_ref["m_PathID"]
    elif cls == "PartAttribute":
        attribute_id = ptr_ref["m_PathID"]
assert weapon_id is not None, "Weapon_Torpedo component not found"
assert attribute_id is not None, "PartAttribute component not found"

def find_named(kind, name):
    hits = []
    for pid, obj in assets.objects.items():
        if obj.type.name != kind:
            continue
        try:
            if obj.read().m_Name == name:
                hits.append(pid)
        except Exception:
            continue
    return hits

icon_hits = find_named("Sprite", str(base_part_id))
texture_hits = find_named("Texture2D", str(base_part_id))
assert len(icon_hits) == 1, icon_hits
assert len(texture_hits) == 1, texture_hits
icon_id, texture_id = icon_hits[0], texture_hits[0]

generator = TypeTreeGenerator(assets.unity_version)
generator.load_local_dll_folder(str(data / "Managed"))
weapon_node = generator.get_nodes_up("Assembly-CSharp.dll", "Weapon_Torpedo")
weapon_tree = assets.objects[weapon_id].read_typetree(weapon_node)
audio_id = weapon_tree["fire"]["m_PathID"]
flame_id = weapon_tree["flame"]["m_PathID"]
assert assets.objects[audio_id].type.name == "AudioClip", assets.objects[audio_id].type.name
print(f"root={root_id} weapon={weapon_id} attribute={attribute_id} icon={icon_id} "
      f"texture={texture_id} audio={audio_id} flame={flame_id}")

# ---- bundle assembly (same shape as build_standalone.py) --------------------
proxy_old = donor.environment.container["assets/11_2_2023 7_15_34 am/35201.prefab"].read()
proxy_template = next(c.component.deref() for c in proxy_old.m_Component
                      if c.component.type.name == "MonoBehaviour"
                      and c.component.read().m_Script.read().m_ClassName == "PartAttributeProxy")
native_script_source = global_assets.objects[weapon_script_id]
assert native_script_source.read().m_ClassName == "Weapon_Torpedo"
proxy_script_source = proxy_template.read().m_Script.deref()
assert proxy_script_source.read().m_ClassName == "PartAttributeProxy"

def ptr(path_id=0, file_id=0):
    return {"m_FileID": file_id, "m_PathID": path_id}

def encode(data, node):
    writer = EndianBinaryWriter(endian="<")
    TypeTreeHelper.write_typetree(data, node, writer, assets)
    return writer.bytes

def stream_bytes(filename, offset, length):
    for candidate in (data / filename, game / filename):
        if candidate.exists():
            with candidate.open("rb") as stream:
                stream.seek(offset)
                blob = stream.read(length)
            assert len(blob) == length
            return blob
    raise FileNotFoundError(filename)

cab = "CAB-" + uuid5(NAMESPACE_URL, bundle_name).hex
bundle_stream = cab + ".resS"
stream_contents = bytearray()
objects = {}
types = []
type_indexes = {}
scripts = []

def add(obj, source_type=None, data=None, path_id=None, script_id=None):
    new = copy.copy(obj)
    new.assets_file = assets
    new.path_id = obj.path_id if path_id is None else path_id
    original_type = source_type or obj.serialized_type
    if id(original_type) not in type_indexes:
        typ = copy.copy(original_type)
        typ.script_type_index = -1
        if script_id is not None:
            script = copy.copy(assets.script_types[0])
            script.local_serialized_file_index = 0
            script.local_identifier_in_file = script_id
            typ.script_type_index = len(scripts)
            scripts.append(script)
        type_indexes[id(original_type)] = len(types)
        types.append(typ)
    new.type_id = type_indexes[id(original_type)]
    new.serialized_type = types[new.type_id]
    new.set_raw_data(obj.get_raw_data() if data is None else data)
    objects[new.path_id] = new

def local_references(value):
    if isinstance(value, dict):
        if "m_FileID" in value and "m_PathID" in value:
            if value["m_FileID"] == 0 and value["m_PathID"]:
                yield value["m_PathID"]
        for child in value.values():
            yield from local_references(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from local_references(child)

def transfer(path_id):
    if path_id in objects or path_id in (weapon_id, 900001, 900002, 900003, 900004):
        return
    obj = assets.objects[path_id]
    t = obj.read_typetree()
    before = copy.deepcopy(t) if obj.type.name not in ("Shader", "Mesh") else None
    if path_id == root_id:
        t["m_Name"] = str(part_id)
        assert sum(c["component"] == ptr(attribute_id) for c in t["m_Component"]) == 1
        t["m_Component"] = [c if c["component"] != ptr(attribute_id)
                            else {"component": ptr(900003)} for c in t["m_Component"]]
    elif obj.type.name in ("Texture2D", "AudioClip"):
        is_texture = obj.type.name == "Texture2D"
        stream = t["m_StreamData"] if is_texture else t["m_Resource"]
        path_key, offset_key, size_key = (("path", "offset", "size") if is_texture
                                          else ("m_Source", "m_Offset", "m_Size"))
        if stream[path_key] and stream[size_key]:
            blob = stream_bytes(stream[path_key], stream[offset_key], stream[size_key])
            stream[path_key] = "archive:/" + cab + "/" + bundle_stream
            stream[offset_key] = len(stream_contents)
            stream_contents.extend(blob)
    changed = t != before if before is not None else False
    add(obj, data=encode(t, obj._get_typetree_node()) if changed else None)
    for reference in local_references(t):
        transfer(reference)

transfer(root_id)
transfer(icon_id)
if texture_id not in objects:
    transfer(texture_id)

mono_node = get_typetree_node(ClassIDType.MonoScript, assets.version)
add(native_script_source, data=encode(native_script_source.read_typetree(), mono_node), path_id=900001)
add(proxy_script_source, source_type=native_script_source.serialized_type,
    data=encode(proxy_script_source.read_typetree(), mono_node), path_id=900002)
head = get_typetree_node(ClassIDType.MonoBehaviour, assets.version)
proxy_node = generator.get_nodes_up("NAModToolCore.dll", "PartAttributeProxy")
proxy_node.m_Children[:4] = head.m_Children[:4]
proxy = {
    "m_GameObject": ptr(root_id), "m_Enabled": 1, "m_Script": ptr(900002), "m_Name": "",
    "id": part_id, "basePartId": base_part_id, "basePartModName": "", "armor": 50, "density": 2.0,
    "volume": 60.0, "price": 100, "partName": part_name, "partDescription": description,
    "builderClass": 1, "weaponType": 1, "nation": 0, "modName": bundle_name,
}
add(proxy_template, data=encode(proxy, proxy_node), path_id=900003, script_id=900002)

weapon = assets.objects[weapon_id]
for reference in local_references(weapon_tree):
    if reference != flame_id:
        transfer(reference)

# Patch the serialized torpedo values in place, exactly like the previous build did.
original_weapon = weapon.get_raw_data()
weapon_bytes = bytearray(original_weapon)
struct.pack_into("<iq", weapon_bytes, 16, 0, 900001)
before = struct.pack("<7f", 30, 20000, 60, 8000, 533, -2, 40)
after = struct.pack("<7f", 30, 30000, 30, 45000, 533, -3, 65)
assert weapon_bytes.count(before) == 1, weapon_bytes.count(before)
index = weapon_bytes.index(before)
assert weapon_bytes[index - 4:index] == bytes(4)
weapon_bytes[index:index + len(after)] = after
# The stock script spawns "Fire2" directly; this baked editor reference is unused.
old_flame = struct.pack("<iq", 0, flame_id)
assert weapon_bytes.count(old_flame) == 1, weapon_bytes.count(old_flame)
where = weapon_bytes.index(old_flame)
weapon_bytes[where:where + 12] = bytes(12)
add(weapon, data=bytes(weapon_bytes), path_id=weapon_id, script_id=900001)

preloads = [ptr(i) for i in objects if i not in (texture_id, icon_id)]
index = len(preloads)
preloads.extend([ptr(texture_id), ptr(icon_id)])
manifest = ab_template.read_typetree()
manifest.update(m_Name=bundle_name, m_AssetBundleName=bundle_name, m_Dependencies=[],
                m_PreloadTable=preloads, m_SceneHashes=[],
                m_MainAsset={"preloadIndex": 0, "preloadSize": 0, "asset": ptr()},
                m_Container=[
                    (base_path + str(part_id) + ".prefab",
                     {"preloadIndex": 0, "preloadSize": index, "asset": ptr(root_id)}),
                    ("assets/resources/p" + str(part_id) + ".png",
                     {"preloadIndex": index, "preloadSize": 2, "asset": ptr(icon_id)}),
                ])
ab_node = get_typetree_node(ClassIDType.AssetBundle, assets.version)
add(ab_template, data=encode(manifest, ab_node), path_id=900004)

assets.objects = objects
assets.types = types
assets.script_types = scripts
assets._enable_type_tree = True
assets.ref_types = []
assets.externals = assets.externals[1:]
for entry in objects.values():
    typ = entry.serialized_type
    typ.type_dependencies = ()
    if entry.path_id == 900003:
        typ.node = proxy_node
    elif entry.path_id == weapon_id:
        typ.node = weapon_node
        typ.node.m_Children[:4] = head.m_Children[:4]
    elif entry.path_id == 900004:
        typ.node = ab_node
    else:
        typ.node = get_typetree_node(ClassIDType(typ.class_id), assets.version)
for typ in types:
    for i, n in enumerate(typ.node.traverse()):
        for field, fallback in [("m_MetaFlag", 0), ("m_Version", 1), ("m_TypeFlags", 0),
                                ("m_ByteSize", -1), ("m_Index", i), ("m_RefTypeHash", 0)]:
            if getattr(n, field, None) is None:
                setattr(n, field, fallback)
assets.flags = 4
stream = EndianBinaryReader(bytes(stream_contents))
stream.flags = 0
example.version_engine = assets.unity_version
example.version = 7
example._uses_block_alignment = True
example.files = {cab: assets, bundle_stream: stream}
payload = example.save(packer="lz4")

# ---- verification ----------------------------------------------------------
opened = UnityPy.load(payload)
part = opened.container[base_path + str(part_id) + ".prefab"].read()
assert part.m_Name == str(part_id)
bundle_file = next(f for f in opened.file.files.values() if hasattr(f, "objects"))
check_weapon = bundle_file.objects[weapon_id].read_typetree()
assert check_weapon["m_Script"] == ptr(900001), check_weapon["m_Script"]
assert (check_weapon["damage"], check_weapon["caliber"], check_weapon["maxRange"],
        check_weapon["torpedoSpeed"]) == (30000.0, 533.0, 45000.0, 65.0)
assert (check_weapon["hasTurret"], check_weapon["loadTime"], check_weapon["cruiseHeight"]) == (0, 30.0, -3.0)
assert check_weapon["fire"] == ptr(audio_id)
assert bundle_file.objects[900003].read_typetree() == proxy
assert bundle_file.objects[900001].read().m_AssemblyName == "Assembly-CSharp.dll"
icon = bundle_file.objects[icon_id].read().image
assert icon.width > 0 and icon.height > 0 and icon.getbbox() is not None
game_audio = bundle_file.objects[audio_id].read().m_Resource
assert game_audio.m_Size > 0 and game_audio.m_Source.endswith(bundle_stream)
assert len(bundle_file.objects) == len(objects)
assert bundle_file.externals[0].path == "Resources/unity_builtin_extra", [e.path for e in bundle_file.externals]

external_use = {}
def check_refs(value):
    if isinstance(value, dict):
        if "m_FileID" in value and "m_PathID" in value:
            if not value["m_PathID"]:
                return
            file_id = value["m_FileID"]
            if file_id == 0:
                assert value["m_PathID"] in bundle_file.objects, value
            else:
                ext = bundle_file.externals[file_id - 1].path
                external_use[ext] = external_use.get(ext, 0) + 1
                assert "unity_builtin_extra" in ext or "unity default resources" in ext, (ext, value)
        for child in value.values():
            check_refs(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            check_refs(child)

for entry in bundle_file.objects.values():
    check_refs(entry.read_typetree())
print("external refs:", external_use)
print("externals:", [e.path for e in bundle_file.externals])

output.mkdir(parents=True, exist_ok=True)
(output / bundle_name).write_bytes(payload)
root = ET.Element("root")
ET.SubElement(root, "config", ModName="Mk 48 Underwater Launcher", ModType="0", Author="Local",
              Description=description, Version="1.0")
ET.SubElement(root, "Part", Path=str(part_id), PartClass="Weapon", PartName=part_name,
              PartDescription=description, PartNation="Others", PartWeaponType="Torpedos",
              BasePartId=str(base_part_id))
ET.indent(root)
ET.ElementTree(root).write(output / "Mk48config.xml", encoding="utf-8", xml_declaration=True)
print("Verified", part.m_Name, len(objects), len(payload),
      {k: check_weapon[k] for k in ("hasTurret", "caliber", "maxRange", "torpedoSpeed",
                                    "loadTime", "damage", "cruiseHeight")})
