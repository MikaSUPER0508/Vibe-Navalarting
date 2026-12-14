from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'petro_armor_box'))
from survey import E, col, hf, ng

source = here/'input.na'
live = Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V30_Hull_Refined.na'
target = here.parents[1]/'outputs/Petropavlovsk_V30_Lower_Hull_Armor40.na'
assert hf(source)==hf(live)=='4474c3da62658c837a81e6c51cc8347e23e315185920d6098974d82fb3c4b19a'
root=E.parse(source).getroot()
ship=root.find('ship')
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
below_group,=[g for g in ship.findall('./partGroups/group') if g.get('hotkey')=='3']
hull_ids={int(i) for i in below_group.get('ids').split(',')}
marker,=[i for i,p in parts.items() if col(p)=='FFFF00']
assert marker==13616 and marker in hull_ids and parts[marker].get('id')=='701'

bounds={}
for i in hull_ids:
    part=parts[i]
    assert part.get('id')=='701'
    vertices,_=ng.mesh(part)
    bounds[i]=(float(vertices[:,1].min()),float(vertices[:,1].max()))
cut=bounds[marker][1]
tol=.00015
target_ids={i for i,(_,top) in bounds.items() if top<=cut+tol}
crossings={i for i,(bottom,top) in bounds.items() if bottom<cut-tol and top>cut+tol}
same_layer={i for i in target_ids if abs(bounds[i][1]-cut)<=tol}
assert marker in same_layer and len(same_layer)==44
assert len(target_ids)==408 and len(crossings)==16 and abs(cut+3.8000488)<1e-9
prior=Counter(parts[i].find('armor').get('value') for i in target_ids)
for i in target_ids:
    parts[i].find('armor').set('value','40')

E.indent(root,space='  ')
raw=E.tostring(root,encoding='utf-8')+b'\n'
result=E.fromstring(raw).find('ship')
verified={int(p.get('instanceId')):p for p in result.findall('part')}
assert list(verified)==list(parts) and len(parts)==6776
original_root=E.parse(source).getroot()
E.indent(original_root,space='  ')
original=original_root.find('ship')
assert original.attrib==result.attrib
assert E.tostring(original.find('partGroups'))==E.tostring(result.find('partGroups'))
for part in original.findall('part'):
    i=int(part.get('instanceId'))
    clone=verified[i]
    if i in target_ids:
        assert clone.find('armor').get('value')=='40'
        part.find('armor').set('value','40')
    assert E.tostring(part)==E.tostring(clone)
assert hf(source)==hf(live)
with target.open('xb') as f:
    f.write(raw)
backup=target.with_suffix('.zip')
with ZipFile(backup,'x',ZIP_DEFLATED,compresslevel=9) as z:
    z.write(target,target.name)
with ZipFile(backup) as z:
    assert z.read(target.name)==raw==target.read_bytes()
print('Marker',marker,'upper boundary Y',cut,'same layer',len(same_layer),'changed total',len(target_ids),'spans boundary',len(crossings))
print('Previous armor',prior)
print('Save SHA256',hf(target),'backup SHA256',hf(backup),'backup bytes',backup.stat().st_size)
