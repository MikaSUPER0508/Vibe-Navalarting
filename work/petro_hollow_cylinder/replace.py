from collections import Counter
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import math
import sys

here=Path(__file__).resolve().parent
workspace=here.parents[1]
out=workspace/'outputs'
sys.path.insert(0,str(here.parent/'petro_armor_box'))
from survey import E, col, hf, ng, np, parse, vec

toolkit=out/'NavalArt_Native_Toolkit_v1_1/Source'
sys.path.insert(0,str(toolkit))
import native_core as tk
assert Path(tk.__file__).resolve().parent==toolkit.resolve()

source=here/'input.na'
live=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V30_Lower_Hull_Armor40.na'
previous=out/'Petropavlovsk_V30_Lower_Hull_Armor40.na'
target=out/'Petropavlovsk_V30_Hollow_Gun_Foundations_180.na'
assert hf(source)==hf(live)=='2269e91a59886f063b49e4259e8dd0562e20ceca24ea7948ddb92a0789a7cf44'
assert hf(previous)=='52b4092365758260dc8e809192e5bf5b774981534544bd379d025659627e504a'
root=E.parse(source).getroot()
ship=root.find('ship')
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
_,original=parse(previous)

marked={i:p for i,p in parts.items() if col(p)=='00FF00'}
assert set(marked)=={787,1836,1838}
donors={787:1837,1836:1836,1838:1838}
ids=set(parts)
next_id=max(ids)+1
replacements={}
new_models={}
atol=3e-5
sectors=32
wall=.5

def cyl_mesh(element):
    return ng.mesh(element)[0]

def check_ring(pieces,radius,inner,ylo,yhi,z):
    vals=[]
    for item in pieces:
        vertices,faces=ng.mesh(item)
        assert item.get('id')=='0'
        assert item.find('armor').get('value')=='180' and len(vertices)==48
        assert np.allclose((vertices[:,1].min(),vertices[:,1].max()),(ylo,yhi),atol=atol,rtol=0)
        corner_indices=[3,21,27,45]
        assert np.allclose(vertices[corner_indices,1],yhi,atol=atol,rtol=0)
        outline=vertices[corner_indices][:,[0,2]]
        assert len(outline)==4
        centered=outline-np.array([0,z])
        rs=np.linalg.norm(centered,axis=1)
        assert np.allclose(np.sort(rs),[inner,inner,radius,radius],atol=atol,rtol=0)
        volume=ng.volume(vertices,faces)
        assert volume>0
        vals.append((outline,volume))
    seams=[]
    for k,(outline,_) in enumerate(vals):
        following=vals[(k+1)%sectors][0]
        d=np.linalg.norm(outline[:,None,:]-following[None,:,:],axis=2)
        assert (d.min(axis=1)<atol).sum()==2
        seams.append(float(np.sort(d.min(axis=1))[1]))
    wall_volume=sectors/2*math.sin(2*math.pi/sectors)*(radius**2-inner**2)*(yhi-ylo)
    assert math.isclose(sum(v for _,v in vals),wall_volume,rel_tol=2e-6)
    all_corners=np.concatenate([v for v,_ in vals])
    lo=all_corners.min(0)
    hi=all_corners.max(0)
    assert np.allclose(lo,(-radius,z-radius),atol=atol,rtol=0)
    assert np.allclose(hi,(radius,z+radius),atol=atol,rtol=0)
    for p in pieces:
        vertices,faces=ng.mesh(p)
        hits=ng.ray_hits(np.array([0.,ylo-1.,z]),np.array([0.,1.,0.]),vertices[faces])
        assert not len(hits)
    return max(seams)

for iid,p in marked.items():
    assert p.get('id')=='0' and vec(p)[0]==25
    old=original[donors[iid]]
    source_geometry=cyl_mesh(p)
    data=p.find('data').attrib
    assert float(data['height'])==float(data['frontWidth'])==float(data['backWidth'])
    radius=float(data['height'])/2
    assert radius==4.501875 and abs(vec(old)[0])<atol
    ylo=float(source_geometry[:,1].min())
    yhi=float(source_geometry[:,1].max())
    z=float(vec(p)[2])
    assert abs(vec(old)[2]-z)<atol
    physics=p.get('ignorePhysics','false').lower()!='true'
    color=old.find('color')
    material=tk.Material(color=color.get('hex'),armor=180,physics=physics,gloss=float(color.get('gloss','0')))
    ring=tk.make_ring(outer_radius=radius,thickness=wall,height=yhi-ylo,segments=sectors,
                      lip_height=0,tilt=0,mode='0',center=(0,ylo,z),material=material)
    assert ring.counts()=={'0':32,'701':0}
    pieces=[]
    for index,built in enumerate(ring.parts):
        new=deepcopy(built.xml)
        new_id=iid if index==0 else next_id
        if index:
            next_id+=1
        new.set('instanceId',str(new_id))
        new_color=new.find('color')
        new_color.attrib.clear()
        new_color.attrib.update(color.attrib)
        pieces.append(new)
    metric=check_ring(pieces,radius,radius-wall,ylo,yhi,z)
    print('Ring',iid,'centerline z',z,'height',yhi-ylo,'radii',radius,radius-wall,
          'armor',180,'maximum seam m',metric,'color',material.color)
    replacements[iid]=pieces
    new_models[iid]=(radius,radius-wall,ylo,yhi,z)

for index in reversed(range(len(ship))):
    old=ship[index]
    if old.tag!='part':
        continue
    key=int(old.get('instanceId'))
    if key in replacements:
        ship[index]=replacements[key][0]
        for elem in reversed(replacements[key][1:]):
            ship.insert(index+1,elem)

groups=ship.find('partGroups')
for group in groups:
    initial=[int(i) for i in group.get('ids').split(',')]
    expanded=[j for i in initial for j in (
              [int(p.get('instanceId')) for p in replacements[i]] if i in replacements else [i])]
    if group.get('hotkey')=='6' and 787 not in initial:
        expanded.extend(int(p.get('instanceId')) for p in replacements[787])
    if expanded!=initial:
        group.set('ids',','.join(map(str,expanded)))

E.indent(root,space='  ')
raw=E.tostring(root,encoding='utf-8')+b'\n'
verified=E.fromstring(raw).find('ship')
saved={int(p.get('instanceId')):p for p in verified.findall('part')}
assert len(saved)==len(verified.findall('part'))==len(parts)+3*31==6869
assert all(E.tostring(p)==E.tostring(saved[i]) for i,p in parts.items() if i not in marked)
assert all(saved[i].find('armor').get('value')=='40' for i,p in parts.items() if p.find('armor').get('value')=='40'
           if saved[i].find('armor').get('value')=='40')
for i,pieces in replacements.items():
    generated=[saved[int(p.get('instanceId'))] for p in pieces]
    check_ring(generated,*new_models[i])
    assert all(p.find('color').attrib==original[donors[i]].find('color').attrib for p in generated)
    assert all(p.get('ignorePhysics') is None for p in generated)
for g in verified.findall('./partGroups/group'):
    ids=list(map(int,g.get('ids').split(',')))
    assert len(ids)==len(set(ids)) and set(ids)<=saved.keys() and int(g.get('primary')) in ids
assert hf(source)==hf(live)
with target.open('xb') as f:
    f.write(raw)
backup=target.with_suffix('.zip')
with ZipFile(backup,'x',ZIP_DEFLATED,compresslevel=9) as f:
    f.write(target,target.name)
with ZipFile(backup) as f:
    assert f.read(target.name)==raw==target.read_bytes()
print('SAVE',hf(target),'ZIP',hf(backup),'parts',len(saved))


