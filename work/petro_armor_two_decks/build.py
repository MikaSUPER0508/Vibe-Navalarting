from copy import deepcopy
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'petro_armor_box'))
from survey import E, col, hf, ng, np, parse

source = here / 'input.na'
live = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_ARMORTEST_Armor_Box_Turret_Enclosure_Height_Fixed.na'
previous = here.parent / 'petro_armor_enclosure_height/input.na'
target = here.parents[1] / 'outputs/Petropavlovsk_ARMORTEST_Armor_Box_Two_Decks.na'
assert hf(source) == 'adf51c02d0b155641c770bbb1f321207595c093277f1679f48dfe7ed50272842'
assert hf(previous) == '8d9f5e474160c205db769ee217d616b0d59e5b80d74b72ca8efe46e16fcb72df'

root = E.parse(source).getroot()
ship = root.find('ship')
parts = {int(p.get('instanceId')):p for p in ship.findall('part')}
_, before_lowering = parse(previous)
groups = ship.find('partGroups')
enclosure, = [g for g in groups if g.get('name') == 'Turret enclosure']
members = [int(i) for i in enclosure.get('ids').split(',')]
marker, = [p for p in parts.values() if col(p)=='0000FF']
lower_y = ng.mesh(marker)[0][:,1].max()
tolerance = 2e-5

def extent(p):
    return ng.mesh(p)[0]

lower_deck = {}
for i in members:
    v = extent(parts[i])
    if np.ptp(v[:,1]) < .11:
        assert abs(v[:,1].max()-lower_y) < tolerance
        lower_deck[i] = v
assert len(lower_deck) == 18

upper = {}
for i, low in lower_deck.items():
    p = deepcopy(before_lowering[i])
    high = extent(p)
    assert col(p)==col(parts[i]) and p.find('armor').attrib==parts[i].find('armor').attrib
    assert abs(high[:,1].max()-3.30) < tolerance
    assert abs(np.ptp(high[:,1])-np.ptp(low[:,1]))<tolerance
    assert np.array_equal(high[:,[0,2]],low[:,[0,2]])
    assert ng.volume(high,ng.F)>1e-6
    assert high[:4,2].mean()>high[4:,2].mean()
    new_id = max(parts) + len(upper) + 1
    p.set('instanceId',str(new_id))
    upper[i] = p

for index in reversed(range(len(ship))):
    p = ship[index]
    if p.tag=='part' and int(p.get('instanceId')) in upper:
        ship.insert(index+1,upper[int(p.get('instanceId'))])

upper_group, = [g for g in groups if g.get('name')=='Hull above waterline']
existing_ids = upper_group.get('ids').split(',')
added_ids = [p.get('instanceId') for p in upper.values()]
upper_group.set('ids',','.join(existing_ids + added_ids))

# Each restored panel shares its full longitudinal side edge, including both
# elevations of the joint, with the original wing panels.
all_upper = np.concatenate([extent(p) for p in parts.values()
                            if p.get('id')=='701'
                            and abs(extent(p)[:,1].max()-3.3)<tolerance
                            and np.ptp(extent(p)[:,1])<.11])
for p in upper.values():
    v = extent(p)
    seam = v[np.abs(np.abs(v[:,0])-5.6)<tolerance]
    assert len(seam) in (4,8)
    assert all(np.min(np.linalg.norm(all_upper-point,axis=1))<tolerance for point in seam)

# At non-turret stations, a vertical ray down the centre must cross the
# restored upper deck and the blue-height central deck, with air between.
sample_z = (-50.5,-32.25,-12.25,2.5,18.5,41.875)
test_x = (-3.2,0.21,3.2)
new_parts = list(upper.values())
for z in sample_z:
    for x in test_x:
        hit_y = []
        for p in new_parts+[parts[i] for i in lower_deck]:
            v,f = ng.mesh(p)
            if v[:,0].min() <= x <= v[:,0].max() and v[:,2].min() <= z <= v[:,2].max():
                hits = ng.ray_hits(np.array([x,5.,z]),np.array([0.,-1.,0.]),v[f])
                hit_y.extend(5.-np.asarray(hits))
        assert len(hit_y)==4
        hit_y.sort()
        assert abs(hit_y[-1]-3.3)<tolerance and abs(hit_y[1]-lower_y)<tolerance
        assert hit_y[2]-hit_y[1]>1.79

E.indent(root,space='  ')
raw = E.tostring(root,encoding='utf-8')+b'\n'
verified = E.fromstring(raw).find('ship')
saved = {int(p.get('instanceId')):p for p in verified.findall('part')}
assert len(saved)==len(verified.findall('part'))==663
assert saved.keys()==parts.keys()|set(map(int,added_ids))
assert all(E.tostring(saved[i])==E.tostring(p) for i,p in parts.items())
for p in new_parts:
    saved_p = saved[int(p.get('instanceId'))]
    assert np.array_equal(extent(saved_p),extent(p))
for g in verified.findall('./partGroups/group'):
    ids = list(map(int,g.get('ids').split(',')))
    assert len(set(ids))==len(ids) and set(ids)<=saved.keys()
    assert int(g.get('primary')) in ids
assert hf(source)==hf(live)
with target.open('xb') as f:
    f.write(raw)
assert target.read_bytes()==raw
print(f'Added {len(new_parts)} upper deck sections at Y=3.30; kept {len(lower_deck)} lower deck sections at Y={lower_y:.7f}')
print(f'Verified {len(sample_z)*len(test_x)} vertical sections and all wing seams')
print('Bytes',len(raw),'SHA256',hf(target))
