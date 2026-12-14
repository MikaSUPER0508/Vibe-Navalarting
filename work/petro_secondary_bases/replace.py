from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import sys

here=Path(__file__).resolve().parent
outputs=here.parents[1]/'outputs'
sys.path.insert(0,str(here.parent/'petro_armor_box'))
from survey import E, col, hf, ng, np, parse, vec

source=here/'input.na'
live=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V30_Gun_Foundations_1p2m.na'
previous=outputs/'Petropavlovsk_V30_Gun_Foundations_1p2m.na'
target=outputs/'Petropavlovsk_V30_Secondary_Gun_Foundations.na'
start='3da2228bc22ef44a5c5cb601b06f0694864b69fd866f41d8c7eac5d2987aac64'
assert hf(source)==hf(live)==start
assert hf(previous)=='fe7855bad7b81aa3294dd4910ce0398971367458b4bf5ffe21ea71774a19a0d5'

root=E.parse(source).getroot()
ship=root.find('ship')
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
_,before_marker=parse(previous)
marker,=[i for i,p in parts.items() if col(p)=='00FF00']
assert marker==1840
template=parts[marker]
group,=[g for g in ship.findall('./partGroups/group') if g.get('hotkey')=='6']
ids=[int(s) for s in group.get('ids').split(',')]
assert len(ids)==102
secondary={i for i in ids if parts[i].get('id')=='0' and abs(vec(parts[i])[0])>5.}
assert secondary=={1839,1840,1841,1842,1843,1844}
assert all(parts[i].find('armor').get('value')=='180' for i in set(ids)-secondary)
color=deepcopy(before_marker[marker].find('color'))
assert color.attrib=={'hex':'687C88','gloss':'12'}
template_mesh,faces=ng.mesh(template)
radius=float(template.find('data').get('height'))/2
height=float(template.find('data').get('length'))
assert (radius,height)==(2.0501,5.297)
assert template.find('armor').get('value')=='100'
assert all(parts[i].attrib.items() - {('instanceId',str(i))}
           ==template.attrib.items() - {('instanceId',str(marker))} for i in secondary)

replaced={}
for i in sorted(secondary):
    old=parts[i]
    assert i==marker or old.find('color').attrib==color.attrib
    assert old.find('rotation').attrib==template.find('rotation').attrib
    assert old.find('scale').attrib==template.find('scale').attrib
    p=deepcopy(template)
    p.set('instanceId',str(i))
    paint=p.find('color')
    paint.attrib.clear()
    paint.attrib.update(color.attrib)
    pos=p.find('position')
    for axis in 'xz':
        pos.set(axis,old.find('position').get(axis))
    q,f=ng.mesh(p)
    displacement=vec(p)-vec(template)
    assert displacement[1]==0.
    assert np.allclose(q,template_mesh+displacement,atol=2e-9,rtol=0)
    assert np.array_equal(f,faces) and ng.volume(q,f)>0
    assert list(vec(p)[[0,2]])==list(vec(old)[[0,2]])
    replaced[i]=p
    print(i,'axis X/Z',vec(p)[0],vec(p)[2],'base and top Y',float(q[:,1].min()),float(q[:,1].max()))

for index,element in enumerate(ship):
    if element.tag=='part' and int(element.get('instanceId')) in replaced:
        ship[index]=replaced[int(element.get('instanceId'))]

E.indent(root,space='  ')
raw=E.tostring(root,encoding='utf-8')+b'\n'
verified=E.fromstring(raw).find('ship')
saved={int(p.get('instanceId')):p for p in verified.findall('part')}
old_root=E.parse(source).getroot()
E.indent(old_root,space='  ')
old_ship=old_root.find('ship')
old_parts={int(p.get('instanceId')):p for p in old_ship.findall('part')}
assert list(saved)==list(parts) and len(saved)==6872
assert E.tostring(old_ship.find('partGroups'))==E.tostring(verified.find('partGroups'))
assert old_ship.attrib==verified.attrib
assert not any(col(p)=='00FF00' for p in saved.values())
for i,p in saved.items():
    assert E.tostring(p)==E.tostring(replaced[i] if i in secondary else old_parts[i])
assert hf(live)==start
with target.open('xb') as f:
    f.write(raw)
backup=target.with_suffix('.zip')
with ZipFile(backup,'x',ZIP_DEFLATED,compresslevel=9) as z:
    z.write(target,target.name)
with ZipFile(backup) as z:
    assert z.read(target.name)==raw==target.read_bytes()
print('SAVE',hf(target),'ZIP',hf(backup))
