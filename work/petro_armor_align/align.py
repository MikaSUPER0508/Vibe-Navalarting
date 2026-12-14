from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'petro_armor_box'))
from build_box import col, E, hf, lateral, ng, np, parse, topology_rotations, write_part

original_path = here.parent / 'petro_armor_box/input.na'
live = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_ARMORTEST_Armor_Box.na'
output_path = here.parents[1] / 'outputs/Petropavlovsk_ARMORTEST_Armor_Box_Aligned.na'
input_path = here / 'input.na'
root = E.parse(input_path).getroot()
ship = root.find('ship')
parts = {int(part.get('instanceId')):part for part in ship.findall('part')}
_, original = parse(original_path)
_, previous = parse(here / 'baseline.na')
assert hf(here / 'baseline.na') == 'f08b77ee35d0f57a94985520923588aa4e25b215b966f5eb909096d67b09fca6'
assert hf(original_path) == 'bd719b7dd183894fb8f6d2418d65d49d3632cd96997e8580ee1f8de3b79d34aa'

def points(part):
    return ng.mesh(part)[0]

def corners(vertices):
    return vertices[np.lexsort((vertices[:,0],vertices[:,1],vertices[:,2].round(4)))]

orders = topology_rotations()
adjacent = dict(zip(previous, list(previous)[1:]))
yellow = {i for i, part in parts.items() if col(part) == 'FFFF00'}
removed = {}
transformed = {}
whole_extents = []
for left in sorted(yellow & original.keys()):
    right = adjacent[left]
    assert right in yellow and right not in original
    a, b = (parts[i] for i in (left, right))
    a_verts, b_verts = points(a), points(b)
    whole = points(original[left])
    half_width = np.abs(whole[:,0]).max()
    assert half_width < 1 and abs(a_verts[:,0].max()) < .0001 and abs(b_verts[:,0].min()) < .0001
    for e, before, side in zip((a,b),(a_verts,b_verts),lateral(whole,1)):
        assert np.allclose(before, points(previous[int(e.get('instanceId'))]), atol=.00007, rtol=0)
        expected = corners(side)
        got = corners(points(previous[int(e.get('instanceId'))]))
        assert np.allclose(got, expected, atol=.00007, rtol=0)
    assert a.find('armor').attrib == b.find('armor').attrib
    result, oriented, _ = write_part(a,left,whole,a.find('armor').get('value'),orders)
    transformed[left] = result
    removed[right] = left
    whole_extents.append(2*half_width)
    assert np.allclose(corners(oriented),corners(whole),atol=1e-8,rtol=0)
assert yellow == set(transformed) | set(removed) and len(removed) == 40

# The blue cap closes the same forward station as the immediately lower cap.
blue_cap_id = 6
blue = parts[blue_cap_id]
original_blue = points(blue)
bottom_y = original_blue[:,1].min()
nearby_caps = {}
for key, part in parts.items():
    if col(part) != '00FF00' or part.find('armor').get('value') != blue.find('armor').get('value'):
        continue
    verts = points(part)
    if (abs(verts[:,1].max()-bottom_y) < .0001 and
            abs(verts[:,2].max()-original_blue[:,2].min()) < .001 and
            np.ptp(verts[:,2]) < .3 and verts[:,0].min() < 0 < verts[:,0].max()):
        nearby_caps[key] = verts
assert len(nearby_caps) == 1
green_id, green = next(iter(nearby_caps.items()))
front_z, rear_z = green[:,2].max(), green[:,2].min()
new_blue = original_blue.copy()
new_blue[:4,2] = front_z
new_blue[4:,2] = rear_z

for index, (x,y,z) in enumerate(new_blue):
    side = points(parts[1 if x>0 else 3])
    right = x > 0
    limit = np.isclose(side[:,1], y, atol=.00002, rtol=0)
    layer = side[limit]
    assert len(layer) == 4
    aft, fore = layer[:,2].min(), layer[:,2].max()
    bounds = []
    for station in (aft, fore):
        edge = layer[np.isclose(layer[:,2],station,atol=.00002,rtol=0),0]
        assert len(edge) == 2
        bounds.append(float(np.min(edge) if right else np.max(edge)))
    new_blue[index,0] = np.interp(z, (aft,fore), bounds)
    if abs(y-bottom_y) < .00001:
        edge = green[np.isclose(green[:,2],z,atol=.00002,rtol=0)
                     & np.isclose(green[:,1],y,atol=.00002,rtol=0)]
        assert len(edge) == 2
        match = edge[np.argmax(edge[:,0]) if right else np.argmin(edge[:,0])]
        assert np.max(np.abs(new_blue[index]-match)) < .0001

transformed[blue_cap_id], _, _ = write_part(blue,blue_cap_id,new_blue,blue.find('armor').get('value'),orders)

for index in reversed(range(len(ship))):
    element = ship[index]
    if element.tag != 'part':
        continue
    key = int(element.get('instanceId'))
    if key in removed:
        del ship[index]
    elif key in transformed:
        ship[index] = transformed[key]

for group in ship.findall('./partGroups/group'):
    ids = [int(value) for value in group.get('ids').split(',') if value]
    resolved = list(dict.fromkeys(removed.get(key,key) for key in ids))
    if resolved != ids:
        group.set('ids', ','.join(map(str,resolved)))
        primary = int(group.get('primary'))
        group.set('primary', str(removed.get(primary,primary)))
    assert int(group.get('primary')) in resolved
    assert set(resolved) <= parts.keys() - removed.keys()

E.indent(root,space='  ')
raw = E.tostring(root,encoding='utf-8') + b'\n'
verified = E.fromstring(raw).find('ship')
assert verified.attrib == ship.attrib
out_parts = {int(p.get('instanceId')):p for p in verified.findall('part')}
assert len(out_parts) == len(parts) - len(removed) == 580
assert out_parts.keys() == parts.keys() - removed.keys()

for key, p in out_parts.items():
    original_part = parts[key]
    assert p.attrib == original_part.attrib
    assert p.find('armor').attrib == original_part.find('armor').attrib
    assert p.find('color').attrib == original_part.find('color').attrib
    if key not in transformed:
        assert [(e.tag,e.attrib) for e in p] == [(e.tag,e.attrib) for e in original_part]
    v = points(p)
    assert v[:4,2].mean() > v[4:,2].mean()
    if col(p) == 'FF0000':
        assert p.find('armor').get('value') == '76'

checked_blue = points(out_parts[blue_cap_id])
assert np.allclose(checked_blue[:4,2],front_z,atol=1e-7,rtol=0)
assert np.allclose(checked_blue[4:,2],rear_z,atol=1e-7,rtol=0)
assert hf(live) == hf(input_path)
with output_path.open('xb') as save:
    save.write(raw)
assert output_path.read_bytes() == raw
print(f'parts {len(out_parts)}; yellow pairs restored {len(removed)}; maximum whole width {max(whole_extents):.6f}')
print(f'blue {blue_cap_id} green {green_id}; front Z {front_z:.8f}; rear Z {rear_z:.8f}')
print(f'bytes {len(raw)}; SHA256 {hf(output_path)}')
