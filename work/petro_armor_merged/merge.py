from copy import deepcopy
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'petro_armor_box'))
from build_box import E, col, hf, ng, np, parse, topology_rotations, write_part

source = here / 'input.na'
live = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_ARMORTEST_Armor_Box_Two_Decks.na'
outputs = here.parents[1] / 'outputs'
target = outputs / 'Petropavlovsk_ARMORTEST_Armor_Box_Merged_Deck.na'
reference = outputs / 'Petropavlovsk_ARMORTEST_Armor_Box_Arrow_Ends.na'
assert hf(source) == 'eca00e34ff45decf84d618f983d142d79f436fe366d725b593e0954e70e9881a'
assert hf(reference) == 'd729c81755a2286b774d7ac50c02b0e77a544b11a6be3c7092cc6aefd34855d8'
root = E.parse(source).getroot()
ship = root.find('ship')
parts = {int(p.get('instanceId')):p for p in ship.findall('part')}
_,original = parse(reference)
tolerance = 2e-5

def verts(part):
    return ng.mesh(part)[0]

def upper_deck(part):
    v = verts(part)
    return (part.get('id') == '701' and abs(v[:,1].max()-3.3)<tolerance
            and abs(v[:,1].min()-3.199951)<tolerance)

def roof_strip(v, low, high):
    q = v.copy()
    for first in (0,4):
        face = np.arange(first,first+4)
        levels = face[np.argsort(v[face,1])]
        for pair in (levels[:2],levels[2:]):
            left,right = pair[np.argsort(v[pair,0])]
            a,b = v[left],v[right]
            assert b[0]>a[0]
            for index,x in ((left,max(low,a[0])),(right,min(high,b[0]))):
                q[index] = a+(b-a)*((x-a[0])/(b[0]-a[0]))
    return q

def same_corners(a,b):
    distances = np.linalg.norm(a[:,None,:]-b[None,:,:],axis=2)
    return distances.min(0).max()<tolerance and distances.min(1).max()<tolerance

roof_current = {i:verts(p) for i,p in parts.items() if upper_deck(p)}
roof_original = {i:p for i,p in original.items() if upper_deck(p)}
assert (len(roof_current),len(roof_original))==(50,18)
merged={}
removed={}
used=set()
for original_id,template in roof_original.items():
    v = verts(template)
    matches=[]
    for lo,hi in ((-5.6,5.6),(-np.inf,-5.6),(5.6,np.inf)):
        if max(v[:,0].min(),lo) >= min(v[:,0].max(),hi)-tolerance:
            continue
        expected=roof_strip(v,lo,hi)
        candidates=[i for i,q in roof_current.items() if i not in used and same_corners(expected,q)]
        i,=candidates
        part=parts[i]
        for field in ('color','armor'):
            assert part.find(field).attrib==template.find(field).attrib
        used.add(i)
        matches.append(i)
    central,*wings=matches
    merged[central]=deepcopy(template)
    merged[central].set('instanceId',str(central))
    removed.update({i:central for i in wings})
    assert np.array_equal(verts(merged[central]),v)

assert len(removed)==32 and used==roof_current.keys()
blue = {i for i,p in parts.items() if col(p)=='0000FF'}
assert blue=={14478,14479}
wall_updates={}
for i in sorted(blue):
    p=parts[i]
    v=verts(p)
    a=np.abs(v[:,0])
    inside,outside=a.min(),a.max()
    assert abs(inside-4.6)<tolerance and abs(outside-5.6)<tolerance
    inner_edge=np.isclose(a,inside,atol=tolerance,rtol=0)
    updated=v.copy()
    updated[inner_edge,0]=np.sign(v[inner_edge,0])*(outside-.5)
    for face in (np.arange(4),np.arange(4,8)):
        data=np.column_stack((a[face],np.ones(4)))
        slope,offset=np.linalg.lstsq(data,v[face,2],rcond=None)[0]
        assert np.max(abs(data@(slope,offset)-v[face,2]))<tolerance
        moved=face[inner_edge[face]]
        updated[moved,2]=slope*np.abs(updated[moved,0])+offset
    wall,new,_=write_part(p,i,updated,p.find('armor').get('value'),topology_rotations())
    assert abs(np.ptp(new[:,0])-.5)<tolerance and abs(np.abs(new[:,0]).max()-outside)<tolerance
    assert same_corners(new,updated)
    assert np.allclose(new[:,1].min(),v[:,1].min(),atol=tolerance,rtol=0)
    assert np.allclose(new[:,1].max(),v[:,1].max(),atol=tolerance,rtol=0)
    wall_updates[i]=wall
merged.update(wall_updates)

for index in reversed(range(len(ship))):
    p=ship[index]
    if p.tag!='part':
        continue
    i=int(p.get('instanceId'))
    if i in removed:
        del ship[index]
    elif i in merged:
        ship[index]=merged[i]
for group in ship.findall('./partGroups/group'):
    ids=[int(s) for s in group.get('ids').split(',')]
    remapped=list(dict.fromkeys(removed.get(i,i) for i in ids))
    if remapped!=ids:
        group.set('ids',','.join(map(str,remapped)))
        primary=int(group.get('primary'))
        group.set('primary',str(removed.get(primary,primary)))
    assert int(group.get('primary')) in remapped

E.indent(root,space='  ')
raw=E.tostring(root,encoding='utf-8')+b'\n'
verified=E.fromstring(raw).find('ship')
saved={int(p.get('instanceId')):p for p in verified.findall('part')}
assert saved.keys()==parts.keys()-removed.keys() and len(saved)==631
assert sum(upper_deck(p) for p in saved.values())==18
assert all(E.tostring(saved[i])==E.tostring(parts[i]) for i in saved if i not in merged)
for i,p in merged.items():
    assert np.array_equal(verts(saved[i]),verts(p))
    v=verts(saved[i])
    assert ng.volume(v,ng.F)>1e-6 and v[:4,2].mean()>v[4:,2].mean()
assert set(i for i,p in saved.items() if col(p)=='0000FF')==blue
assert col(saved[14240])=='000077' and abs(verts(saved[14240])[:,1].max()-1.4000244)<tolerance
for group in verified.findall('./partGroups/group'):
    ids=list(map(int,group.get('ids').split(',')))
    assert len(ids)==len(set(ids)) and set(ids)<=saved.keys()
assert hf(live)==hf(source)
with target.open('xb') as f:
    f.write(raw)
assert target.read_bytes()==raw
print('1st deck sections',len(roof_current),'->',len(roof_original),'total',len(parts),'->',len(saved))
print('Blue plates',sorted(blue),'thickness 0.5 m, outer faces and aligned end planes retained')
print('Bytes',len(raw),'SHA256',hf(target))
