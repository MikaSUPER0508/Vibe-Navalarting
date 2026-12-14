import copy
from pathlib import Path
import struct
import sys
from uuid import uuid5, NAMESPACE_URL
from xml.etree import ElementTree as ET

sys.path[:0] = sys.argv[1:3]
import UnityPy
from UnityPy.enums import ClassIDType
from UnityPy.files.ObjectReader import get_typetree_node
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
from UnityPy.helpers import TypeTreeHelper
from UnityPy.streams import EndianBinaryReader, EndianBinaryWriter

game = Path(sys.argv[3])
output = Path(sys.argv[4])
part_id = 4840104
bundle_name = 'mk48 underwater launcher.namod'
part_name = 'Mk 48 水下鱼雷发射管'
description = '原版正向水下鱼雷发射管 I 的独立 Mk 48 变体。'
base_path = 'assets/mk48/'
resource_env = UnityPy.load(str(game / 'resources.assets'))
assets = resource_env.file
global_assets = UnityPy.load(str(game / 'globalgamemanagers.assets')).file
donor = UnityPy.load(str(game / 'mods/Weapon Collection/weapon collection.namod')).file
example = UnityPy.load(str(game / 'mods/Weapon Collection/Weapon Collection')).file
ab_example = next(obj for obj in example.environment.objects if obj.type.name == 'AssetBundle')
ab_template = next(obj for obj in donor.environment.objects if obj.type.name == 'AssetBundle')
root_id, weapon_id, icon_id, texture_id, audio_id = 29721, 207862, 14200, 4321, 12125
original_weapon = assets.objects[weapon_id].get_raw_data()
proxy_old = donor.environment.container['assets/11_2_2023 7_15_34 am/35201.prefab'].read()
proxy_template = next(c.component.deref() for c in proxy_old.m_Component
                      if c.component.type.name == 'MonoBehaviour'
                      and c.component.read().m_Script.read().m_ClassName == 'PartAttributeProxy')
native_script_source = global_assets.objects[1099]
assert native_script_source.read().m_ClassName == 'Weapon_Torpedo'
proxy_script_source = proxy_template.read().m_Script.deref()
assert proxy_script_source.read().m_ClassName == 'PartAttributeProxy'

def ptr(path_id=0, file_id=0):
    return {'m_FileID': file_id, 'm_PathID': path_id}

def encode(data, node):
    writer = EndianBinaryWriter(endian='<')
    TypeTreeHelper.write_typetree(data, node, writer, assets)
    return writer.bytes

def stream_bytes(filename, offset, length):
    with (game / filename).open('rb') as stream:
        stream.seek(offset)
        data = stream.read(length)
    assert len(data) == length
    return data

cab = 'CAB-' + uuid5(NAMESPACE_URL, bundle_name).hex
bundle_stream = cab + '.resS'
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
    if isinstance(value,dict):
        if 'm_FileID' in value and 'm_PathID' in value:
            if value['m_FileID']==0 and value['m_PathID']:
                yield value['m_PathID']
        for child in value.values():
            yield from local_references(child)
    elif isinstance(value,(list,tuple)):
        for child in value:
            yield from local_references(child)

def transfer(path_id):
    if path_id in objects or path_id in (weapon_id,900003):
        return
    obj = assets.objects[path_id]
    t = obj.read_typetree()
    before = copy.deepcopy(t) if obj.type.name not in ('Shader','Mesh') else None
    if path_id == root_id:
        t['m_Name'] = str(part_id)
        assert sum(c['component']==ptr(227565) for c in t['m_Component']) == 1
        t['m_Component'] = [c if c['component']!=ptr(227565)
                            else {'component':ptr(900003)} for c in t['m_Component']]
    elif path_id in (11404,11332):
        for dependency in t['m_Dependencies']:
            if dependency['m_FileID']==2:
                dependency['m_FileID']=1
    elif obj.type.name in ('Texture2D','AudioClip'):
        is_texture = obj.type.name == 'Texture2D'
        stream = t['m_StreamData'] if is_texture else t['m_Resource']
        path_key, offset_key, size_key = (('path','offset','size') if is_texture
                                          else ('m_Source','m_Offset','m_Size'))
        if stream[path_key] and stream[size_key]:
            data = stream_bytes(stream[path_key], stream[offset_key], stream[size_key])
            stream[path_key] = 'archive:/' + cab + '/' + bundle_stream
            stream[offset_key] = len(stream_contents)
            stream_contents.extend(data)
    changed = t!=before if before is not None else path_id in (11404,11332)
    add(obj,data=encode(t,obj._get_typetree_node()) if changed else None)
    for reference in local_references(t):
        if path_id==icon_id and reference==texture_id:
            transfer(reference)
        elif path_id!=icon_id:
            transfer(reference)

for asset_id in (root_id,79352,106608,93655,110992,112428,73870,39121,64779,70949,
                 6590,1028,11404,11332,icon_id,texture_id,audio_id):
    transfer(asset_id)

mono_node = get_typetree_node(ClassIDType.MonoScript, assets.version)
add(native_script_source, data=encode(native_script_source.read_typetree(),mono_node),path_id=900001)
add(proxy_script_source, source_type=native_script_source.serialized_type,
    data=encode(proxy_script_source.read_typetree(),mono_node),path_id=900002)
generator = TypeTreeGenerator(assets.unity_version)
generator.load_local_dll_folder(str(game / 'Managed'))
head = get_typetree_node(ClassIDType.MonoBehaviour, assets.version)
proxy_node = generator.get_nodes_up('NAModToolCore.dll','PartAttributeProxy')
proxy_node.m_Children[:4] = head.m_Children[:4]
proxy = {
    'm_GameObject':ptr(root_id), 'm_Enabled':1, 'm_Script':ptr(900002),'m_Name':'',
    'id':part_id, 'basePartId':104, 'basePartModName':'', 'armor':50, 'density':2.0,
    'volume':60.0, 'price':100, 'partName':part_name, 'partDescription':description,
    'builderClass':1, 'weaponType':1, 'nation':0, 'modName':bundle_name
}
add(proxy_template,data=encode(proxy,proxy_node),path_id=900003,script_id=900002)
assert struct.unpack_from('<iq',original_weapon,16)==(1,1099)
weapon = bytearray(original_weapon)
struct.pack_into('<iq',weapon,16,0,900001)
before = struct.pack('<7f',30,20000,60,8000,533,-2,40)
after = struct.pack('<7f',30,23000,60,40000,533,-3,55)
assert weapon.count(before)==1
index = weapon.index(before)
assert weapon[index-4:index] == bytes(4)
weapon[index:index+len(after)] = after
# The stock script loads Fire2 directly when firing. This unused baked editor
# reference does not need to bring a second copy of the particle system into the mod.
old_flame = struct.pack('<iq',0,17645)
assert weapon.count(old_flame)==1
where = weapon.index(old_flame)
weapon[where:where+12] = bytes(12)
add(assets.objects[weapon_id],data=bytes(weapon),script_id=900001)

preloads = [ptr(i) for i in objects if i not in (texture_id,icon_id)]
index = len(preloads)
preloads.extend([ptr(texture_id),ptr(icon_id)])
manifest = ab_template.read_typetree()
manifest.update(m_Name=bundle_name,m_AssetBundleName=bundle_name,m_Dependencies=[],
                m_PreloadTable=preloads,m_SceneHashes=[],
                m_MainAsset={'preloadIndex':0,'preloadSize':0,'asset':ptr()},
                m_Container=[
                    (base_path+str(part_id)+'.prefab',
                     {'preloadIndex':0,'preloadSize':index,'asset':ptr(root_id)}),
                    ('assets/resources/p'+str(part_id)+'.png',
                     {'preloadIndex':index,'preloadSize':2,'asset':ptr(icon_id)})
                ])
ab_node = get_typetree_node(ClassIDType.AssetBundle,assets.version)
add(ab_template,data=encode(manifest,ab_node),path_id=900004)

assets.objects = objects
assets.types = types
assets.script_types = scripts
assets._enable_type_tree = True
assets.ref_types = []
assets.externals = assets.externals[1:2]
for entry in objects.values():
    typ = entry.serialized_type
    typ.type_dependencies = ()
    if entry.path_id == 900003:
        typ.node = proxy_node
    elif entry.path_id == weapon_id:
        typ.node = generator.get_nodes_up('Assembly-CSharp.dll','Weapon_Torpedo')
        typ.node.m_Children[:4] = head.m_Children[:4]
    elif entry.path_id == 900004:
        typ.node = ab_node
    else:
        typ.node = get_typetree_node(ClassIDType(typ.class_id),assets.version)
for typ in types:
    for i,n in enumerate(typ.node.traverse()):
        for field, fallback in [('m_MetaFlag',0),('m_Version',1),('m_TypeFlags',0),
                                ('m_ByteSize',-1),('m_Index',i),('m_RefTypeHash',0)]:
            if getattr(n,field,None) is None:
                setattr(n,field,fallback)
assets.flags = 4
stream = EndianBinaryReader(bytes(stream_contents))
stream.flags = 0
example.version_engine = assets.unity_version
example.version = 7
example._uses_block_alignment = True
example.files = {cab:assets,bundle_stream:stream}
payload = example.save(packer='lz4')

opened = UnityPy.load(payload)
part = opened.container[base_path+str(part_id)+'.prefab'].read()
assert part.m_Name==str(part_id)
f = next(f for f in opened.file.files.values() if hasattr(f,'objects'))
w = f.objects[weapon_id]
data = w.read_typetree()
assert data['m_Script']==ptr(900001),data['m_Script']
assert (data['damage'],data['caliber'],data['maxRange'],data['torpedoSpeed'])==(23000,533,40000,55)
assert (data['hasTurret'],data['loadTime'],data['cruiseHeight'])==(0,60,-3)
assert data['muzzles'][0]['spawnPoint']==ptr(73870) and data['turret']==ptr(64779)
assert data['fire']==ptr(audio_id)
assert f.objects[900003].read_typetree()==proxy
assert f.objects[900001].read().m_AssemblyName=='Assembly-CSharp.dll'
assert f.objects[6590].get_raw_data()==objects[6590].get_raw_data()
assert f.objects[110992].get_raw_data()==objects[110992].get_raw_data()
icon = f.objects[icon_id].read().image
assert f.objects[icon_id].get_raw_data()==objects[icon_id].get_raw_data()
assert icon.width > 0 and icon.height > 0
assert icon.getbbox() is not None
game_audio = f.objects[audio_id].read().m_Resource
assert game_audio.m_Size == 24384
assert game_audio.m_Source.endswith(bundle_stream)
assert len(f.objects)==len(objects)
assert [ext.path for ext in f.externals]==['Resources/unity_builtin_extra']
def check_refs(value):
    if isinstance(value,dict):
        if 'm_FileID' in value and 'm_PathID' in value:
            if not value['m_PathID']:return
            assert (value['m_FileID']==0 and value['m_PathID'] in f.objects) or (
                    value['m_FileID']==1 and value['m_PathID']==6),value
        for child in value.values():check_refs(child)
    elif isinstance(value,(list,tuple)):
        for child in value:check_refs(child)
for entry in f.objects.values():
    check_refs(entry.read_typetree())
output.mkdir(parents=True,exist_ok=True)
(output / bundle_name).write_bytes(payload)
root = ET.Element('root')
ET.SubElement(root,'config',ModName='Mk 48 Underwater Launcher',ModType='0',Author='Local',
              Description=description,Version='1.0')
ET.SubElement(root,'Part',Path=str(part_id),PartClass='Weapon',PartName=part_name,
              PartDescription=description,PartNation='Others',PartWeaponType='Torpedos',BasePartId='104')
ET.indent(root)
ET.ElementTree(root).write(output/'Mk48config.xml',encoding='utf-8',xml_declaration=True)
print('Verified',part.m_Name, len(objects),len(payload), {k:data[k] for k in ('hasTurret','caliber','maxRange','torpedoSpeed','loadTime','damage','cruiseHeight')})

