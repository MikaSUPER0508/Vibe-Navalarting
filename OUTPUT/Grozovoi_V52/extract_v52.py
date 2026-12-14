from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
import json
import struct

import UnityPy

D = Path(__file__).resolve().parent
BASE = D / 'input_user_V51.na'
LIVE_PATH = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt'
STEAM = Path('D:/STEAM/steamapps')
GAME = STEAM / 'common/NavalArt/NavalArt_Data'
ASSEMBLY = GAME / 'Managed/Assembly-CSharp.dll'
SPECS = D / 'Part_Hydrostatic_Data.json'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_attr(raw):
    offset = 40
    for _ in range(2):
        n = struct.unpack_from('<I', raw, offset)[0]
        offset = (offset + 4 + n + 3) & ~3
    _, _, rho, volume, weight, hp, _, kind, _, _, _, armor, _, _, _, _, physical = struct.unpack_from(
        '<ii4f6i3f2i', raw, offset)
    # The serialized tail is overrideDensity, Color RGBA, isLight.
    fixed_density, _, _, _, _, is_light = struct.unpack_from('<I4fI', raw, len(raw) - 24)
    assert fixed_density in (0, 1) and is_light in (0, 1), (fixed_density, is_light, len(raw))
    return {'density': rho, 'volume': volume, 'weight_override': weight, 'hp_override': hp,
            'class': kind, 'armor': armor, 'physics_default': bool(physical),
            'density_override': bool(fixed_density)}


def components(obj):
    scripts = {}
    boxes = []
    for entry in obj.m_Component:
        ptr = entry.component
        if not ptr:
            continue
        if ptr.type.name == 'MonoBehaviour':
            entry = ptr.deref()
            script = entry.read(check_read=False).m_Script.read().m_ClassName
            scripts[script] = entry
        elif ptr.type.name == 'BoxCollider':
            b = ptr.read()
            boxes.append([b.m_Size.x, b.m_Size.y, b.m_Size.z])
    return scripts, boxes


def main():
    parts = list(ET.parse(BASE).findall('ship/part'))
    custom_names = {p.get('partName') for p in parts if p.get('isCustomPart') == 'true'}
    custom = {}
    for name in sorted(custom_names):
        file = LIVE_PATH / 'CustomParts' / name / f'{name}.napart'
        tree = ET.parse(file).find('customPart')
        custom[name] = {'path': str(file), 'sha256': digest(file),
                        'parts': [ET.tostring(p, encoding='unicode').strip() for p in tree.findall('part')]}
        parts.extend(tree.findall('part'))
    needed_stock = {p.get('id') for p in parts if not p.get('modname') and p.get('isCustomPart') != 'true'}
    needed_stock.add('1629')  # Stock adjustable counterweight used for trim.
    needed_mod = {p.get('id'): p.get('modname') for p in parts if p.get('modname')}
    native = {}
    env = UnityPy.load(str(GAME/'globalgamemanagers'), str(GAME/'resources.assets'))
    catalog = dict(next(o.read().m_Container for o in env.objects if o.type.name == 'ResourceManager'))
    for i in sorted(needed_stock, key=int):
        scripts, boxes = components(catalog[f'parts/{i}'].read())
        native[i] = read_attr(scripts['PartAttribute'].get_raw_data())
        native[i].update(components=sorted(scripts), box=boxes[0] if boxes else None)
    del catalog, env

    mod = {}
    files = list((GAME/'mods').glob('*/*.namod'))
    files += list((STEAM/'workshop/content/842780').glob('*/*.namod'))
    for name in sorted(set(needed_mod.values())):
        file, = [p for p in files if p.name.lower() == name]
        env = UnityPy.load(str(file))
        for uri, ptr in env.container.items():
            i = Path(uri).stem
            if not uri.endswith('.prefab') or needed_mod.get(i) != name:
                continue
            scripts, boxes = components(ptr.read())
            proxy = scripts['PartAttributeProxy'].parse_as_dict(check_read=False)
            mod[i] = {k:proxy[k] for k in ('armor', 'density', 'volume', 'builderClass', 'partName')}
            mod[i].update(components=sorted(scripts), box=boxes[0], bundle=str(file))
    assert native.keys() == needed_stock and mod.keys() == needed_mod.keys()
    SPECS.write_text(json.dumps({'assembly_sha256': digest(ASSEMBLY), 'stock': native, 'mods': mod,
                                 'custom': custom}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Extracted', len(native), 'stock,', len(mod), 'Mod and', len(custom), 'custom types.')


if __name__ == '__main__':
    main()
