"""Verify the edge-only decks from the saved XML, including sloping contact faces."""
import argparse
import json
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union

from build import FORE_LOWER, FRONT_TRIMS, OLD_FINISH
from build import mesh, parse, volume  # also sets the native tools import path
from audit_na import compare_na, member_ids, signature


TOL = .001
JOIN_Z = .00005
PROTECTED = {3, 40, 1417, 1418}


def groups(ship):
    return {g.get('hotkey'): g for g in ship.findall('partGroups/group')}


def groups_check(before, after, new_ids, rims):
    old, new = groups(before), groups(after)
    errors = []
    if list(old) != list(new):
        return ['original hotkeys or their order changed']
    for key, old_group in old.items():
        next_group = new[key]
        metadata = lambda grp: {k: v for k, v in grp.attrib.items() if k != 'ids'}
        if metadata(next_group) != metadata(old_group):
            errors.append(f'group {key}: metadata/primary changed')
        current = member_ids(next_group.get('ids'))
        original = [i for i in member_ids(old_group.get('ids')) if i in new_ids]
        if [i for i in current if i in original] != original:
            errors.append(f'group {key}: original member assignment or order changed')
        expected_extra = ({70000, 70001} if key == '1' else rims if key == '5' else set())
        expected_extra = expected_extra - set(original)
        extras = [i for i in current if i not in original]
        if len(extras) != len(set(extras)) or set(extras) != expected_extra:
            errors.append(f'group {key}: extra additions differ from declared replacements')
    return errors


def station_finish(part):
    geometry = mesh(part)
    if geometry is None:
        return False
    a = geometry[0]
    return bool(np.allclose([a[:, 2].min(), a[:, 2].max()], [82.46, 87.06],
                            rtol=0, atol=.0002)
                and 5.38 <= a[:, 1].min() and a[:, 1].max() < 5.501)


def polygons(geometry):
    if geometry.is_empty:
        return
    if geometry.geom_type == 'Polygon':
        yield geometry
    elif hasattr(geometry, 'geoms'):
        for sub in geometry.geoms:
            yield from polygons(sub)


def height_at(triangle, xz):
    normal = np.cross(triangle[1] - triangle[0], triangle[2] - triangle[0])
    dxz = xz - triangle[0, [0, 2]]
    return triangle[0, 1] - (dxz @ normal[[0, 2]]) / normal[1]


def support_surface(ship, parts):
    hull_ids = set(member_ids(groups(ship)['1'].get('ids'))) | {3}
    triangles = []
    owners = []
    for iid in hull_ids:
        geom = mesh(parts[iid])
        if geom is None:
            continue
        vertices, faces = geom
        tris = vertices[faces]
        normals = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        # This deck and the marked red shell have upward-facing horizontal or
        # sloping top faces. Vertical faces do not support the strips from below.
        mask = normals[:, 1] > .5 * np.linalg.norm(normals, axis=1)
        triangles.extend(tris[mask])
        owners.extend([iid] * int(mask.sum()))
    tris = np.array(triangles)
    return tris, np.array(owners), tris.min(1), tris.max(1)


def support_check(vertices, shell):
    tris, owners, shell_lo, shell_hi = shell
    area = uncovered_area = outer_area = max_height = 0.
    supporting = set()
    # Actual native F triangles on the underside, also when the strip slopes.
    for face in [[1, 0, 5], [5, 0, 4]]:
        target = vertices[face]
        footprint = Polygon(target[:, [0, 2]])
        area += footprint.area
        lo, hi = target.min(0) - TOL, target.max(0) + TOL
        nearby = np.flatnonzero(np.all(shell_hi >= lo, axis=1) & np.all(shell_lo <= hi, axis=1))
        overlap = []
        for idx in nearby:
            support = tris[idx]
            shape = Polygon(support[:, [0, 2]])
            for sub in polygons(footprint.intersection(shape)):
                if sub.area < 1e-14:
                    continue
                points = np.asarray(sub.exterior.coords)
                # The difference of two planar heights is affine. Its absolute
                # maximum on this polygon occurs at one of the boundary vertices.
                difference = float(np.max(np.abs(height_at(target, points) - height_at(support, points))))
                if difference <= TOL:
                    overlap.append(sub)
                    supporting.add(int(owners[idx]))
                    max_height = max(max_height, difference)
        covered = unary_union(overlap)
        uncovered_area += footprint.difference(covered).area
        # Allow the independently quantized shell boundary its measured 20 µm
        # planimetric margin. Report raw unbuffered area separately.
        outer_area += footprint.difference(covered.buffer(.00002)).area
    return dict(area_xz_m2=area, uncovered_xz_m2=uncovered_area,
                outside_20um_xy_m2=outer_area, max_vertical_m=max_height,
                supporting_parts=sorted(supporting))


def verify(source, candidate, work, out):
    before, before_ship, old = parse(source)
    after, after_ship, new = parse(candidate)
    changes = json.loads(work.read_text(encoding='utf-8'))
    rims = set(changes['rim_ids'])
    eligible = set(FORE_LOWER) | {1365}
    eligible.update(i for pair in FRONT_TRIMS for i in pair if i is not None)
    fg = groups(before_ship)
    old_finishes = {k: [i for i in member_ids(fg[k].get('ids')) if station_finish(old[i])]
                    for k in ('3', '4', '5')}
    allowed_removed = set(OLD_FINISH) | {1314, 1315} | set(old_finishes['3'] + old_finishes['4'])
    eligible.update(old_finishes['5'])
    diff = compare_na(source, candidate, allow_removed=allowed_removed,
                      allow_changed=eligible, max_added=len(changes['added']), new_decimals=5)
    errors = list(diff['errors'])
    if set(diff['removed_ids']) != allowed_removed:
        errors.append('removed instances differ from the scoped platform pieces')
    if not set(diff['added_ids']) <= rims | {70000, 70001}:
        errors.append('addition outside the boundary and two structural shell closures')
    if before.getroot().attrib != after.getroot().attrib or before_ship.attrib != after_ship.attrib:
        errors.append('ship or root metadata changed')
    compare_children = lambda e, skip: [signature(c) for c in e if c.tag not in skip]
    if (compare_children(before.getroot(), {'ship'}) != compare_children(after.getroot(), {'ship'})
            or compare_children(before_ship, {'part', 'partGroups'}) != compare_children(after_ship, {'part', 'partGroups'})):
        errors.append('metadata elements changed')
    errors.extend(groups_check(before_ship, after_ship, set(new), rims))
    if diff['sha256'] != changes['output_sha256'] or diff['input_sha256'] != changes['input_sha256']:
        errors.append('build record hashes do not match these files')
    for iid in PROTECTED | {i for i, p in old.items() if p.get('id') == '618'}:
        if signature(old[iid]) != signature(new[iid]):
            errors.append(f'protected part {iid} changed')
    for iid in set(diff['added_ids'] + diff['changed_ids']):
        v, f = mesh(new[iid])
        normals = np.cross(v[f[:2, 1]] - v[f[:2, 0]], v[f[:2, 2]] - v[f[:2, 0]])
        if normals[:, 2].sum() <= 0 or v[:4, 2].mean() <= v[4:, 2].mean() or volume(v, f) <= 0:
            errors.append(f'701 {iid}: volume or forward face')
    shell = support_surface(after_ship, new)
    rim_checks, intervals, contact_links = {}, {-1: [], 1: []}, []
    for iid in sorted(rims):
        part = new[iid]
        if part.get('id') != '701' or part.get('ignorePhysics') != 'true':
            errors.append(f'edge {iid}: type or paint-only physics')
        verts, _ = mesh(part)
        result = support_check(verts, shell)
        rim_checks[iid] = result
        if not result['supporting_parts'] or result['outside_20um_xy_m2'] > 1e-12:
            errors.append(f'edge {iid}: rim underside lacks local shell support')
        side = 1 if verts[:, 0].mean() > 0 else -1
        intervals[side].append((verts[:, 2].min(), verts[:, 2].max(), iid, verts))
    gaps = []
    for side, sections in intervals.items():
        sections.sort(key=lambda s: s[0])
        for (za, zb, i, va), (zc, zd, j, vb) in zip(sections, sections[1:]):
            if zc-zb > JOIN_Z:
                gaps.append([side, float(zb), float(zc)])
                continue
            # Both ABCD and I–IV use the same outer/inner and lower/upper order.
            separation = float(np.max(np.linalg.norm(va[:4] - vb[4:], axis=1)))
            contact_links.append(dict(side=side, first=i, second=j, max_m=separation))
            if separation > TOL:
                errors.append(f'edge joint {i}/{j}: {separation:.6g} m')
    expected_gaps = [[s, a, b] for s in (-1, 1) for a, b in ((-80.01, 49.93), (61.89, 63.35))]
    if len(gaps) != len(expected_gaps) or not np.allclose(gaps, expected_gaps, atol=JOIN_Z, rtol=0):
        errors.append('unexpected longitudinal break in deck edging')
    surface_finish = []
    for key in ('3', '4'):
        for iid in member_ids(groups(after_ship)[key].get('ids')):
            model = mesh(new[iid])
            if model is None:
                continue
            lo, hi = model[0].min(0), model[0].max(0)
            for za, zb, ya, yb in [(49.93, 87.06, 5.38, 5.51), (-116.7, -80.01, 3.05, 3.10)]:
                if min(hi[2], zb) - max(lo[2], za) > JOIN_Z and lo[1] >= ya and hi[1] <= yb:
                    surface_finish.append(iid)
    if surface_finish:
        errors.append(f'deck finish panels on target platforms: {surface_finish}')
    report = dict(passed=not errors, source_sha256=diff['input_sha256'],
                  candidate_sha256=diff['sha256'], file=str(candidate), parts=len(new),
                  structural_diff=diff, surviving_group_members_and_primaries_checked=True,
                  rim_count=len(rims), contact_pieces=len(rim_checks),
                  projected_underside_m2=sum(q['area_xz_m2'] for q in rim_checks.values()),
                  raw_uncovered_m2=sum(q['uncovered_xz_m2'] for q in rim_checks.values()),
                  projected_outside_20micrometre_margin_m2=sum(q['outside_20um_xy_m2'] for q in rim_checks.values()),
                  max_support_vertical_m=max(q['max_vertical_m'] for q in rim_checks.values()),
                  actual_cap_links=len(contact_links), max_cap_vertex_m=max(q['max_m'] for q in contact_links),
                  surface_finish=surface_finish, contact_details=rim_checks, joint_details=contact_links,
                  deliberate_deck_open_spans=gaps, errors=errors, game_runtime_test=False)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in
                      ('structural_diff', 'contact_details', 'joint_details')}, indent=2))
    return report


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'candidate', 'build_record', 'out'):
        ap.add_argument(name, type=Path)
    args = ap.parse_args()
    raise SystemExit(0 if verify(args.source, args.candidate, args.build_record, args.out)['passed'] else 1)
