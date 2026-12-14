from collections import Counter
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import re
import sys

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'petro_armor_box'))
from survey import E, hf, ng, np

source=here/'input.na'
live=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V30_Hollow_Gun_Foundations_180.na'
target=here.parents[1]/'outputs/Petropavlovsk_V30_Superstructure_Physics.na'
original_hash='dc44b4f7f293d5aee85b8c3a0de328af829549cb12a68ef1546aea71ea29b238'
assert hf(source)==hf(live)==original_hash
raw=source.read_bytes()
root=E.fromstring(raw)
ship=root.find('ship')
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
groups={g.get('hotkey'):set(map(int,g.get('ids').split(',')))
        for g in ship.findall('./partGroups/group')}
assert groups['9']==groups['4']|groups['5'] and not groups['4']&groups['5']

# The save has three original structural plates which are no longer in a
# group. Their exact reflected meshes still match the opposite-side members.
symmetry={655:15550,659:15666,788:15532}
for left,right in symmetry.items():
    assert right in groups['4'] and all(left not in ids for ids in groups.values())
    a=ng.mesh(parts[left])[0]*[-1,1,1]
    b=ng.mesh(parts[right])[0]
    d=np.linalg.norm(a[:,None,:]-b[None,:,:],axis=-1)
    assert max(d.min(axis=0).max(),d.min(axis=1).max())<3e-6

# The tall piles in the front and aft mast surveys remain outside the physics
# change. Only the qualifying 701 mast pieces have to be excluded explicitly.
mast={14995,14999,15000,15966,16020,16021,16169,16170}
scope=groups['9']|symmetry.keys()
qualifying=set()
metrics={}
for i in scope:
    p=parts[i]
    if p.get('id')!='701' or p.get('ignorePhysics')!='true':
        continue
    vertices,faces=ng.mesh(p)
    volume=abs(ng.volume(vertices,faces))
    t=vertices[faces]
    two_areas=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)
    largest_face=float(two_areas.reshape(6,2).sum(axis=1).max()/2)
    if volume>=.20 and largest_face>=1.5:
        qualifying.add(i)
        metrics[i]=(volume,largest_face)
assert mast<=qualifying and len(qualifying)==153
selected=qualifying-mast
assert len(selected)==145
for left,right in symmetry.items():
    assert {left,right}<=selected

part_tags=re.compile(rb'<part\b[^<>]+>')
instance=re.compile(rb'\binstanceId="(\d+)"')
ignore=re.compile(rb'\s+ignorePhysics="true"')
edited={}
def enable(match):
    tag=match[0]
    iid=instance.search(tag)
    if iid is None or int(iid[1]) not in selected:
        return tag
    key=int(iid[1])
    assert key not in edited
    new,n=ignore.subn(b'',tag)
    assert n==1
    edited[key]=(tag,new)
    return new

output=part_tags.sub(enable,raw)
assert set(edited)==selected
new_root=E.fromstring(output)
new_ship=new_root.find('ship')
new_parts={int(p.get('instanceId')):p for p in new_ship.findall('part')}
assert len(parts)==len(new_parts)==6871 and list(parts)==list(new_parts)
assert ship.attrib==new_ship.attrib and root.attrib==new_root.attrib
assert E.tostring(ship.find('partGroups'))==E.tostring(new_ship.find('partGroups'))
for i,p in parts.items():
    other=new_parts[i]
    if i in selected:
        assert other.get('ignorePhysics') is None
        p.attrib.pop('ignorePhysics')
    assert E.tostring(p)==E.tostring(other)
assert all(new_parts[i].get('ignorePhysics')=='true' for i in mast)

assert hf(live)==original_hash
with target.open('xb') as f:
    f.write(output)
assert target.read_bytes()==output
zip_path=target.with_suffix('.zip')
with ZipFile(zip_path,'x',ZIP_DEFLATED,compresslevel=9) as z:
    z.write(target,target.name)
with ZipFile(zip_path) as z:
    assert z.read(target.name)==output
print('Enabled',len(selected),'group4',len(selected&groups['4']),'group5',len(selected&groups['5']),
      'ungrouped mirrors',len(selected&symmetry.keys()),'mast excluded',len(mast))
print('Save hash',hf(target),'Zip hash',hf(zip_path),'Zip bytes',zip_path.stat().st_size)
