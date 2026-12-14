from collections import defaultdict
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import math
import sys

here=Path(__file__).resolve().parent
outputs=here.parents[1]/'outputs'
sys.path.insert(0,str(here.parent/'petro_armor_box'))
from survey import E, hf, ng, np, vec
sys.path.insert(0,str(outputs/'NavalArt_Native_Toolkit_v1_1/Source'))
import native_core as tk

source=here/'input.na'
live=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V30_Superstructure_Physics.na'
target=outputs/'Petropavlovsk_V30_Gun_Foundations_1p2m.na'
start='7724fe8267e0782a39b3c2e719e122231df58c7e02be098935a94be13aaaf7b7'
assert hf(source)==hf(live)==start
root=E.parse(source).getroot()
ship=root.find('ship')
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
gun_group,=[g for g in ship.findall('./partGroups/group') if g.get('hotkey')=='6']
ids=[int(v) for v in gun_group.get('ids').split(',')]
sectors=32
radius=4.501875
wall=1.2
half_arc=math.pi/sectors
tolerance=.00003
centers=(-59.99475,32.30175,51.06075)
rings=defaultdict(dict)
unchanged_radius_face={}
expected={}
for i in ids:
    p=parts[i]
    if p.find('armor').get('value')!='180':
        continue
    assert p.get('id')=='0'
    assert vec(p,'scale').tolist()==[1.,1.,1.]
    rx,ry,rz=vec(p,'rotation')
    assert abs(rx)+abs(rz)<1e-8
    ordinal=round(((ry%360)-360/(2*sectors))/(360/sectors))
    assert 0<=ordinal<sectors
    pitch=2*math.pi*(ordinal+.5)/sectors
    assert abs(math.radians(ry%360)-pitch)<2e-7
    d=p.find('data')
    old_out=float(d.get('frontWidth'))/(2*math.sin(half_arc))
    old_in=float(d.get('backWidth'))/(2*math.sin(half_arc))
    assert abs(old_out-radius)<tolerance and abs(old_out-old_in-.5)<tolerance
    assert abs(float(d.get('length'))/math.cos(half_arc)-.5)<tolerance
    radial=np.array([math.sin(pitch),0,math.cos(pitch)])
    on_axis=vec(p)-radial*(old_out/2+old_in/2)*math.cos(half_arc)
    center=min(centers,key=lambda c:abs(c-on_axis[2]))
    assert abs(on_axis[0])<tolerance and abs(on_axis[2]-center)<tolerance
    assert ordinal not in rings[center]
    rings[center][ordinal]=i
    unchanged_radius_face[i]=ng.mesh(p)[0][:24].copy()

assert set(rings)==set(centers) and all(len(g)==sectors for g in rings.values())
for center,index in rings.items():
    seed=parts[index[0]]
    height=float(seed.find('data').get('height'))
    y=vec(seed)[1]
    model=tk.make_ring(outer_radius=radius,thickness=wall,height=height,segments=sectors,
                       lip_height=0,tilt=0,mode='0',center=(0,y-height/2,center),
                       material=tk.Material(color='81919A',armor=180,physics=True))
    assert model.counts()=={'0':32,'701':0}
    profiles=[]
    for ordinal,built in enumerate(model.parts):
        i=index[ordinal]
        p=parts[i]
        v=built.xml
        assert float(p.find('data').get('height'))==height and abs(vec(p)[1]-y)<tolerance
        before=p.find('data')
        after=v.find('data')
        for name in ('length','backWidth'):
            before.set(name,after.get(name))
        pos=p.find('position')
        for name in ('x','z'):
            pos.set(name,v.find('position').get(name))
        vertices,faces=ng.mesh(p)
        expected[i]=vertices.copy()
        assert np.allclose(vertices,ng.mesh(v)[0],atol=tolerance,rtol=0)
        assert np.allclose(vertices[:24],unchanged_radius_face[i],atol=tolerance,rtol=0)
        corner=vertices[[3,21,27,45]][:,[0,2]]
        radial=np.linalg.norm(corner-[0,center],axis=1)
        assert np.allclose(radial,[radius,radius,radius-wall,radius-wall],atol=tolerance,rtol=0)
        assert ng.volume(vertices,faces)>0
        hits=ng.ray_hits(np.array([0.,y-height/2-1.,center]),np.array([0.,1.,0.]),vertices[faces])
        assert not len(hits)
        profiles.append(corner)
    seams=[]
    for i,a in enumerate(profiles):
        b=profiles[(i+1)%sectors]
        d=np.linalg.norm(a[:,None,:]-b[None,:,:],axis=2)
        assert (d.min(axis=1)<tolerance).sum()==2
        seams.append(float(np.sort(d.min(axis=1))[1]))
    print('Center X/Z',0,center,'height',height,'wall',wall,'inner radius',radius-wall,'seam m',max(seams))

E.indent(root,space='  ')
raw=E.tostring(root,encoding='utf-8')+b'\n'
checked=E.fromstring(raw).find('ship')
saved={int(p.get('instanceId')):p for p in checked.findall('part')}
assert list(saved)==list(parts) and len(saved)==6872 and len(expected)==96
assert E.tostring(checked.find('partGroups'))==E.tostring(ship.find('partGroups'))
start_root=E.parse(source).getroot()
E.indent(start_root,space='  ')
for old in start_root.find('ship').findall('part'):
    i=int(old.get('instanceId'))
    if i in expected:
        p=saved[i]
        assert np.array_equal(ng.mesh(p)[0],expected[i])
        assert p.find('armor').get('value')=='180'
        for name in ('length','backWidth'):
            old.find('data').set(name,p.find('data').get(name))
        for name in ('x','z'):
            old.find('position').set(name,p.find('position').get(name))
    assert E.tostring(old)==E.tostring(saved[i])
assert hf(live)==start
with target.open('xb') as f:
    f.write(raw)
backup=target.with_suffix('.zip')
with ZipFile(backup,'x',ZIP_DEFLATED,compresslevel=9) as z:
    z.write(target,target.name)
with ZipFile(backup) as z:
    assert z.read(target.name)==raw==target.read_bytes()
print('SAVE',hf(target),'ZIP',hf(backup))
