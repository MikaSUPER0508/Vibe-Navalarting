"""Read standalone rail models and finish-plate physics from a complete NavalArt save."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
PROJECT = WORK.parents[1]
sys.path.insert(0, str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts'))
from native_geometry import mesh, rotation

STOCK = PROJECT / 'work/工作07_5000/dataset/NavalArt_Vanilla_Parts/data/navalart_parts.csv'
ORIGINAL = WORK / 'live_V23_e57be156349b.na'
SPANS = {1293: 2, 1294: 4, 1295: 10}


def record(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    ship = ET.parse(path).find('ship')
    pieces = ship.findall('part')
    parts = {int(p.get('instanceId')): p for p in pieces}
    assert len(parts) == len(pieces)
    groups = {g.get('hotkey'): set(map(int, g.get('ids').split(',')))
              for g in ship.findall('partGroups/group')}
    return parts, groups


def fields(p):
    return (p.tag, tuple(sorted(p.attrib.items())), (p.text or '').strip(), tuple(fields(c) for c in p))


def enabled(p):
    return p.get('ignorePhysics') != 'true'


def vec(p, tag):
    return np.array([float(p.find(tag).get(k)) for k in 'xyz'])


def rail_ends(p, span):
    tip = rotation(p.find('rotation'))[:, 2] * vec(p, 'scale')[2] * span * .5
    return vec(p, 'position') + np.stack((-tip, tip))


def endpoint_error(first, second):
    return float(min(np.linalg.norm(first - order, axis=1).max() for order in (second, second[::-1])))


def deck_thickness(p):
    v, _ = mesh(p)
    # Each station's top and bottom share X/Z on the integrated deck plates.
    heights = []
    for xz in np.unique(v[:, [0, 2]].round(7), axis=0):
        col = v[np.max(abs(v[:, [0, 2]] - xz), axis=1) < .00000011, 1]
        if len(col) != 2:
            raise ValueError(f'Invalid solid deck corner pair on {p.get("instanceId")}')
        heights.append(float(np.ptp(col)))
    return min(heights), max(heights)


def validate(candidate, base, out):
    original, refs = read(base)
    parts, groups = read(candidate)
    new = parts.keys() - original.keys()
    problems = []
    def require(check, issue):
        if not check:
            problems.append(issue)

    with STOCK.open(encoding='utf-8-sig', newline='') as f:
        rail_catalog = {int(r['id']): r for r in csv.DictReader(f)
                        if r['category'] == 'decoration' and any(
                            word in r['name_zh'] for word in ('栏杆', '护栏', '扶手'))}
    standalone = {i: int(p.get('id')) for i, p in parts.items() if int(p.get('id')) in rail_catalog}
    types = Counter(standalone.values())
    unsupported = [i for i, k in standalone.items() if '全支撑' not in rail_catalog[k]['name_zh']]
    require(not unsupported, f'Standalone rails without full braces: {unsupported}')
    prior = record(HERE/'report.json')
    retired = set(record(WORK/'crane/report.json')['removed_ids'])
    conversions = {int(i): row for i, row in prior['converted'].items()}
    new_runs = set(prior['new'])
    require(set(standalone) == (conversions.keys() - retired) | new_runs,
            'Complete save differs from the transformed and added rail inventory.')
    require(not set(prior['removed']) & parts.keys(), 'Former built-up handrail members still present.')
    endpoint_gaps = {}
    for i, (old_type, final_type, _) in conversions.items():
        if i in retired:
            require(i not in parts, f'Old crane rail {i} remains.')
            continue
        require(int(original[i].get('id')) == old_type and standalone.get(i) == final_type, f'Rail type mismatch {i}.')
        span = SPANS[final_type]
        endpoint_gaps[i] = endpoint_error(rail_ends(original[i], span), rail_ends(parts[i], span))
    for i, a, b in prior['landings_stairs']:
        endpoint_gaps[i] = endpoint_error(np.array([a, b]), rail_ends(parts[i], SPANS[standalone[i]]))
    require(max(endpoint_gaps.values(), default=0) <= .001, 'A rail endpoint moved over 1 mm.')

    upper = record(WORK/'upper/report.json')['roles']
    gun_rims = set(record(WORK/'gun_deck/integration_build.json')['rim_ids'])
    stern = record(WORK/'stern/report.json')
    upper_wood = {i for i in groups['0'] if parts[i].find('color').get('deckType') == 'Wooden'}
    deck_overlays = {i for i in groups['4'] if parts[i].get('id') == '701'}
    glass = {i for i in groups['0'] if parts[i].get('id') == '701' and parts[i].find('color').get('hex') == '39464D'}
    coating_categories = {'deck finish panels': sorted(deck_overlays),
                          'upper wooden finish': sorted(upper_wood),
                          'bridge glazing overlays': sorted(glass),
                          '150 mm platform edge finish': sorted(gun_rims)}
    finish_ids = set().union(*coating_categories.values())
    failed_finish = sorted(i for i in finish_ids if i not in parts or enabled(parts[i]))
    require(not failed_finish, f'Finish-only instances require ignorePhysics=true: {failed_finish}')

    # These are full-height integral deck solids; their top wood/grading is the part material itself.
    stern_wood = sorted(set(stern['deck']) & groups['3'])
    stern_edges = sorted(set(stern['deck']) & groups['5'])
    ledger = {}
    for template, ids in ((5718, stern_wood), (5716, stern_edges)):
        for i in ids:
            part = parts[i]
            minimum, maximum = deck_thickness(part)
            require(max(abs(minimum-.11),abs(maximum-.11)) < .001 and
                    enabled(part) == enabled(original[template]), f'Stern structural deck semantics changed for {i}.')
            ledger[i] = dict(source=template, min_thickness_m=minimum, max_thickness_m=maximum,
                             ignorePhysics=part.get('ignorePhysics'))
    require(len(stern_wood)==8 and len(stern_edges)==16, 'Stern structural deck inventory mismatch.')

    # Classify every newly added physics-enabled instance from its construction assignment.
    structural_upper_roles = {role: set(upper[role]) for role in
                             ('圆形平台及椭圆塔座', '翼台圆座', '蓝黑共边底座', '蓝黑共边塔面', '原版楼梯',
                              '原版穿孔加强筋', '圆台梯口接板', '贯通梯口周边', '顶部平台闭合围板')}
    bow = record(WORK/'bow/bow_manifest.json')
    bow_shell = {int(i) for i, role in bow['added'].items() if role == '实体船壳'} & groups['1']
    stern_shell = set(stern['skin']) | set(stern['belts']) | {stern['split_shell']['added']}
    structure = dict(structural_upper_roles)
    structure.update(bow_shell=bow_shell, stern_shell=stern_shell, stern_integral_deck=set(ledger),
                     integral_casemate_shell={70000,70001} & groups['1'])
    unclassified = sorted(i for i in new if enabled(parts[i]) and not any(i in ids for ids in structure.values()))
    require(not unclassified, f'Unclassified added physics-enabled instances: {unclassified}')
    newly_enabled = sorted(i for i in parts.keys() & original.keys() if enabled(parts[i]) and not enabled(original[i]))
    require(not newly_enabled, f'Original ignored instances became physical: {newly_enabled}')
    g4_physical = {i for i in groups['4'] if enabled(parts[i])}
    old_hardware = set(range(12565,12569)) | set(range(12573,12577))
    require(g4_physical == old_hardware and all(parts[i].get('id')=='0' and
            fields(parts[i]) == fields(original[i]) for i in g4_physical),
            'Deck-finish group contains different physics-enabled hardware.')

    waterline_altered = sorted(i for i in groups['2'] if i not in original or fields(parts[i]) != fields(original[i]))
    require(groups['2'] == refs['2'] and not waterline_altered, 'Integral waterline bands changed.')
    paint_physics = {
        'finish_categories': coating_categories,
        'distinct_finishes_with_ignorePhysics_true': len(finish_ids)-len(failed_finish),
        'failing_finish_instances': failed_finish,
        'all_new_enabled_assignments': {k: sorted(i for i in ids & new if enabled(parts[i])) for k,ids in structure.items()},
        'unclassified_new_enabled_instances': unclassified,
        'existing_ignored_parts_reenabled': newly_enabled,
        'original_group4_solid_fittings': sorted(old_hardware),
        'integral_waterline_parts_unchanged': len(groups['2']) - len(waterline_altered),
        'integral_stern_decks': ledger,
        'physical_wooden_main_decks': sorted(i for i in groups['3'] if
                parts[i].find('color').get('deckType') == 'Wooden' and enabled(parts[i]))}
    result = dict(file=str(candidate.resolve()), sha256=digest(candidate), baseline_sha256=digest(base),
                  original_parts=len(original), candidate_parts=len(parts),
                  catalog_sha256=digest(STOCK), total_independent_rails=len(standalone),
                  rail_types={k:dict(name=rail_catalog[k]['name_zh'],count=n) for k,n in sorted(types.items())},
                  unsupported_independent_rail_ids=unsupported,
                  converted_rails_surviving=len(conversions.keys()-retired),
                  removed_old_crane_rails=sorted(conversions.keys() & retired), new_supported_rails=len(new_runs),
                  former_built_up_handrail_parts_removed=len(prior['removed']),
                  rail_endpoints_checked=len(endpoint_gaps)*2, max_rail_endpoint_error_m=max(endpoint_gaps.values()),
                  finish_physics=paint_physics, errors=problems, passed=not problems, runtime_load=False)
    out.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='finish_physics'},ensure_ascii=False))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', nargs='?', type=Path, default=WORK/'assembly_preview.na')
    parser.add_argument('--base', type=Path, default=ORIGINAL)
    parser.add_argument('--out', type=Path, default=HERE/'final_review.json')
    args=parser.parse_args()
    raise SystemExit(0 if validate(args.candidate,args.base,args.out)['passed'] else 1)
