from itertools import product
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import math
import re
import sys

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'petro_armor_box'))
from survey import E, hf, ng, np, vec

source=here/'input.na'
live=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V30_Solid_Main_Gun_Foundations_726.na'
target=here.parents[1]/'outputs/Petropavlovsk_V30_Compact_Ballast.na'
original_hash='cac7338a57b1ab7ff49016c5d986445cfc02ce602915c566f9488a34a63cf88c'
assert hf(source)==hf(live)==original_hash
raw=source.read_bytes()
ship=E.fromstring(raw).find('ship')
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
i,=[i for i,p in parts.items() if p.find('armor').get('value')=='600']
assert i==1044 and len(parts)==6779
part=parts[i]
assert part.get('id')=='0' and part.get('ignorePhysics') is None
d=part.find('data')
assert vec(part,'scale').tolist()==[1.,1.,1.]
assert all(float(d.get(k))==0. for k in ('backWidth','frontSpread','backSpread'))
assert d.get('heightOffset')=='-1'
axes=('length','height','frontWidth')
f=np.float32
sizes=np.array([d.get(k) for k in axes],dtype=np.float32)

def density(mm):
    return min(f(100),max(f(.1),f(max(mm,0))*f(.008)))

def volume(size):
    length, height, width=map(f,size)
    return max(f(.01),(height*length)*width)

def weight(size,mm):
    return f(volume(size)*density(mm))

old_armor=600
new_armor=12500
assert density(new_armor)==100 and density(new_armor-1)<100
mass=weight(sizes,old_armor)
for candidate in range(new_armor,old_armor-1,-1):
    target_volume=f(mass/density(candidate))
    adjacent=(np.nextafter(target_volume,f(0)),target_volume,np.nextafter(target_volume,f('inf')))
    if any(f(v*density(candidate))==mass for v in adjacent):
        new_armor=candidate
        break
assert new_armor==12496
ratio=(float(density(old_armor))/float(density(new_armor)))**(1/3)
ideal=sizes.astype(float)*ratio

def nearby(value):
    bits=int(np.array(f(value)).view(np.uint32))
    return np.array([bits+j for j in range(-8,9)],dtype=np.uint32).view(np.float32)

matches=(x for x in product(*(nearby(n) for n in ideal)) if weight(x,new_armor)==mass)
best=min(matches,key=lambda x:(float(volume(x)),sum(((float(a)-b)/b)**2 for a,b in zip(x,ideal))))
fmt=lambda v:format(float(v),'.9g')
updated_sizes={key:fmt(v) for key,v in zip(axes,best)}
for key,val in updated_sizes.items():
    d.set(key,val)
part.find('armor').set('value',str(new_armor))
vertices,faces=ng.mesh(part)
assert ng.volume(vertices,faces)>0 and np.array_equal(vec(part),np.array([0.,-2.517223,-10.3]))

pattern=re.compile(rb'<part\b(?=[^<>]*\binstanceId="1044")[^<>]*>.*?</part>',re.S)
match,=pattern.finditer(raw)
block=match[0]
def edit_attr(block,name,value):
    pattern=rb'(\b'+name.encode('ascii')+rb'=")[^"]*(")'
    block,n=re.subn(pattern,lambda m:m[1]+value.encode('ascii')+m[2],block)
    assert n==1
    return block
for key,value in updated_sizes.items():
    block=edit_attr(block,key,value)
block=edit_attr(block,'value',str(new_armor))
written=raw[:match.start()]+block+raw[match.end():]
verified=E.fromstring(written).find('ship')
saved={int(p.get('instanceId')):p for p in verified.findall('part')}
assert list(saved)==list(parts)
assert E.tostring(verified.find('partGroups'))==E.tostring(ship.find('partGroups'))
assert verified.attrib==ship.attrib
assert all(E.tostring(p)==E.tostring(saved[n]) for n,p in parts.items())
check=saved[i]
actual=[f(check.find('data').get(key)) for key in axes]
assert weight(actual,int(check.find('armor').get('value')))==mass
assert np.array_equal(vec(check),vec(part))
assert hf(live)==original_hash
with target.open('xb') as output:
    output.write(written)
backup=target.with_suffix('.zip')
with ZipFile(backup,'x',ZIP_DEFLATED,compresslevel=9) as z:
    z.write(target,target.name)
with ZipFile(backup) as z:
    assert z.read(target.name)==written==target.read_bytes()
print('Dimensions original',sizes.tolist(),'new',updated_sizes,'factor',ratio)
print('Computed volume',float(volume(sizes)),'->',float(volume(actual)),
      'mesh volume',ng.volume(vertices,faces),'mass',float(mass))
print('SAVE',hf(target),'ZIP',hf(backup))

