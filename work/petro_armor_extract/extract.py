from pathlib import Path
from collections import Counter
from copy import deepcopy
import hashlib
import re
import xml.etree.ElementTree as ET

D = Path(__file__).resolve().parent
LIVE = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_ARMORTEST.na'
OUT = D.parents[1] / 'outputs/Petropavlovsk_ARMORTEST_Red_Green_Hull.na'
INPUT = D / 'input.na'
COLORS = {'FF0000', '00FF00'}
HULL_GROUPS = {'0', '2', '3'}
EXPECTED = Counter({'FF0000': 169, '00FF00': 336})

def track_part_id(p):
    return int(p.get('instanceId'))

def group_ids(g):
    return [int(i) for i in g.get('ids').split(',') if i]

def paint(p):
    return p.find('color').get('hex').upper()

def main():
    original = INPUT.read_bytes()
    assert original == LIVE.read_bytes()
    ship = ET.fromstring(original).find('ship')
    groups = ship.find('partGroups')
    hull_ids = {i for g in groups if g.get('hotkey') in HULL_GROUPS for i in group_ids(g)}
    selected = {track_part_id(p): p for p in ship.findall('part')
                if track_part_id(p) in hull_ids and paint(p) in COLORS}
    assert Counter(paint(p) for p in selected.values()) == EXPECTED
    assert all(p.get('id') == '701' for p in selected.values())
    decoration = [track_part_id(p) for p in ship.findall('part')
                  if paint(p) in COLORS and track_part_id(p) not in hull_ids]
    assert len(decoration) == 10

    part_pattern = re.compile(rb'^    <part\b[^>]*\binstanceId="(\d+)"[^>]*>.*?^    </part>\r?\n', re.M | re.S)
    blocks = {}
    original_parts = list(part_pattern.finditer(original))
    assert len(original_parts) == len(ship.findall('part'))
    for m in original_parts:
        key = int(m[1])
        if key in selected:
            blocks[key] = m[0]
    assert blocks.keys() == selected.keys()

    # Retain the original part XML verbatim, including painted color,
    # armor, pivot, scale, orientation and local vertex data.
    shell = ET.Element('root')
    header = ET.SubElement(shell, 'ship', ship.attrib)
    header.set('description', 'ARMORTEST | Red 255 and Green 255 hull extract')
    header.set('alwaysgeneratenewthumbnail', 'True')
    new_groups = ET.SubElement(header, 'partGroups')
    for g in groups:
        ids = [i for i in group_ids(g) if i in selected]
        if not ids:
            continue
        element = deepcopy(g)
        primary = int(g.get('primary'))
        element.set('primary', str(primary if primary in ids else ids[0]))
        element.set('ids', ','.join(map(str, ids)))
        new_groups.append(element)
    ET.indent(shell, space='  ')
    payload = ET.tostring(shell, encoding='utf-8') + b'\n'
    payload = payload.replace(b'\n', b'\r\n')
    anchor = b'    <partGroups>'
    assert payload.count(anchor) == 1
    payload = payload.replace(anchor,b''.join(blocks.values()) + anchor,1)
    parsed = ET.fromstring(payload).find('ship')
    verified = {track_part_id(p):p for p in parsed.findall('part')}
    assert verified.keys() == selected.keys()
    assert Counter(paint(p) for p in verified.values()) == EXPECTED
    assert {int(m[1]):m[0] for m in part_pattern.finditer(payload)} == blocks
    assert len(parsed.findall('part')) == len(verified)
    for g in parsed.findall('./partGroups/group'):
        assert set(group_ids(g)) <= verified.keys()
        assert int(g.get('primary')) in group_ids(g)
    assert original == LIVE.read_bytes()

    with OUT.open('xb') as f:
        f.write(payload)
    assert OUT.read_bytes() == payload
    print('PARTS',sum(EXPECTED.values()),dict(EXPECTED),'Excluded decorations',len(decoration))
    print('SHA256',hashlib.sha256(payload).hexdigest())
    print('BYTES',len(payload))

if __name__ == '__main__':
    main()
