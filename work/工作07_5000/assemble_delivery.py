from pathlib import Path
import hashlib
import importlib.util
import json
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from supervisor_parts import inspect_file
from supervisor_bow import inspect_bow
from supervisor_check import aft_check, parts, forward_check
from supervisor_contact import fore_deck_contact
from check_perforated_shelves import verify as verify_shelves

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def shape(node):
    return (node.tag, tuple(sorted(node.attrib.items())), (node.text or '').strip(), tuple(map(shape, node)))

def part_map(ship):
    items = ship.findall('part')
    mapped = {int(item.attrib['instanceId']):item for item in items}
    assert len(mapped) == len(items)
    return mapped

def group_map(ship):
    return {g.attrib['hotkey']: g for g in ship.findall('partGroups/group')}

def membership(group):
    ids = [int(i) for i in group.attrib['ids'].split(',') if i]
    assert len(ids) == len(set(ids))
    return ids

base_path = ROOT/'outputs/Schlieffen_V23_4410.na'
assert digest(base_path) == '1d8c4fd4b0521f931ede6d511db13d7be537918d7ee670d9d169dba83be5a7ac'
tree = ET.parse(base_path)
ship = tree.find('ship')
base = part_map(ship)
base_groups = group_map(ship)
outputs = base.copy()
members = {key:membership(g) for key,g in base_groups.items()}
taken = set()
changes = {}
for area in ('bow_finish','lamp_finish','shelf_fit'):
    path = HERE/area/'branch.na'
    other = ET.parse(path).find('ship')
    data = part_map(other)
    added = sorted(data.keys()-base.keys())
    removed = sorted(base.keys()-data.keys())
    modified = sorted(i for i in data.keys() & base.keys() if shape(data[i])!=shape(base[i]))
    edited = set(added + removed + modified)
    if taken.intersection(edited):
        raise ValueError(('Branch ID conflict',area,sorted(taken&edited)))
    taken.update(edited)
    for i in removed:
        del outputs[i]
    for i in added+modified:
        outputs[i] = data[i]
    groups = group_map(other)
    assert groups.keys() == base_groups.keys()
    for k, g in groups.items():
        assert g.get('primary') == base_groups[k].get('primary')
        prior = set(membership(base_groups[k]))
        ids = membership(g)
        erase = prior - set(ids)
        members[k] = [i for i in members[k] if i not in erase]
        members[k].extend(i for i in ids if i not in prior and i not in members[k])
    changes[area] = dict(added=added, removed=removed, modified=modified, sha256=digest(path))
for p in ship.findall('part'):
    ship.remove(p)
groups = ship.find('partGroups')
at = list(ship).index(groups)
for j,p in enumerate(outputs.values()):
    ship.insert(at+j,p)
for k, ids in members.items():
    assert set(ids) <= outputs.keys() and int(base_groups[k].get('primary')) in ids
    base_groups[k].set('ids',','.join(map(str,ids)))
ET.indent(tree,space='  ')
out = HERE/'delivery.na'
out.write_bytes(ET.tostring(tree.getroot(),encoding='utf-8').replace(b'\n',b'\r\n')+b'\r\n')
ps = parts(out)
assert set(ps) == set(outputs)
assert all(shape(ps[i]) == shape(p) for i,p in outputs.items())
assert len(ps) <= 5000
lamp_check = importlib.util.spec_from_file_location('lamp_geometry', HERE/'lamp_finish/repair.py')
lamp_geometry = importlib.util.module_from_spec(lamp_check)
lamp_check.loader.exec_module(lamp_geometry)
lamp_report = json.loads((HERE/'lamp_finish/report.json').read_text(encoding='utf-8'))
assert lamp_report['sha256'] == changes['lamp_finish']['sha256']
floor_ids = {key: row['floor_parts'] for key,row in lamp_report['lamps'].items()}
lamp_results = lamp_geometry.verify(out, floor_ids)
assert json.loads((HERE/'shelf_fit/construction.json').read_text(encoding='utf-8'))['sha256'] == changes['shelf_fit']['sha256']
shelf_results = verify_shelves(out,HERE/'shelf_fit')
assembly = inspect_file(out)
assert set(assembly['issues']) <= {'inherited_repeated_vertices'}, assembly['issues']
assert max(assembly['seams_m'].values()) <= .001
deck = fore_deck_contact(ps)
assert deck['penetrating_area_m2'] == 0
bow = inspect_bow(out)
assert all(max(row[1:]) <= .001 for row in bow['station_vertex_mismatch_directed'])
aft_check(ps)
forward_check(ps)
dest = ROOT/'outputs'/('Schlieffen_V23_Final_'+str(len(ps))+'.na')
if dest.exists() and digest(dest)!=digest(out):
    raise FileExistsError(dest)
if not dest.exists():
    with dest.open('xb') as handle:
        handle.write(out.read_bytes())
assert digest(dest)==digest(out)
saved = ET.parse(dest).find('ship')
assert len(part_map(saved)) == len(ps) and len(group_map(saved)) == len(base_groups)
report=dict(file=str(dest),sha256=digest(dest),counts=assembly['counts'],assembly=assembly,deck=deck,bow=bow,lamps=lamp_results,shelves=shelf_results,branches=changes,game_loaded=False)
(HERE/'delivery.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),'utf-8')
print(dest, digest(dest), assembly['counts'], deck)

