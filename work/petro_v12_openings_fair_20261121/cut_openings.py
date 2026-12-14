from collections import defaultdict

from common import *


BLOCKERS = {
    6.3255: (15775,),
    10.8255: (15892,),
    16.4625: (15964,),
    22.0755: (15983, 16164),
    28.8255: (16006,),
    33.1395: (16021,),
}


def surveyed_openings():
    result = []
    for floor in json.loads((D/'opening_survey.json').read_text('utf8')):
        height = float(floor['y'])
        for data in floor['untreated_holes']:
            original = Polygon(data['shape'])
            # The three ladder hatches have rounded corners. One bevel per
            # corner keeps the opening size without a row of tiny panels.
            if height == 16.4625:
                left, aft, right, fore = original.bounds
                bevel = .114
                opening = Polygon([(left+bevel,aft), (right-bevel,aft),
                                   (right,aft+bevel), (right,fore-bevel),
                                   (right-bevel,fore), (left+bevel,fore),
                                   (left,fore-bevel), (left,aft+bevel)])
            elif len(data['shape']) > 5:
                opening = original.simplify(.026, preserve_topology=True)
                opening = opening.buffer(.011, join_style=2).intersection(box(*original.bounds))
            else:
                opening = original
            result.append((height, opening, data))
    assert len(result) == 8
    return result


def rebuild_floor(part, mask):
    vertices, faces = ng.mesh(part)
    low, high = vertices[:,1].min(), vertices[:,1].max()
    outline = flat_top(part, high)
    bottom = flat_top(part, low)
    assert outline.symmetric_difference(bottom).area < 1e-5
    assert np.min(np.abs(vertices[:,1,None] - [low,high]), axis=1).max() < 1e-6
    assert mask.difference(outline).area < .00015
    remainder = outline.difference(mask)
    cells = sorted(chase_runs(remainder, min_width=.0015, min_z=.0004),
                   key=lambda cell: Polygon(cell).area, reverse=True)
    pieces = [prism(cell, low, high, part) for cell in cells]
    footprints = []
    for piece in pieces:
        v, f = ng.mesh(piece)
        assert ng.volume(v, f) > 1e-8
        footprints.append(flat_top(piece, high))
    joined = union_all(footprints, grid_size=GRID)
    difference = joined.symmetric_difference(remainder).area
    overlap = sum(p.area for p in footprints) - joined.area
    assert max(difference, abs(overlap), joined.intersection(mask).area) < .00015, (difference, overlap)
    return pieces, dict(slab=[float(low),float(high)], new_panels=len(pieces),
                        aperture_area=float(outline.intersection(mask).area), outline_delta_m2=float(difference))


def build(anchor_variant):
    root, original = load(SOURCE)
    _, anchor_edit = load(D/f'anchor_{anchor_variant}.na')
    liner = PRIOR_BUILD['anchor']['new_1669']
    ship = root.find('ship')
    locations = [(list(ship).index(original[liner]), original[liner], [anchor_edit[liner]])]
    planned = defaultdict(list)
    for height, opening, _ in surveyed_openings():
        for part_id in BLOCKERS[height]:
            planned[part_id].append(opening)
    new_ids = defaultdict(list)
    next_id = max(original)+1
    edits = {}
    for part_id, masks in planned.items():
        part = original[part_id]
        pieces, report = rebuild_floor(part, union_all(masks, grid_size=GRID))
        pieces[0].set('instanceId', str(part_id))
        for extra in pieces[1:]:
            extra.set('instanceId', str(next_id))
            new_ids[part_id].append(next_id)
            next_id += 1
        report['additional_ids'] = new_ids[part_id]
        edits[part_id] = report
        locations.append((list(ship).index(part), part, pieces))
    for location, old, pieces in sorted(locations, reverse=True):
        ship.remove(old)
        for index, piece in enumerate(pieces):
            ship.insert(location+index, piece)
    for group, membership in groups(root):
        extra = [new_id for part_id, ids in new_ids.items() if part_id in membership for new_id in ids]
        if extra:
            group.set('ids', ','.join([group.get('ids'), *map(str,extra)]))
    target = D/'candidate.na'
    ET.indent(root, space='  ')
    ET.ElementTree(root).write(target, encoding='utf-8', xml_declaration=True)
    result = dict(source_sha256=sha(SOURCE), candidate_sha256=sha(target), original_parts=len(original),
                  edited_parts=[liner, *edits], opening_panels=edits, mesh_variant=anchor_variant,
                  resulting_parts=len(original)+next_id-max(original)-1)
    write_json(D/'build.json',result)
    print(result)


if __name__ == '__main__':
    build(sys.argv[1])
