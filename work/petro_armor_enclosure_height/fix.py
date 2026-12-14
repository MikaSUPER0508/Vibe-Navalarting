from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'petro_armor_box'))
from build_box import E, col, hf, ng, np, xyz

inp=here/'input.na'
live=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_ARMORTEST_Armor_Box_Turret_Enclosure.na'
out=here.parents[1]/'outputs/Petropavlovsk_ARMORTEST_Armor_Box_Turret_Enclosure_Height_Fixed.na'
start_hash='8d9f5e474160c205db769ee217d616b0d59e5b80d74b72ca8efe46e16fcb72df'
assert hf(inp)==start_hash
root=E.parse(inp).getroot()
ship=root.find('ship')
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
marker,=[i for i,p in parts.items() if col(p)=='0000FF']
assert marker==14272
marker_v,_=ng.mesh(parts[marker])
height=float(marker_v[:,1].max())

group,=[g for g in ship.findall('./partGroups/group') if g.get('name')=='Turret enclosure']
group_ids=list(map(int,group.get('ids').split(',')))
walls=[]
roofs=[]
tolerance=2e-5
original={i:ng.mesh(parts[i])[0] for i in group_ids}
for i,v in original.items():
    assert parts[i].get('id')=='701'
    if np.ptp(v[:,1]) < .11:
        roofs.append(i)
    else:
        walls.append(i)
assert len(roofs)==18 and len(walls)==2 and marker not in group_ids

undersides=[]
for i in roofs:
    part=parts[i]
    pos=part.find('position')
    dy=height-original[i][:,1].max()
    assert np.allclose(original[i][:,1].max(),3.30,atol=tolerance,rtol=0)
    pos.set('y',ng.fmt(float(pos.get('y'))+dy,9))
    v,_=ng.mesh(part)
    assert np.allclose(v[:,1].max(),height,atol=1e-8,rtol=0)
    assert np.array_equal(v[:,[0,2]],original[i][:,[0,2]])
    undersides.append(float(v[:,1].min()))
assert np.ptp(undersides)<1e-7
underside=float(np.mean(undersides))

for i in walls:
    part=parts[i]
    v=original[i]
    assert np.allclose(v[:,1].min(),-3.800049,atol=tolerance,rtol=0)
    assert np.allclose(v[:,1].max(),3.1999507,atol=tolerance,rtol=0)
    pos=part.find('position')
    data=part.find('vertexData')
    # Retain the original planar end cuts in X/Z at the arrow bulkheads.
    # Recenter along Y for floating-point accuracy in the game.
    pos_y=(v[:,1].min()+underside)/2
    pos.set('y',ng.fmt(pos_y,9))
    for tag,point in zip(ng.PRE,v):
        y=underside if abs(point[1]-v[:,1].max())<tolerance else point[1]
        data.set(tag+'y',ng.fmt(y-pos_y,9))
    actual,_=ng.mesh(part)
    assert np.array_equal(actual[:,[0,2]],v[:,[0,2]])
    assert abs(actual[:,1].min()-v[:,1].min())<1e-8
    assert abs(actual[:,1].max()-underside)<1e-8

E.indent(root,space='  ')
raw=E.tostring(root,encoding='utf-8')+b'\n'
verified=E.fromstring(raw).find('ship')
saved={int(p.get('instanceId')):p for p in verified.findall('part')}
assert saved.keys()==parts.keys() and verified.attrib==ship.attrib
assert len(saved)==645
assert E.tostring(verified.find('partGroups'))==E.tostring(ship.find('partGroups'))
fresh=E.parse(inp).getroot()
E.indent(fresh,space='  ')
original_parts={int(p.get('instanceId')):p for p in fresh.find('ship').findall('part')}
assert all(E.tostring(saved[i])==E.tostring(original_parts[i]) for i in saved if i not in group_ids)
for i in roofs+walls:
    v,f=ng.mesh(saved[i])
    assert ng.volume(v,f)>1e-6 and v[:4,2].mean()>v[4:,2].mean()
    top=height if i in roofs else underside
    assert abs(v[:,1].max()-top)<1e-8
    assert saved[i].find('armor').attrib==original_parts[i].find('armor').attrib
    assert saved[i].find('color').attrib==original_parts[i].find('color').attrib
assert hf(live)==start_hash
with out.open('xb') as f:
    f.write(raw)
assert out.read_bytes()==raw
print(f'Marker {marker}, top {height:.9f}; roof sections {len(roofs)}')
print(f'Wall tops {underside:.9f}; walls {walls}; wall bottoms {original[walls[0]][:,1].min():.9f}')
print('Bytes',len(raw),'SHA256',hf(out))
