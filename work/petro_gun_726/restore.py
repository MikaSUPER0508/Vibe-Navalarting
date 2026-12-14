from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import math
import sys

here=Path(__file__).resolve().parent
outputs=here.parents[1]/'outputs'
sys.path.insert(0,str(here.parent/'petro_armor_box'))
from survey import E, hf, ng, np, vec

source=here/'input.na'
live=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V30_Superstructure_Deck_Armor.na'
target=outputs/'Petropavlovsk_V30_Solid_Main_Gun_Foundations_726.na'
start='92a9de7ad82110d7f797010adb159658bec550464b1f704ef48209f8fccc7b12'
assert hf(source)==hf(live)==start
root=E.parse(source).getroot()
ship=root.find('ship')
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
gun_group,=[g for g in ship.findall('./partGroups/group') if g.get('hotkey')=='6']
ids=list(map(int,gun_group.get('ids').split(',')))
assert len(ids)==102
archive=here.parent/'petro_v14_full_audit_20261121/local_prefabs.npz'
with np.load(archive) as lib:
    stock=lib['v726'].astype(float)
    faces=lib['f726'].astype(int)
assert len(faces)==92 and np.allclose(np.ptp(stock,axis=0),(3,3,3),atol=1e-6)
# A welded 726 cylinder has no open edges, including both end caps.
_,lookup=np.unique(stock.round(6),axis=0,return_inverse=True)
welded=lookup[faces]
edges=Counter(tuple(sorted((int(a),int(b)))) for tri in welded
              for a,b in zip(tri,np.roll(tri,-1)))
assert set(edges.values())=={2}
local_radius=1.5
local_height=3.
ring_sides=32
radius=4.501875
half=math.pi/ring_sides
inner_radius=radius-1.2
tolerance=.00003
centers={-59.99475:1838,32.30175:1836,51.06075:787}
rings=defaultdict(dict)
for i in ids:
    p=parts[i]
    if p.find('armor').get('value')!='180':
        assert p.get('id')=='0' and p.find('armor').get('value')=='100' and abs(vec(p)[0])>5
        continue
    d=p.find('data')
    assert p.get('id')=='0' and vec(p,'scale').tolist()==[1.,1.,1.]
    x,yaw,z=vec(p,'rotation')
    assert x==z==0.
    assert abs(float(d.get('frontWidth'))/(2*math.sin(half))-radius)<tolerance
    assert abs(float(d.get('backWidth'))/(2*math.sin(half))-inner_radius)<tolerance
    theta=math.radians(yaw%360)
    radial=np.array([math.sin(theta),0,math.cos(theta)])
    center=vec(p)-radial*((radius+inner_radius)/2*math.cos(half))
    slot=min(centers,key=lambda c:abs(c-center[2]))
    assert abs(center[0])<tolerance and abs(center[2]-slot)<tolerance
    ordinal=round((theta-half)/(2*half))
    assert 0<=ordinal<ring_sides and ordinal not in rings[slot]
    rings[slot][ordinal]=i

assert set(rings)==set(centers) and all(len(g)==32 for g in rings.values())
changed={}
removed={}
metrics={}
for z,positions in rings.items():
    anchor=centers[z]
    assert positions[0]==anchor
    p=parts[anchor]
    v=ng.mesh(p)[0]
    lo,hi=v[:,1].min(),v[:,1].max()
    height=float(p.find('data').get('height'))
    assert abs(hi-lo-height)<1e-8
    originals=np.concatenate([ng.mesh(parts[i])[0] for i in positions.values()])
    assert np.allclose(originals.min(0),[-radius,lo,z-radius],atol=tolerance,rtol=0)
    assert np.allclose(originals.max(0),[radius,hi,z+radius],atol=tolerance,rtol=0)

    new=deepcopy(p)
    new.set('id','726')
    new.remove(new.find('data'))
    for tag,coords in [('position',(0.,(lo+hi)/2,z)),('rotation',(0.,0.,0.)),
                       ('scale',(radius/local_radius,height/local_height,radius/local_radius))]:
        for axis,n in zip('xyz',coords):
            new.find(tag).set(axis,ng.fmt(n,10))
    new.find('armor').set('value','200')
    changed[anchor]=new
    removed.update({i:anchor for i in positions.values() if i!=anchor})

    world=(stock*vec(new,'scale'))@ng.rotation(new.find('rotation')).T+vec(new)
    assert np.allclose(world.min(0),originals.min(0),atol=tolerance,rtol=0)
    assert np.allclose(world.max(0),originals.max(0),atol=tolerance,rtol=0)
    dirs=np.linalg.norm((world-vec(new))[:,[0,2]],axis=1)
    assert np.allclose(dirs,radius,atol=tolerance,rtol=0)
    vol=abs(ng.volume(world,faces))
    polygon_volume=24*.5*math.sin(2*math.pi/24)*radius**2*height
    assert math.isclose(vol,polygon_volume,rel_tol=2e-6)
    cross=ng.ray_hits(np.array([0.,lo-1.,z]),np.array([0.,1.,0.]),world[faces])
    heights=[]
    for travel in sorted(cross):
        if not heights or abs(heights[-1]-float(travel))>1e-6:
            heights.append(float(travel))
    assert np.allclose(heights,[1.,height+1.],atol=tolerance,rtol=0)
    metrics[anchor]=(z,height)
    print('726',anchor,'x=0 z',z,'Y',lo,hi,'diameter',2*radius,'volume',round(vol,6))

assert len(removed)==93 and len(changed)==3
for i,p in parts.items():
    if i not in removed:
        mirrored=p.get('mirroredPartId')
        assert mirrored is None or int(mirrored) not in removed
for index in reversed(range(len(ship))):
    node=ship[index]
    if node.tag!='part':
        continue
    i=int(node.get('instanceId'))
    if i in removed:
        del ship[index]
    elif i in changed:
        ship[index]=changed[i]
for g in ship.findall('./partGroups/group'):
    before=list(map(int,g.get('ids').split(',')))
    after=list(dict.fromkeys(removed.get(i,i) for i in before))
    if after!=before:
        g.set('ids',','.join(map(str,after)))
        primary=int(g.get('primary'))
        g.set('primary',str(removed.get(primary,primary)))
        if g is gun_group:
            g.set('name','Gun foundations')

E.indent(root,space='  ')
raw=E.tostring(root,encoding='utf-8')+b'\n'
checked=E.fromstring(raw).find('ship')
saved={int(p.get('instanceId')):p for p in checked.findall('part')}
assert len(parts)==6872 and len(saved)==6779 and saved.keys()==parts.keys()-removed.keys()
old_root=E.parse(source).getroot()
E.indent(old_root,space='  ')
old={int(p.get('instanceId')):p for p in old_root.find('ship').findall('part')}
assert checked.attrib==ship.attrib
for i,p in saved.items():
    assert E.tostring(p)==E.tostring(changed[i] if i in changed else old[i])
for g in checked.findall('./partGroups/group'):
    ids=list(map(int,g.get('ids').split(',')))
    assert len(ids)==len(set(ids)) and set(ids)<=saved.keys() and int(g.get('primary')) in ids
    if g.get('hotkey')=='6':
        assert len(ids)==9 and {i for i in ids if saved[i].get('id')=='726'}==changed.keys()
        assert all(saved[i].find('armor').get('value')=='200' for i in changed)
assert hf(live)==start
with target.open('xb') as f:
    f.write(raw)
backup=target.with_suffix('.zip')
with ZipFile(backup,'x',ZIP_DEFLATED,compresslevel=9) as z:
    z.write(target,target.name)
with ZipFile(backup) as z:
    assert z.read(target.name)==raw==target.read_bytes()
print('parts',len(parts),'to',len(saved),'SAVE',hf(target),'ZIP',hf(backup))
