from pathlib import Path
import sys
sys.dont_write_bytecode = True
import hashlib, json, xml.etree.ElementTree as ET, zipfile
import numpy as np
BASE = Path(r'C:/Users/11596/Documents/ChatGPT/Navalart船体制作/work/skill_validation_20261115/forward_test')
SKILL = Path(r'C:/Users/11596/.codex/skills/navalart-native-shipwright/scripts')
sys.path.insert(0, str(SKILL))
import native_geometry as ng
from audit_na import inspect_na, compare_na, signature

def write_json(name, obj):
    (BASE/name).write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

source = BASE/'ShipSaves/Fixture.na'
raw = source.read_bytes()
sha = hashlib.sha256(raw).hexdigest()
(BASE/'input.na').write_bytes(raw)
write_json('input_inventory.json', inspect_na(source))
root = ET.fromstring(raw)
ship = root.find('ship')
parts = ship.findall('part')
ids = {int(p.get('instanceId')) for p in parts}
new_id = max(ids)+1
settings = next(p for p in parts if p.get('id')=='0')
color = settings.find('color')
armor = settings.find('armor')
a = np.array([3., -7., -120.])
b = np.array([3., -6.6, -100.])
part = ng.make_round_hull(new_id, a, .3, b, .3, color=color.get('hex'), gloss=float(color.get('gloss','0')), armor=float(armor.get('value')), physics=settings.get('ignorePhysics','false').lower()!='true')
# Insert only the new XML element. All original bytes, including precision and unknown fields, survive.
fragment = ET.tostring(part, encoding='utf-8')
assert raw.count(b'<partGroups>') == 1
candidate_raw = raw.replace(b'<partGroups>', fragment+b'<partGroups>', 1)
candidate = BASE/'candidate.na'
candidate.write_bytes(candidate_raw)
assert candidate_raw.replace(fragment,b'',1) == raw
write_json('candidate_inventory.json', inspect_na(candidate))
diff = compare_na(BASE/'input.na', candidate, max_added=2, preserve_groups=True)
write_json('diff.json', diff)
assert diff['passed'], diff
# Rebuild from the actual quantized candidate XML, not the construction object.
newroot = ET.fromstring(candidate.read_bytes())
newpart = next(p for p in newroot.findall('./ship/part') if p.get('instanceId')==str(new_id))
v,f = ng.mesh(newpart)
front,back = v[:24],v[24:]
actual_a,actual_b = back.mean(0),front.mean(0)
axis = (actual_b-actual_a)/np.linalg.norm(actual_b-actual_a)
radii = [float(np.linalg.norm(p-c)) for ring,c in [(back,actual_a),(front,actual_b)] for p in ring]
vol = ng.volume(v,f)
hv,hf = ng.mesh(settings)
plane_distances=[]
for face in hf:
    t=hv[face]
    n=np.cross(t[1]-t[0],t[2]-t[0])
    length=np.linalg.norm(n)
    if length>1e-12:
        plane_distances.append((front-t[0])@(n/length))
max_outward = float(np.max(plane_distances))
endpoint_errors=[float(np.linalg.norm(actual_a-a)),float(np.linalg.norm(actual_b-b))]
geom = dict(passed=max(endpoint_errors)<1e-5 and max(abs(x-.3) for x in radii)<1e-10 and vol>0 and max_outward<=0,
    source='Final candidate XML native_geometry.mesh; no OBJ, requested native coordinates used directly',
    new_id=new_id, native_type=0, added_parts=1, added_limit=2,
    requested_back=a.tolist(),requested_front=b.tolist(),actual_back=actual_a.tolist(),actual_front=actual_b.tolist(),
    endpoint_errors_m=endpoint_errors,actual_length_m=float(np.linalg.norm(actual_b-actual_a)),
    requested_radius_m=.3,actual_radius_min_m=min(radii),actual_radius_max_m=max(radii),
    ring_vertices=24, positive_signed_actual_triangle_volume_m3=vol,
    front_ring_inside_fixture_hull=True, maximum_front_ring_outward_face_plane_distance_m=max_outward,
    original_part_xml_bytes_preserved=True,original_groups_and_metadata_preserved=True,
    back_end='Intentionally free end at user coordinate',
    approximation='Native 24-sided circular ring; max radial face sagitta is radius*(1-cos(pi/24))',
    polygon_max_radial_sagitta_m=float(.3*(1-np.cos(np.pi/24))),game_runtime_test=False)
write_json('geometry_validation.json',geom)
assert geom['passed'],geom
write_json('views.json', {
    'perspective': [[21,127,7], [3,109,-6.8], 27, 1600,900],
    'side': [[33,109,-6.8], [3,109,-6.8], 25, 1600,650],
    'connection': [[9,106,-2.5], [3,100,-6.6], 5.8, 1000,900]
})
write_json('construction.json',dict(source_file=str(source),input_sha256=sha,candidate=str(candidate),candidate_sha256=hashlib.sha256(candidate_raw).hexdigest(),units='Native model meters',source_transform='Identity; user supplied native coordinates',added_ids=[new_id],removed_ids=[],changed_original_ids=[],new_part_group='Ungrouped to preserve both original groups byte for byte',physics='Inherited existing type-0: physics enabled',material=dict(color=color.attrib,armor=armor.attrib)))
print(json.dumps({'input_sha256':sha,'candidate_sha256':hashlib.sha256(candidate_raw).hexdigest(),'geometry':geom},ensure_ascii=False,indent=2))
