from collections import Counter
from math import hypot
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'petro_armor_box'))
from build_box import E, col, hf, ng, np, topology_rotations, write_part

source = here / 'input.na'
live = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_ARMORTEST_Armor_Box_Aligned.na'
out = here.parents[1] / 'outputs/Petropavlovsk_ARMORTEST_Armor_Box_Arrow_Ends.na'
assert hf(source) == '9b5d74e2fb61fd2bd648e7fa786620572d5487ddbeb80da3803a9531fde69ce6'
root = E.parse(source).getroot()
ship = root.find('ship')
parts = {int(p.get('instanceId')): p for p in ship.findall('part')}
meshes = {i:ng.mesh(p)[0] for i,p in parts.items()}
orders = topology_rotations()
updates = {}
deletions = set()
additions = {}
expected = {}
next_id = max(parts) + 1
slope = .42
normal_length = hypot(1, slope)
clearance = .5
longitudinal_tolerance = .0001
details = []

def save_piece(source_id, vertices, new=False, red=False):
    global next_id
    source_part = parts[source_id]
    result_id = next_id if new else source_id
    if new:
        next_id += 1
    armor = 76 if red else source_part.find('armor').get('value')
    part, check, _ = write_part(source_part, result_id, vertices, armor, orders)
    if red:
        part.find('color').set('hex', 'FF0000')
    expected[result_id] = check
    if new:
        additions.setdefault(source_id, []).append(part)
    else:
        assert result_id not in updates
        updates[result_id] = part
    return result_id

def longitudinal_edges(vertices, direction):
    t = direction * vertices[:,2]
    inside = np.flatnonzero(t < (t.max()+t.min())/2)
    outside = np.flatnonzero(t > (t.max()+t.min())/2)
    assert len(inside) == len(outside) == 4
    # Fixed 701 connectivity between ABCD and I-IV preserves all side faces.
    assert np.array_equal(inside ^ 4, outside)
    return inside, outside

def meet_plane(a, b, direction, face_t):
    aa = direction*a[:,2] + slope*np.abs(a[:,0])
    bb = direction*b[:,2] + slope*np.abs(b[:,0])
    ratio = (face_t-aa)/(bb-aa)
    assert np.all((ratio > 0) & (ratio < 1)), (a,b,face_t,ratio)
    hit = a + ratio[:,None]*(b-a)
    assert np.max(np.abs(direction*hit[:,2]+slope*np.abs(hit[:,0])-face_t)) < 1e-10
    return hit

def meets_red(vertices, direction):
    t = direction*vertices[:,2]
    end = vertices[np.isclose(t,t.max(),atol=longitudinal_tolerance,rtol=0)]
    # Compare the whole cross-section with the inboard edge of existing red side armor.
    for i,p in parts.items():
        if col(p) != 'FF0000':
            continue
        v = meshes[i]
        station = direction*v[:,2].min() if direction == 1 else -v[:,2].max()
        if abs(station - t.max()) > longitudinal_tolerance:
            continue
        seam = v[np.isclose(direction*v[:,2],station,atol=longitudinal_tolerance,rtol=0)]
        if len(seam) == 4 and all(np.min(np.linalg.norm(seam-q,axis=1)) < longitudinal_tolerance for q in end):
            return True
    return False

pedestals = sorted((i for i,p in parts.items() if p.get('id') == '0'),key=lambda i:meshes[i][:,2].mean())
assert pedestals == [15,9,10]

for direction, pedestal, flat_t, start_t, roof_id in (
        (-1,pedestals[0],68.,60.,14145),
        (1,pedestals[-1],56.322021,50.,5)):
    base = meshes[pedestal]
    support = (direction*base[:,2]+slope*np.abs(base[:,0])).max()
    tip = support + clearance * normal_length
    yellow = {}
    for i,p in parts.items():
        if col(p) != 'FFFF00':
            continue
        v = meshes[i]
        t = direction*v[:,2]
        if t.min() >= start_t-longitudinal_tolerance and t.max() <= flat_t+longitudinal_tolerance:
            yellow[i] = v

    panel_by_layer = {}
    joins = 0
    for i,v in yellow.items():
        if v[:,0].min() < 0 < v[:,0].max():
            continue
        inside, outside = longitudinal_edges(v,direction)
        side = 1 if v[:,0].mean() > 0 else -1
        level = tuple(round(float(y),4) for y in (v[:,1].min(),v[:,1].max()))
        if (direction*v[:,2]).min() > start_t+longitudinal_tolerance:
            # Aftmost short pieces beyond the new cap can serve as red junctions.
            assert direction == -1 and np.all(direction*v[:,2]+slope*np.abs(v[:,0])>tip)
            if meets_red(v,direction):
                save_piece(i,v,red=True)
                joins += 1
            else:
                deletions.add(i)
            continue
        trimmed = v.copy()
        trimmed[outside] = meet_plane(v[inside],v[outside],direction,tip)
        panel_by_layer[side,level] = (i, v, inside, outside, trimmed)
        save_piece(i,trimmed)
        if direction == 1:
            splice = meets_red(v,direction)
        else:
            splice = any(meets_red(w,direction) for j,w in yellow.items()
                         if w[:,0].mean()*side > 1 and
                         (direction*w[:,2]).min() > start_t+longitudinal_tolerance and
                         abs(w[:,1].min()-v[:,1].min()) < longitudinal_tolerance and
                         abs(w[:,1].max()-v[:,1].max()) < longitudinal_tolerance)
        if splice:
            clip = v.copy()
            clip[inside] = trimmed[outside]
            assert np.array_equal(clip[inside], trimmed[outside])
            save_piece(i,clip,new=True,red=True)
            joins += 1

    cap_ids = []
    for i,v in yellow.items():
        if not v[:,0].min() < 0 < v[:,0].max():
            continue
        y_low,y_high = v[:,1].min(), v[:,1].max()
        if y_low > 3.19:
            if i != roof_id:
                assert direction == -1
                deletions.add(i)
            continue
        cap_ids.append(i)
        level = (round(float(y_low),4),round(float(y_high),4))
        inside, outside = longitudinal_edges(v,direction)
        old_thickness = float(np.mean(direction*(v[outside,2]-v[inside,2])))
        assert .177 < old_thickness < .179
        inner_tip = tip - old_thickness*normal_length
        for side in (-1,1):
            _, wall, start, finish, trimmed = panel_by_layer[side,level]
            inner = [min((n for n in start if abs(wall[n,1]-y)<longitudinal_tolerance),
                         key=lambda n:abs(wall[n,0])) for y in (y_low,y_high)]
            inside_wall = wall[inner]
            end_wall = wall[np.array(inner)^4]
            end_outer = trimmed[np.array(inner)^4]
            end_inner = meet_plane(inside_wall,end_wall,direction,inner_tip)
            result = v.copy()
            for row, ends, edge_t in ((outside,end_outer,tip),(inside,end_inner,inner_tip)):
                for n in row:
                    height = int(abs(v[n,1]-y_high) < abs(v[n,1]-y_low))
                    result[n] = ends[height] if v[n,0]*side > 0 else (0., ends[height,1], direction*edge_t)
                assert np.abs(direction*result[row,2]+slope*np.abs(result[row,0])-edge_t).max()<1e-9
            save_piece(i,result,new=side==1)

    assert len(cap_ids) == (9 if direction == -1 else 10)
    roof = meshes[roof_id]
    inside,outside = longitudinal_edges(roof,direction)
    ends = []
    for side in (-1,1):
        # Match both halves exactly on the centerline, and cut outer corners
        # along the same original side profile as the yellow box.
        kept = np.array([n for n in inside if roof[n,0]*side>0])
        assert len(kept) == 2
        covered = kept^4
        result = roof.copy()
        result[covered] = meet_plane(roof[kept],roof[covered],direction,tip)
        for n in inside:
            if roof[n,0]*side < 0:
                result[n,0] = 0.
                result[n^4] = (0.,roof[n^4,1],direction*tip)
        physical_id = save_piece(roof_id,result,new=side==1)
        out_edge = result[outside]
        # The closest native rim point projects into both real diagonal
        # segments, so plane separation equals edge separation.
        for height in (out_edge[:,1].min(),out_edge[:,1].max()):
            edge = out_edge[np.abs(out_edge[:,1]-height) < .0001]
            assert len(edge) == 2
            rim = base[np.argmax(direction*base[:,2]+slope*side*base[:,0])]
            foot_x = rim[0] + clearance*slope*side/normal_length
            assert edge[:,0].min()+.001 < foot_x < edge[:,0].max()-.001
        ends.append((physical_id, float(result[covered,0].max() if side == 1 else result[covered,0].min())))

    details.append((direction,pedestal,direction*tip,float(np.min(np.abs(base[:,2]-direction*tip))),
                    cap_ids,ends,joins))
    assert joins == (16 if direction == -1 else 10)

group_sources = {p.get('instanceId'):str(i) for i,new_parts in additions.items() for p in new_parts}
for index in reversed(range(len(ship))):
    element = ship[index]
    if element.tag != 'part':
        continue
    i = int(element.get('instanceId'))
    if i in deletions:
        assert i not in updates and i not in additions
        del ship[index]
    else:
        if i in updates:
            ship[index] = updates[i]
        for new in reversed(additions.get(i,[])):
            ship.insert(index+1,new)
for group in ship.findall('./partGroups/group'):
    result = []
    for i in map(int,filter(None,group.get('ids').split(','))):
        if i not in deletions:
            result.append(i)
        result.extend(int(p.get('instanceId')) for p in additions.get(i,[]))
    primary = int(group.get('primary'))
    if primary in deletions:
        continuation = {13268:13295,13276:13303}[primary]
        assert continuation in result
        group.set('primary', str(continuation))
    assert int(group.get('primary')) in result
    group.set('ids',','.join(map(str,result)))

E.indent(root,space='  ')
raw = E.tostring(root,encoding='utf-8')+b'\n'
verified = E.fromstring(raw).find('ship')
saved = {int(p.get('instanceId')):p for p in verified.findall('part')}
assert len(saved) == len(verified.findall('part'))
assert saved.keys() == (parts.keys()-deletions)|set(map(int,group_sources))
assert verified.attrib == ship.attrib
for i,p in parts.items():
    if i not in deletions and i not in updates:
        assert E.tostring(saved[i]) == E.tostring(p)
for g in verified.findall('./partGroups/group'):
    assert {int(i) for i in g.get('ids').split(',')} <= saved.keys()
for i,v in expected.items():
    got,faces = ng.mesh(saved[i])
    assert abs(got-v).max() < 1e-7 and ng.volume(got,faces) > 1e-8
    assert got[:4,2].mean() > got[4:,2].mean()
    if col(saved[i]) == 'FF0000':
        assert saved[i].find('armor').get('value') == '76'

for sign,pedestal,tip,_,caps,roof_ids,_ in details:
    base = meshes[pedestal]
    for i in caps+[i for i,_ in roof_ids]+[int(p.get('instanceId')) for k in caps for p in additions[k]]:
        v = ng.mesh(saved[i])[0]
        values = sign*v[:,2]+slope*np.abs(v[:,0])
        assert abs(values.max()-sign*tip) < 1e-7
        rim = sign*base[:,2]+slope*np.abs(base[:,0])
        measured = (values.max() - rim.max()) / normal_length
        ideal_radius = float(parts[pedestal].find('data').get('height'))/2
        assert abs(measured-.5) < 1e-7


assert hf(source) == hf(live)
with out.open('xb') as output:
    output.write(raw)
assert out.read_bytes() == raw
for d in details:
    print('end sign, turret, tip, axial tip clearance, cap ids, roof widths, joins:',d)
print('parts',len(saved),'updated',len(updates),'added',len(group_sources),'removed',len(deletions))
print('size',len(raw),'SHA256',hf(out))


