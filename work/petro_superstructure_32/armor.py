from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import re
import sys

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'petro_armor_box'))
from survey import E, col, hf, ng, np

source=here/'input.na'
live=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V30_Secondary_Gun_Foundations.na'
target=here.parents[1]/'outputs/Petropavlovsk_V30_Superstructure_Deck_Armor.na'
start='59f148689c90e414ef3db018c61c5e5e3e567b55447fd10939de3668847035e4'
assert hf(source)==hf(live)==start
raw=source.read_bytes()
root=E.fromstring(raw)
ship=root.find('ship')
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
groups={g.get('hotkey'):set(map(int,g.get('ids').split(','))) for g in ship.findall('./partGroups/group')}
upper=groups['4']|groups['5']
assert upper==groups['9'] and len(upper)==2766
grouped=set().union(*groups.values())

source_geometry=defaultdict(list)
for i in upper:
    p=parts[i]
    if p.get('id') in ('0','701'):
        a=ng.mesh(p)[0]
        source_geometry[(p.get('id'),col(p))].append((a.mean(0),a))

mirrors={}
tolerance=.00006
for i in parts.keys()-grouped:
    p=parts[i]
    kind=p.get('id')
    if kind not in ('0','701'):
        continue
    a=ng.mesh(p)[0]*[-1,1,1]
    center=a.mean(0)
    if abs(center[0])<.01:
        continue
    for mean,b in source_geometry[(kind,col(p))]:
        if np.max(np.abs(center-mean))>tolerance:
            continue
        d=np.linalg.norm(a[:,None]-b[None,:],axis=2)
        if max(d.min(0).max(),d.min(1).max())<tolerance:
            mirrors[i]=True
            break
assert len(mirrors)==19
upper.update(mirrors)
red_deck={i for i,p in parts.items() if col(p)=='503435'}
wooden={i for i,p in parts.items() if p.find('color').get('deckType')=='Wooden'}
assert len(red_deck)==580 and len(wooden)==20 and not red_deck&wooden
assert red_deck&groups['1'] and wooden&groups['1']
assert not (upper|red_deck|wooden)&(groups['2']|groups['3']|groups['6']|groups['8'])
target_armor=dict.fromkeys(upper|red_deck,'32')
target_armor.update(dict.fromkeys(wooden,'50'))
current={i:p.find('armor').get('value') for i,p in parts.items()}
changes={i:v for i,v in target_armor.items() if v!=current[i]}

part_re=re.compile(rb'<part\b[^<>]*>.*?</part>',re.S)
id_re=re.compile(rb'\binstanceId="(\d+)"')
value_re=re.compile(rb'(<armor\b[^<>]*?\bvalue=")[^"]+(")')
updated=set()
def set_armor(match):
    block=match[0]
    identity=id_re.search(block.partition(b'>')[0])
    assert identity is not None
    i=int(identity[1])
    if i not in changes:
        return block
    new,count=value_re.subn(lambda m:m[1]+changes[i].encode('ascii')+m[2],block)
    assert count==1 and i not in updated
    updated.add(i)
    return new
out=part_re.sub(set_armor,raw)
assert updated==changes.keys()

verified=E.fromstring(out).find('ship')
saved={int(p.get('instanceId')):p for p in verified.findall('part')}
assert list(saved)==list(parts) and len(saved)==6872
assert verified.attrib==ship.attrib
assert E.tostring(verified.find('partGroups'))==E.tostring(ship.find('partGroups'))
for i,p in parts.items():
    actual=saved[i]
    expected=target_armor.get(i,current[i])
    assert actual.find('armor').get('value')==expected
    if i in changes:
        p.find('armor').set('value',expected)
    assert E.tostring(p)==E.tostring(actual)
assert hf(live)==start
with target.open('xb') as f:
    f.write(out)
backup=target.with_suffix('.zip')
with ZipFile(backup,'x',ZIP_DEFLATED,compresslevel=9) as f:
    f.write(target,target.name)
with ZipFile(backup) as f:
    assert f.read(target.name)==out==target.read_bytes()
print('Upper',len(upper),'Red deck paint',len(red_deck),'Wooden',len(wooden),'Red in upper',len(red_deck&upper),
      'Previously 32',len(upper-set(changes)))
print('Updated',len(changes),Counter(changes.values()),'Targets',len(target_armor))
print('SAVE',hf(target),'ZIP',hf(backup))
