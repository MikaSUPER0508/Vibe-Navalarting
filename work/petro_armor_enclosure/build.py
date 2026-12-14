from collections import Counter
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'petro_armor_box'))
from build_box import E, col, hf, ng, np, parse, topology_rotations, write_part

source = here / 'input.na'
live = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_ARMORTEST_Armor_Box_Arrow_Ends.na'
outputs = here.parents[1] / 'outputs'
destination = outputs / 'Petropavlovsk_ARMORTEST_Armor_Box_Turret_Enclosure.na'
assert hf(source) == 'd729c81755a2286b774d7ac50c02b0e77a544b11a6be3c7092cc6aefd34855d8'
root = E.parse(source).getroot()
ship = root.find('ship')
parts = {int(p.get('instanceId')):p for p in ship.findall('part')}
meshes = {i:ng.mesh(p)[0] for i,p in parts.items()}
orders = topology_rotations()
next_id = max(parts) + 1
tolerance = 1e-5

_, reference = parse(outputs / 'Petropavlovsk_ARMORTEST_Armor_Box_Aligned.na')
assert col(reference[5]) == '0000FF'
reference_roof = ng.mesh(reference[5])[0]
roof_bottom, roof_top = reference_roof[:,1].min(), reference_roof[:,1].max()
side_bottom = min(meshes[i][:,1].min() for i,p in parts.items()
                  if col(p) in ('00FF00','FFFF00'))
assert abs(side_bottom + 3.8) < .0001 and abs(roof_top - 3.3) < .0001

pedestals = {i:v for i,v in meshes.items() if parts[i].get('id') == '0'}
assert set(pedestals) == {9,10,15}
barbette_edge = max(float(np.abs(v[:,0]).max()) for v in pedestals.values())
inside_width = 4.60
outside_width = inside_width + 1.
assert .09 < inside_width - barbette_edge < .11

# Recover the planes from the serialized arrow bulkheads rather than from
# design coordinates. The inner face is the one toward the centre of the box.
planes = {}
cap_layers = []
for sign in (-1,1):
    plane_samples = [[],[]]
    for i,v in meshes.items():
        if col(parts[i]) != 'FFFF00' or parts[i].find('armor').get('value') != '5':
            continue
        if v[:,1].min() >= roof_bottom-tolerance or np.min(sign*v[:,2]) < 51:
            continue
        is_half_cap = ((v[:,0].min() >= -tolerance and v[:,0].max() > outside_width)
                       or (v[:,0].max() <= tolerance and v[:,0].min() < -outside_width))
        if not is_half_cap:
            continue
        x = np.abs(v[:,0])
        t = sign*v[:,2]
        intercepts = t+.42*x
        bands = (intercepts < intercepts.mean(), intercepts > intercepts.mean())
        assert all(len(t[band]) == 4 for band in bands)
        for index, band in enumerate(bands):
            a = np.column_stack((x[band],np.ones(4)))
            m,b = np.linalg.lstsq(a,t[band],rcond=None)[0]
            plane_samples[index].append((m,b))
            assert np.max(np.abs(a @ (m,b)-t[band])) < tolerance
        cap_layers.append((sign,i))
    assert len(plane_samples[0]) == (18 if sign == -1 else 20)
    for samples in plane_samples:
        assert np.max(np.ptp(samples,axis=0)) < tolerance
    planes[sign] = np.mean(plane_samples,axis=1)
    assert np.allclose(planes[sign][:,0],-.42,atol=tolerance)
    assert np.isclose(planes[sign][1,1]-planes[sign][0,1],.19305,atol=tolerance)

def z_at(sign, x, outer=False):
    m,b = planes[sign][int(outer)]
    return sign * (m*abs(x)+b)

def make_part(template, i, v):
    p,q,_ = write_part(template,i,v,template.find('armor').get('value'),orders)
    return p,q

def interpolate_at(x, a, b):
    return a + (b-a)*(x-a[0])/(b[0]-a[0])

def strip(v,xmin,xmax):
    q = v.copy()
    for start in (0,4):
        face = np.arange(start,start+4)
        by_height = face[np.argsort(v[face,1])]
        for inds in (by_height[:2],by_height[2:]):
            left,right = inds[np.argsort(v[inds,0])]
            a,b = v[left],v[right]
            assert abs(a[1]-b[1]) < tolerance and a[0] < b[0]
            q[left] = interpolate_at(max(xmin,a[0]),a,b)
            q[right] = interpolate_at(min(xmax,b[0]),a,b)
            assert q[left,0] < q[right,0]
    return q

def upper_footprint(v):
    # Sort the four upper corners in perimeter order and use the shoelace formula.
    ring = v[np.abs(v[:,1]-roof_top)<tolerance][:,[0,2]]
    assert len(ring) == 4
    delta = ring-ring.mean(0)
    ordered = ring[np.argsort(np.arctan2(delta[:,1],delta[:,0]))]
    return abs((ordered[:,0]*np.roll(ordered[:,1],-1) - ordered[:,1]*np.roll(ordered[:,0],-1)).sum())/2

roof_changes = {}
center_ids = []
expected = {}
for i,v in meshes.items():
    if not (abs(v[:,1].min()-roof_bottom)<tolerance and abs(v[:,1].max()-roof_top)<tolerance):
        continue
    assert col(parts[i]) in ('FFFF00','00FF00') and parts[i].find('armor').get('value') == '5'
    pieces = []
    total_footprint = 0.
    total_volume = 0.
    for low,high in ((-outside_width,outside_width),(-np.inf,-outside_width),(outside_width,np.inf)):
        if max(v[:,0].min(),low) >= min(v[:,0].max(),high)-tolerance:
            continue
        central = low == -outside_width
        piece_id = i if central else next_id
        if not central:
            next_id += 1
        p,q = make_part(parts[i],piece_id,strip(v,low,high))
        pieces.append(p)
        expected[piece_id] = q
        total_footprint += upper_footprint(q)
        total_volume += ng.volume(q,ng.F)
        if central:
            center_ids.append(piece_id)
    assert len(pieces) in (2,3)
    assert abs(total_footprint-upper_footprint(v)) < .0001
    assert abs(total_volume-ng.volume(v,ng.F)) < .0003
    roof_changes[i] = pieces

assert len(roof_changes)==18 and len(center_ids)==18
aft_tip = z_at(-1,0,True)
fore_tip = z_at(1,0,True)
center_roof = np.concatenate([expected[i] for i in center_ids])
assert abs(center_roof[:,2].min()-aft_tip) < tolerance
assert abs(center_roof[:,2].max()-fore_tip) < tolerance
assert np.max(np.abs(center_roof[:,0])) <= outside_width+tolerance

# All closed roof intervals cover the vertical-wall run on both sides.
for side in (-1,1):
    outline = []
    for i in center_ids:
        v = expected[i]
        edge = v[(np.abs(v[:,1]-roof_bottom)<tolerance) & (np.abs(v[:,0]-side*outside_width)<tolerance)]
        if len(edge):
            assert len(edge)==2
            outline.append((edge[:,2].min(),edge[:,2].max()))
    outline.sort()
    assert all(abs(a[1]-b[0]) < tolerance for a,b in zip(outline,outline[1:]))
    assert outline[0][0] < z_at(-1,outside_width) < z_at(1,outside_width) < outline[-1][1]

wall_ids=[]
wall_parts=[]
for left,right in ((-outside_width,-inside_width),(inside_width,outside_width)):
    # 701 native winding: top-left, bottom-left, top-right, bottom-right
    # on the fore end and the matching order on the aft end.
    v = np.array([(x,y,z_at(sign,x))
                  for sign in (1,-1)
                  for x in (left,right)
                  for y in (roof_bottom,side_bottom)])
    wall_id=next_id
    next_id+=1
    # Use the same 50 armor value as the user-built upper blue side plates.
    p,q=make_part(parts[1],wall_id,v)
    p.find('color').set('hex','00FF00')
    assert p.find('armor').get('value')=='50'
    wall_parts.append(p)
    wall_ids.append(wall_id)
    expected[wall_id]=q
    assert np.max(np.abs(q[:4,2]-[z_at(1,x) for x in q[:4,0]])) < tolerance
    assert np.max(np.abs(q[4:,2]-[z_at(-1,x) for x in q[4:,0]])) < tolerance
    for pedestal in pedestals.values():
        assert q[:,0].min() >= pedestal[:,0].max()+.09 or q[:,0].max() <= pedestal[:,0].min()-.09

for index in reversed(range(len(ship))):
    node=ship[index]
    if node.tag != 'part':
        continue
    i=int(node.get('instanceId'))
    if i not in roof_changes:
        continue
    ship[index]=roof_changes[i][0]
    for p in reversed(roof_changes[i][1:]):
        ship.insert(index+1,p)

groups=ship.find('partGroups')
for p in wall_parts:
    ship.insert(list(ship).index(groups),p)
for group in groups:
    ids=[]
    for uid in group.get('ids').split(','):
        if int(uid) in roof_changes:
            ids.extend(p.get('instanceId') for p in roof_changes[int(uid)])
        else:
            ids.append(uid)
    group.set('ids',','.join(ids))

assert '1' not in {g.get('hotkey') for g in groups}
members=wall_ids+center_ids
E.SubElement(groups,'group',name='Turret enclosure',hotkey='1',primary=str(wall_ids[0]),
             ids=','.join(map(str,members)))

E.indent(root,space='  ')
raw=E.tostring(root,encoding='utf-8')+b'\n'
verified=E.fromstring(raw).find('ship')
saved={int(p.get('instanceId')):p for p in verified.findall('part')}
assert len(saved)==len(verified.findall('part'))==len(parts)+34
assert parts.keys() <= saved.keys()
for i,p in parts.items():
    if i not in roof_changes:
        assert E.tostring(p)==E.tostring(saved[i])
for i,v in expected.items():
    actual,f=ng.mesh(saved[i])
    assert np.max(np.abs(actual-v)) < tolerance
    assert ng.volume(actual,f)>1e-6
    assert actual[:4,2].mean()>actual[4:,2].mean()
for g in verified.find('partGroups'):
    ids=list(map(int,g.get('ids').split(',')))
    assert int(g.get('primary')) in ids and len(ids)==len(set(ids)) and set(ids)<=saved.keys()
assert hf(live)==hf(source)
with destination.open('xb') as f:
    f.write(raw)
assert destination.read_bytes() == raw
print('Walls',wall_ids,'center roof segments',len(center_ids),'new total',len(saved))
print('Turret edge clearance',inside_width-barbette_edge,'top',roof_top,'bottom',side_bottom)
print('Wall at inside X: aft',z_at(-1,inside_width),'fore',z_at(1,inside_width))
print('Outer roof arrow tips',aft_tip,fore_tip)
print('Bytes',len(raw),'SHA256',hf(destination))

