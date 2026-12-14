from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile
import csv
import json
import os
import re
import sys

D = Path(__file__).resolve().parent
WORK = D.parents[1]
sys.path.insert(0, str(D.parent / 'Grozovoi_V50'))
from build_v50 import N, forward

LIVE = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Grozovoi_V50.na'
BASE = D / 'input_user_V50.na'
MODEL = D / 'Grozovoi_V51.na'
SHA = 'e11729006a20794550ad402f715eedf53dba4e7b2f89568c8cafc7fafc9eacfc'
STOCK = WORK / 'work/native_catalog/raw.json'
HIERARCHY = STOCK.with_name('hierarchy.tsv')
STEAM = Path('D:/STEAM/steamapps')
NATIVE_GAME = STEAM / 'common/NavalArt/NavalArt_Data'
MOD_CONFIGS = {
    'weapon collection.namod': NATIVE_GAME / 'mods/Weapon Collection/Weapon Collectionconfig.xml',
    'soviet radar set.namod': STEAM / 'workshop/content/842780/2782055546/Soviet Radar Setconfig.xml',
    'soviet director set.namod': STEAM / 'workshop/content/842780/2818775621/Soviet Director Setconfig.xml',
}
CORE = {'Hull Midbody', 'Deck', 'Bow Hull', 'Stern Hull', 'Anchor Recesses'}
PART_TAG = re.compile(rb'<part(?=\s)[^<>]+>')
INSTANCE = re.compile(rb'\binstanceId="(\d+)"')
IGNORE = re.compile(rb'\signorePhysics="[^"]*"')

# The 0/701 meshes retain their in-ship role even though they use hull prefabs.
STRUCTURAL_ROUNDS = {140, 149, 160, 168, 203, 207, 16014}
DECK_FURNITURE = {602, 13922}
SONAR_FAIRING = {1053, 1546, 1547, 1548}
RANGE_AND_WEAPON_BASES = {118, 120, 15976, 15977}
UPPER_FITTINGS = (
    (10181, 10198, '平台风挡'),
    (13286, 13429, '烟囱外罩与内件'),
    (13521, 13525, '舰桥斜梯'),
    (13613, 13642, '舰桥防风板'),
    (13746, 13773, '平台风挡'),
    (13774, 13902, '防风板附属加强筋'),
    (14969, 14973, '烟囱内隔板'),
    (15655, 15864, '桅杆平台与附件'),
    (15982, 16013, '舰桥翼台风挡'),
)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def parse(raw):
    root = ET.fromstring(raw)
    ship = root.find('ship')
    elements = ship.findall('part')
    parts = {int(p.get('instanceId')): p for p in elements}
    assert len(elements) == len(parts)
    groups = defaultdict(set)
    for el in ship.findall('partGroups/group'):
        for i in el.get('ids', '').split(','):
            if i:
                groups[int(i)].add(el.get('name'))
    return parts, groups


def module_catalog():
    hierarchy = defaultdict(set)
    for line in HIERARCHY.read_text(encoding='utf-8-sig').splitlines():
        if '\t' in line:
            script, parent = line.split('\t', 1)
            hierarchy[script].add(parent)

    def derives_module(script):
        pending, seen = [script], set()
        while pending:
            key = pending.pop()
            if key == 'Module':
                return True
            if key not in seen:
                seen.add(key)
                pending.extend(hierarchy[key])
        return False

    catalog = {}
    for row in json.loads(STOCK.read_text(encoding='utf-8')):
        code = row.get('prefab')
        if not code:
            continue
        scripts = tuple((row.get('components') or {}).keys())
        inherits = any(derives_module(s) for s in scripts)
        catalog[code] = (row['name'][0], row['cl'], scripts, inherits or row['cl'] in (1, 4))
    mods = {}
    for bundle, path in MOD_CONFIGS.items():
        for p in ET.parse(path).iter('Part'):
            mods[bundle, p.get('Path')] = (p.get('PartName'), p.get('PartClass'))
    return catalog, mods


def hull_decoration(i, code, p, groups):
    if code == '0':
        if i in STRUCTURAL_ROUNDS:
            return None
        if i in SONAR_FAIRING:
            return '艏底声呐外形'
        if i in RANGE_AND_WEAPON_BASES:
            return '非模块设备底座'
        return '圆杆、天线与舾装支架'
    if groups & CORE:
        return None
    if i in DECK_FURNITURE:
        return '艏甲板舾装'
    if 'Shafts and Rudder' in groups:
        return '外露轴系外形与支架'
    if 'Deck Edges' in groups and p.find('color').get('hex') in ('5B3832', '503435'):
        return '甲板导轨与附属压条'
    if 'Upper Screens' in groups:
        for first, last, role in UPPER_FITTINGS:
            if first <= i <= last:
                return role
    return None


def classify(parts, groups):
    stock, mods = module_catalog()
    result = {}
    for i, p in parts.items():
        code = p.get('id')
        bundle = p.get('modname')
        if bundle:
            name, game_class = mods[bundle.lower(), code]
            assert game_class in ('Module', 'Weapon'), (i, game_class)
            result[i] = (name, game_class, '功能模块')
            continue
        name, game_class, scripts, functional = stock[code]
        if functional:
            role = '功能模块'
        elif code in ('0', '701'):
            if p.get('ignorePhysics') == 'true':
                role = '原已关闭的构造件'
            else:
                role = hull_decoration(i, code, p, groups.get(i, set())) or '船体与承托结构'
        elif code == '250':
            assert p.get('isCustomPart') == 'true' and p.get('ignorePhysics') == 'true', i
            name, role = p.get('partName'), '组合舾装'
        elif game_class == 3:
            role = '原版舾装'
        elif code == '726':
            assert i == 58
            role = '非模块设备底座'
        else:
            raise ValueError((i, code, name, game_class, scripts))
        result[i] = (name, game_class, role)
    return result


def patch_physics(raw, selected):
    patched = {}

    def tag(match):
        token = match[0]
        instance = INSTANCE.search(token)
        if instance is None or int(instance[1]) not in selected:
            return token
        i = int(instance[1])
        assert i not in patched
        updated, hits = IGNORE.subn(b' ignorePhysics="true"', token)
        if hits == 0:
            updated = token[:-1] + b' ignorePhysics="true">'
        assert hits <= 1
        patched[i] = (token, updated)
        return updated

    output = PART_TAG.sub(tag, raw)
    assert patched.keys() == selected

    def undo(match):
        token = match[0]
        instance = INSTANCE.search(token)
        if instance is None or int(instance[1]) not in patched:
            return token
        before, after = patched[int(instance[1])]
        assert token == after
        return before

    assert PART_TAG.sub(undo, output) == raw
    return output


def build():
    assert digest(BASE) == SHA
    raw = BASE.read_bytes()
    parts, groups = parse(raw)
    roles = classify(parts, groups)
    excluded_roles = {'功能模块', '船体与承托结构', '原已关闭的构造件'}
    selected = {i for i, p in parts.items() if roles[i][2] not in excluded_roles and
                p.get('ignorePhysics') != 'true'}
    MODEL.write_bytes(patch_physics(raw, selected))
    updated, new_groups = parse(MODEL.read_bytes())
    assert list(parts) == list(updated) and groups == new_groups
    for i, p in updated.items():
        old = parts[i]
        enabled_role = roles[i][2] in {'功能模块', '船体与承托结构'}
        if enabled_role:
            assert p.get('ignorePhysics') == old.get('ignorePhysics')
        else:
            assert p.get('ignorePhysics') == 'true'
        if i in selected:
            old.set('ignorePhysics', 'true')
        assert ET.tostring(p) == ET.tostring(old)
        if p.get('id') == '701':
            assert forward(N.mesh(p)[0]), i
    assert not any(p.get('ignorePhysics') != 'true' and roles[i][2] not in excluded_roles
                   for i, p in updated.items())

    totals = Counter(roles[i][2] for i in selected)
    modules = {str(i): {'id': updated[i].get('id'), 'name': v[0], 'game_class': v[1],
                       'physics': 'ignorePhysics' not in updated[i].attrib}
               for i, v in roles.items() if v[2] == '功能模块'}
    report = {'sha256': digest(MODEL), 'input_sha256': SHA, 'parts': len(parts),
              'newly_disabled': len(selected),
              'physics_before': sum('ignorePhysics' not in p.attrib for p in parse(raw)[0].values()),
              'physics_after': sum('ignorePhysics' not in p.attrib for p in updated.values()),
              'newly_disabled_by_role': dict(totals),
              'newly_disabled_by_part_id': dict(Counter(updated[i].get('id') for i in selected)),
              'preserved_modules': modules, 'geometry_and_other_fields_byte_identical': True,
              'game_load_checked': False}
    write_json(D/'Verification.json', report)
    with (D/'Parts_Physics.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(('实例号', '零件编号', '预制件名称', '游戏类别', '实际用途', '编组', '物理状态', '本次关闭'))
        for i, p in updated.items():
            name, game_class, purpose = roles[i]
            writer.writerow((i, p.get('id'), name, game_class, purpose,
                             ' / '.join(sorted(new_groups[i])),
                             '关闭' if 'ignorePhysics' in p.attrib else '启用',
                             '是' if i in selected else ''))
    print('Parts', report['parts'], 'newly disabled', len(selected), 'physics',
          report['physics_before'], '->', report['physics_after'], 'modules', len(modules), flush=True)
    print(totals, flush=True)


def publish():
    check = D/'Verification.json'
    report = json.loads(check.read_text(encoding='utf-8'))
    assert digest(MODEL) == report['sha256'] and digest(LIVE) == digest(BASE) == report['input_sha256'] == SHA
    target = LIVE.with_name(MODEL.name)
    if not target.exists():
        with NamedTemporaryFile(dir=target.parent, prefix='.Grozovoi_V51_', suffix='.tmp', delete=False) as f:
            temp = Path(f.name)
            f.write(MODEL.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        try:
            assert digest(LIVE) == SHA and digest(temp) == report['sha256']
            temp.rename(target)
        finally:
            temp.unlink(missing_ok=True)
    assert digest(target) == report['sha256']
    receipt = D/'Installation.json'
    write_json(receipt, {'target': str(target), 'sha256': report['sha256'],
                        'input': str(LIVE), 'input_sha256': SHA, 'game_load_checked': False})
    archive = D/'Grozovoi_V51_Delivery.zip'
    files = [MODEL, BASE, receipt, check, D/'Parts_Physics.csv', Path(__file__)]
    with ZipFile(archive, 'w', ZIP_DEFLATED, compresslevel=8) as z:
        for f in files:
            z.write(f, f.name)
    with ZipFile(archive) as z:
        assert z.testzip() is None and all(z.read(f.name) == f.read_bytes() for f in files)
    print(target, report['sha256'])


if __name__ == '__main__':
    (publish if '--publish' in sys.argv else build)()
