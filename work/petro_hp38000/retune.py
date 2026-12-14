from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json
import math
import re
import sys

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'petro_armor_box'))
from survey import E, hf, ng, np, vec

source=here/'input.na'
live=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V40.na'
target=here.parents[1]/'outputs/Petropavlovsk_V40_HP38000.na'
start='2a042a8fc0941d8a5860e8c5175f5a77d7c95965519d2e9f3573d1766714a176'
assert hf(source)==hf(live)==start
raw=source.read_bytes()
ship=E.fromstring(raw).find('ship')
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
stock=json.loads((here/'prefabs.json').read_text())
mods=json.loads((here/'mods.json').read_text())
bases=json.loads((here/'bases.json').read_text(encoding='utf-8-sig'))
dense=1044
floating=(1045,1046,1119,1149,887)
ballast={dense,*floating}
f=np.float32
floor=f(.1)
ceiling=f(100)

def derived(name,base):
    visited=set()
    while name and name not in visited:
        if name==base:
            return True
        visited.add(name)
        name=bases.get(name)
    return False

def density(a):
    return min(ceiling,max(floor,f(a)*f(.008)))

def scale(p):
    sx,sy,sz=map(f,vec(p,'scale'))
    return abs((sx*sy)*sz)

def hull_volume(p,width=None):
    data=p.find('data')
    max_width=max(f(data.get('backWidth')), f(width if width is not None else data.get('frontWidth')))
    return f(max(f(.01),(f(data.get('height'))*f(data.get('length')))*max_width)*scale(p))

def stats(p):
    kind=p.get('id')
    position=vec(p)
    armor=int(p.find('armor').get('value'))
    # Advanced freeform hull has its own physics provider and stays untouched.
    if kind=='1669' or p.get('isCustomPart'):
        return None
    if kind in mods:
        mod=mods[kind]
        box=np.array(mod['colliders'][0],dtype=np.float32)
        vol=f(f(np.dot(box,box))*scale(p))
        # The default density of registered weapon prefabs is 2, and that
        # of ordinary mod pieces is .25 unless their proxy supplies another.
        rho=2. if 'PartTurretProxy' in mod['components'] else .25
        hp=vol*armor**.3*(.3 if any(x!='PartAttributeProxy' for x in mod['components']) else .2)
        low=hp/2 if 'PartTurretProxy' in mod['components'] else hp
        if p.get('ignorePhysics'):
            low=hp=0
        return position,vol,float(vol)*rho,low,hp
    typ=stock[kind]
    components=typ['components']
    module=any(derived(x,'Module') for x in components)
    armor=armor if typ['cls']==0 else typ['armor']
    if kind=='0':
        v=hull_volume(p)
    elif kind=='701':
        vd=p.find('vertexData')
        points=np.array([[float(vd.get(k+a)) for a in 'xyz'] for k in ng.PRE],dtype=np.float32)
        x,y,z=np.ptp(points,axis=0)
        v=max(f(.01),(x*y)*z)*scale(p)
    else:
        v=f(typ['volume'])*scale(p)
    rho=f(typ['density']) if typ['cls']==4 else density(armor)
    hp=float(v)*armor**.3*(.3 if module else .2)
    if any(derived(x,'Aircraft_Rts') for x in components) or p.get('ignorePhysics') or not typ['physical']:
        hp=0
    return position,v,float(f(v*rho)),hp,hp

baseline={i:stats(p) for i,p in parts.items()}
base_lo=sum(q[3] for q in baseline.values() if q is not None)
base_hi=sum(q[4] for q in baseline.values() if q is not None)
print('Base dock modeled HP',base_lo,base_hi)
old={i:baseline[i] for i in ballast}
old_mass=sum(q[2] for q in old.values())
old_volume=sum(float(q[1]) for q in old.values())
old_mass_moment=sum(q[0]*q[2] for q in old.values())
old_vol_moment=sum(q[0]*float(q[1]) for q in old.values())
old_hp=sum(q[3] for q in old.values())
assert len({tuple(old[i][0]) for i in floating})==1
assert len({old[i][1] for i in floating})==1
assert set(ballast)=={i for i in ballast if parts[i].get('id')=='0' and not parts[i].get('ignorePhysics')}
v_a=float(old[dense][1])
v_b=old_volume-v_a
a,b=min(
    ((round((old_mass-v_b*float(density(soft)))/(v_a*.008)),soft) for soft in range(35,76)),
    key=lambda pair: abs((base_lo+base_hi)/2-old_hp+.2*(v_a*pair[0]**.3+v_b*pair[1]**.3)-38000))
assert 0<a<12500 and 13<=b<a
extra=887
total_rebalanced_volume=float(old[dense][1])+float(old[extra][1])
mass_fixed=sum(float(f(q[1]*density(b))) for p,q in old.items() if p in floating and p!=extra)
needed_mass=old_mass-mass_fixed
next_v_a=(needed_mass-total_rebalanced_volume*float(density(b)))/(float(density(a))-float(density(b)))
next_v_extra=total_rebalanced_volume-next_v_a
assert abs(next_v_a-v_a)<.025

def width_grid(p, volume):
    d=p.find('data')
    norm=float(f(d.get('height'))*f(d.get('length')))*float(scale(p))
    value=np.array(f(volume/norm)).view(np.uint32).item()
    return np.array([value+j for j in range(-27,28)],dtype=np.uint32).view(np.float32)

def candidate(wa,wb):
    va=float(hull_volume(parts[dense],wa))
    vx=float(hull_volume(parts[extra],wb))
    msum=float(f(f(va)*density(a)))+float(f(f(vx)*density(b)))
    return va,vx,msum

ranked=[]
for wa,wb in product(width_grid(parts[dense],next_v_a),width_grid(parts[extra],next_v_extra)):
    vr,vs,mt=candidate(wa,wb)
    volume_err=abs(vr+vs-total_rebalanced_volume)
    mass_err=abs(mt-needed_mass)
    ranked.append((volume_err,mass_err,wa,wb))
volerr,masserr,wa,wb=min(ranked,key=lambda item:(max(item[0]/.00015,item[1]/.001),item[0]+item[1]))
assert volerr<=.00015 and masserr<=.001
fmt=lambda v:format(float(v),'.9g')
parts[dense].find('data').set('frontWidth',fmt(wa))
parts[extra].find('data').set('frontWidth',fmt(wb))
parts[dense].find('armor').set('value',str(a))
for i in floating:
    parts[i].find('armor').set('value',str(b))

new_data={i:stats(parts[i]) for i in ballast}
V=np.array([float(new_data[dense][1]),sum(float(new_data[i][1]) for i in floating)])
M=np.array([new_data[dense][2],sum(new_data[i][2] for i in floating)])
old_ship_mass=sum(q[2] for q in baseline.values() if q is not None)
baseline_moment=sum(q[0]*q[2] for q in baseline.values() if q is not None)
baseline_volume=sum(float(q[1]) for q in baseline.values() if q is not None)
baseline_volume_moment=sum(q[0]*float(q[1]) for q in baseline.values() if q is not None)
nominal_cg=baseline_moment/old_ship_mass
nominal_b=baseline_volume_moment/baseline_volume
mass_offset=M.sum()-old_mass
volume_offset=V.sum()-old_volume
solution=np.linalg.solve(np.array([M,V]),
                         np.stack([old_mass_moment+mass_offset*nominal_cg,
                                   old_vol_moment+volume_offset*nominal_b]))
for i in ballast:
    row=0 if i==dense else 1
    p=parts[i]
    for axis,v in zip('xyz',solution[row]):
        p.find('position').set(axis,fmt(v))
    assert abs(vec(p)[0])<1e-8
    assert vec(p)[1]<-2.1

final={i:stats(parts[i]) for i in ballast}
d_mass=sum(q[2] for q in final.values())-old_mass
d_vol=sum(float(q[1]) for q in final.values())-old_volume
d_mass_m=sum(q[0]*q[2] for q in final.values())-old_mass_moment
d_vol_m=sum(q[0]*float(q[1]) for q in final.values())-old_vol_moment
dhp=sum(q[3] for q in final.values())-old_hp
delta_cg=(d_mass_m-d_mass*nominal_cg)/(old_ship_mass+d_mass)
delta_b=(d_vol_m-d_vol*nominal_b)/(baseline_volume+d_vol)
assert abs(d_mass)<.001 and abs(d_vol)<.00015
assert max(abs(delta_cg))<1e-7 and max(abs(delta_b))<1e-7
assert (base_lo+base_hi)/2+dhp>37950 and (base_lo+base_hi)/2+dhp<38050

def knots(rows):
    data=sorted((float(q[0][1]),float(q[1])) for q in rows if q is not None and q[1]>0)
    result=[]
    for y,v in data:
        if result and abs(result[-1][0]-y)<.001:
            result[-1]=(result[-1][0],result[-1][1]+v)
        else:
            result.append((y,v))
    y,vol=np.array(result).T
    return y,np.cumsum(vol)
before=knots(baseline.values())
after=knots((final.get(i,q) for i,q in baseline.items()))
# The freeform hull starts well above -1.8 m and the custom/modular deck
# fittings are above this cut. All six changes are below it.
unchanged_above=-1.8
for data in (before,after):
    assert old_ship_mass>np.interp(unchanged_above,*data)+3000
frozen=np.union1d(before[0][before[0]>=unchanged_above],after[0][after[0]>=unchanged_above])
assert max(abs(np.interp(frozen,*before)-np.interp(frozen,*after)))<.00016
draft_level=float(np.interp(old_ship_mass,before[1],before[0]))
new_level=float(np.interp(old_ship_mass+d_mass,after[1],after[0]))
assert draft_level>unchanged_above and abs(new_level-draft_level)<1e-5

pattern=re.compile(rb'<part\b[^<>]*>.*?</part>',re.S)
key_pattern=re.compile(rb'\binstanceId="(\d+)"')
original=E.fromstring(raw).find('ship')
base_parts={int(p.get('instanceId')):p for p in original.findall('part')}
edited=set()
def write_part(match):
    value=match[0]
    i=int(key_pattern.search(value.partition(b'>')[0])[1])
    if i not in ballast:
        return value
    actual=parts[i]
    for tag,fields in (('data',('frontWidth',)),('position',('x','y','z')),('armor',('value',))):
        for field in fields:
            new=actual.find(tag).get(field)
            if new==base_parts[i].find(tag).get(field):
                continue
            pat=rb'(<'+tag.encode('ascii')+rb'\b[^<>]*?\b'+field.encode('ascii')+rb'=")[^"]*(")'
            value,count=re.subn(pat,lambda m:m[1]+new.encode('ascii')+m[2],value)
            assert count==1
    edited.add(i)
    return value

written=pattern.sub(write_part,raw)
assert edited==ballast
checked=E.fromstring(written).find('ship')
saved={int(p.get('instanceId')):p for p in checked.findall('part')}
assert list(saved)==list(parts)
assert E.tostring(checked.find('partGroups'))==E.tostring(ship.find('partGroups'))
assert all(E.tostring(p)==E.tostring(saved[i]) for i,p in parts.items())
assert hf(live)==start
with target.open('xb') as out:
    out.write(written)
backup=target.with_suffix('.zip')
with ZipFile(backup,'x',ZIP_DEFLATED,compresslevel=9) as z:
    z.write(target,target.name)
with ZipFile(backup) as z:
    assert z.read(target.name)==written==target.read_bytes()

for i in sorted(ballast):
    print('part',i,'armor',base_parts[i].find('armor').get('value'),'->',parts[i].find('armor').get('value'),
          'Y/Z',vec(parts[i])[1:].tolist(),'vol',float(final[i][1]))
print('HP difference',dhp,'estimated dock range',base_lo+dhp,base_hi+dhp)
print('Mass delta',d_mass,'total volume delta',d_vol,'CoG delta m',delta_cg.tolist(),
      'B delta m',delta_b.tolist(),'waterline delta m',new_level-draft_level)
print('SAVE',hf(target),'ZIP',hf(backup))
