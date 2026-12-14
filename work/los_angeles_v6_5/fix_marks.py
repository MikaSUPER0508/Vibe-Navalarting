from collections import Counter
from copy import deepcopy
from hashlib import sha256
from itertools import chain, count
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import json
import os
import sys
import tempfile
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont
import numpy as np
from shapely import Polygon, union_all


HERE = Path(__file__).resolve().parent
WORK = HERE.parent / 'los_angeles_v6_4'
HISTORY = Path.home() / 'Documents/Codex/2026-11-28/new-chat-2'
os.chdir(HISTORY)
sys.path.insert(0, str(WORK))
from inspect_reference import (F, GLYPHS, HULL_GROUPS, REGIONS, SOURCE, as_ids, groups, map_parts, mesh, mesh_for_rudder,
                               native_triangles, raster, scene, world_rotation, write_xyz, xyz)
from tune import LABELS, check_marks, displacement_curve, fit_digit, game_values, reference_digits, stats
from skin_marks import make_paint, side_surface

SAVES = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
BASE = SAVES / 'Los_Angeles_I_V6_4_Dive_Trim.na'
SNAPSHOT = HERE / 'input_v6_4.na'
NAME = 'Los_Angeles_I_V6_5_Readable_Marks.na'
OUTPUT = HERE.parents[1] / 'outputs/Los_Angeles_I_V6_5'
PALETTE = {'7F4134': '613128', '7C4236': '5E3229', '7A4034': '5D3128', '583428': '472A20',
           '763328': '5A2720', '703329': '562720', '6B392C': '532C22', '503B2A': '433224',
           '453A2A': '3E3426', '403E2E': '3D3C2C'}
PAINT_GROUPS = ('Hull underwater', 'Waterline transition', 'Side surface detail', 'Fixed planes', 'Control leaves')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def canonical(element):
    return tuple((node.tag, node.attrib) for node in element.iter())


def replace_marks(ship, old_marks):
    parts = map_parts(ship)
    named = groups(ship)
    hull = scene(parts, [i for name in HULL_GROUPS for i in as_ids(named[name])])
    tail = mesh_for_rudder(parts, as_ids(named['Control leaves']) + as_ids(named['Sail fittings']))
    surfaces = {'bow': hull, 'stern': tail}
    glyph_templates = map_parts(ET.parse(WORK / 'input_with_red_marker.na').find('ship'))
    first_mark = min(list(ship).index(parts[m['id']]) for m in old_marks)
    for i in {i for mark in old_marks for i in mark['pieces']}:
        ship.remove(parts.pop(i))
    new_ids = count(8140)
    marks = []
    for (region, body), labels in zip(surfaces.items(), LABELS):
        for side in (-1, 1):
            old = [m for m in old_marks if m['region'] == region and m['side'] == side]
            slots = list(reference_digits(region, side, labels))
            index = 0
            for label in labels:
                source_slots = slots[index:index + len(label)]
                game_order = sorted(source_slots, key=lambda slot: side * slot[2])
                for digit, prior, (_, y, z, height, width) in zip(label, old[index:index + len(label)], game_order, strict=True):
                    part = deepcopy(glyph_templates[prior['id']])
                    assert part.get('id') == str(1157 + int(digit))
                    nearby = body[(body[:, :, 2].min(1) < z + .3) & (body[:, :, 2].max(1) > z - .3) &
                                  (body[:, :, 1].min(1) < y + .4) & (body[:, :, 1].max(1) > y - .2)]
                    mark = fit_digit(part, side_surface(nearby, side), side, y, z, height, width, unity_view=True)
                    part.set('ignorePhysics', 'true')
                    mat = world_rotation(xyz(part, 'rotation'))
                    assert mat[0, 2] * side > 0 and mat[2, 0] * side < 0 and mat[1, 1] > 0
                    if mark['max_gap_m'] > .00072:
                        size = xyz(part, 'scale')
                        front = xyz(part, 'position') + .01 * size[2] * mat[:, 2]
                        pieces = make_paint(GLYPHS[part.get('id')], mat, size, front, nearby, side,
                                            chain([mark['id']], new_ids), part.find('color').get('hex'))
                    else:
                        pieces = [part]
                    for piece in pieces:
                        ship.insert(first_mark, piece)
                        first_mark += 1
                    marks.append(dict(mark, pieces=[int(p.get('instanceId')) for p in pieces], region=region,
                                      side=side, label=label, projected_shear=mat[1, 0] / mat[2, 0]))
                index += len(label)
    return marks, surfaces


def maintain_draft(ship, marks, target, baseline):
    parts = map_parts(ship)
    decal_ids = {i for mark in marks for i in mark['pieces'] if parts[i].get('id') == '701'}
    position, volume, mass = game_values(parts)
    decal = np.isin(list(parts), list(decal_ids))
    below = decal & (position[:, 1] < target)
    above = decal & ~below
    use = volume > 0

    def net(values, weights):
        height, curve = displacement_curve(position[use], values[use])
        return np.array([values.sum(), np.interp(target, height, curve) - weights.sum()])

    current = net(volume, mass)
    columns = [net(volume + volume * mask, mass + mass * mask) - current for mask in (below, above)]
    factors = 1 + np.linalg.solve(np.column_stack(columns), [baseline['total_volume_m3'], 0] - current)
    assert np.all((factors > .5) & (factors < 1.8)), factors
    for mask, factor in zip((below, above), factors):
        correction = factor ** (1 / 3)
        for index in np.array(list(parts))[mask]:
            part = parts[index]
            vertex = part.find('vertexData')
            for key, value in vertex.attrib.items():
                if key != 'sym':
                    vertex.set(key, f'{float(value) / correction:.9g}')
            write_xyz(part, 'scale', [correction] * 3)


def perimeter(shape):
    low_x, low_y, high_x, high_y = shape.bounds
    from shapely.affinity import affine_transform
    return affine_transform(shape, [1 / (high_x - low_x), 0, 0, 1 / (high_y - low_y),
                                    -low_x / (high_x - low_x), -low_y / (high_y - low_y)])


def verify_reading(parts, marks):
    from shapely.affinity import scale

    whole = []
    for mark in marks:
        digit, side = mark['digit'], mark['side']
        glyph = GLYPHS[str(1157 + int(digit))]
        reference = glyph[np.max(abs(glyph[:, :, 2] - .01), axis=1) < .00003]
        expected = perimeter(union_all([Polygon(face[:, :2] * [-1, 1]) for face in reference], grid_size=1e-6))
        shapes = []
        vertices = []
        for i in mark['pieces']:
            part = parts[i]
            if part.get('id') == '701':
                piece = mesh(part)[0][(0 if side > 0 else 1)::2][[0, 1, 3, 2]]
                pieces = [piece]
                vertices.append(piece)
            else:
                pieces = (reference * xyz(part, 'scale')) @ world_rotation(xyz(part, 'rotation')).T + xyz(part, 'position')
            for piece in pieces:
                lateral = side * (piece[:, 2] - mark['base_z'])
                up = piece[:, 1] - mark['base_y'] - mark['projected_shear'] * (piece[:, 2] - mark['base_z'])
                shapes.append(Polygon(np.column_stack((lateral, up))))
        actual = perimeter(union_all(shapes, grid_size=1e-7))
        mirror = scale(expected, xfact=-1, yfact=1, origin=(.5, .5))
        overlap = actual.intersection(expected).area / actual.union(expected).area
        mirrored_overlap = actual.intersection(mirror).area / actual.union(mirror).area
        assert overlap > .97, (mark['id'], digit, overlap)
        if digit in '2345679':
            assert overlap > mirrored_overlap + .045, (mark['id'], digit, overlap, mirrored_overlap)
        mark['upright_mesh_overlap'] = overlap
        mark['mirrored_mesh_overlap'] = mirrored_overlap
        if len(vertices) > 1:
            world = np.concatenate(vertices)
            cell = np.repeat(np.arange(len(vertices)), 4)
            separation = world[:, None] - world[None, :]
            joins = (cell[:, None] != cell[None, :]) & (np.linalg.norm(separation[:, :, 1:], axis=2) < .00005)
            snap = float(np.max(np.linalg.norm(separation[joins], axis=1), initial=0))
            assert snap <= .001, (mark['id'], snap)
            mark['matching_vertex_gap_m'] = snap
        whole.append(overlap)
    for (region, labels) in zip(REGIONS, LABELS):
        for side in (-1, 1):
            local = [m for m in marks if m['region'] == region and m['side'] == side]
            offset = 0
            for label in labels:
                row = local[offset:offset + len(label)]
                assert ''.join(m['digit'] for m in sorted(row, key=lambda mark: side * mark['base_z'])) == label
                offset += len(label)
    return min(whole)


def paint(ship):
    parts = map_parts(ship)
    named = groups(ship)
    changes = {}
    for i in {i for name in PAINT_GROUPS for i in as_ids(named[name])}:
        color = parts[i].find('color')
        shade = color.get('hex')
        if shade in PALETTE:
            color.set('hex', PALETTE[shade])
            changes[i] = (shade, PALETTE[shade])
    return changes


def preview(original, result, target):
    images = [list(native_triangles(ship)) for ship in (original, result)]
    canvas = Image.new('RGB', (1310, 1100), '#e8edf0')
    draw = ImageDraw.Draw(canvas)
    font = 'C:/Windows/Fonts/msyh.ttc'
    title, medium, caption = [ImageFont.truetype(font, s) for s in (32, 21, 17)]
    draw.text((28, 18), '洛杉矶 I · V6.5 双舷标尺与船底红漆', fill='#18262f', font=title)
    draw.text((28, 68), '按 NavalArt 侧视方向，从每舷艇壳外侧向内看', fill='#3b535f', font=caption)
    for column, (region, side, label) in enumerate((('bow', -1, '左舷艇艏'), ('bow', 1, '右舷艇艏'),
                                                    ('stern', -1, '左舷艉舵'), ('stern', 1, '右舷艉舵'))):
        x = 28 + column * 322
        draw.text((x, 110), label, fill='#18262f', font=medium)
        for j, (data, heading) in enumerate(zip(images, ('V6.4', 'V6.5'))):
            left = x + j * 149
            draw.text((left, 145), heading, fill='#3b535f', font=caption)
            rgb, _ = raster(data, region, side, unity_view=True)
            area = (211, 65, 445, 1347) if region == 'bow' else (207, 63, 441, 908)
            pic = Image.fromarray(rgb).crop(area)
            pic.thumbnail((138, 500), Image.Resampling.LANCZOS)
            canvas.paste(pic, (left + (138 - pic.width) // 2, 175))
    REGIONS['full'] = (2., 0., 114., 19., '')
    for i, (data, heading, swatch) in enumerate(zip(images, ('V6.4 船底红漆', 'V6.5 船底红漆'), ('7F4134', '613128'))):
        y = 684 + i * 198
        draw.text((28, y), heading, fill='#18262f', font=medium)
        draw.rounded_rectangle((211, y + 3, 241, y + 27), 3, fill='#' + swatch)
        draw.text((252, y + 1), '#' + swatch, fill='#3b535f', font=caption)
        rgb, _ = raster(data, 'full', 1, unity_view=True, resolution=10.6)
        crop = Image.fromarray(rgb).crop((0, 42, rgb.shape[1], 196))
        canvas.paste(crop, (28, y + 34))
    del REGIONS['full']
    canvas.save(target)


def publish(candidate, baseline_hash):
    assert digest(BASE) == baseline_hash
    final = SAVES / NAME
    if not final.exists():
        with tempfile.NamedTemporaryFile(dir=SAVES, suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(candidate.read_bytes())
        try:
            assert digest(temporary) == digest(candidate)
            os.rename(temporary, final)
        finally:
            temporary.unlink(missing_ok=True)
    assert digest(final) == digest(candidate)
    return final


def main():
    prior = json.loads((WORK / 'verification.json').read_text(encoding='utf-8'))
    baseline_hash = digest(SNAPSHOT)
    assert baseline_hash == prior['sha256'] == digest(BASE)
    old_ship = ET.parse(SNAPSHOT).find('ship')
    old = map_parts(old_ship)
    old_mark_ids = {i for m in prior['marks'] for i in m['pieces']}
    doc = ET.parse(SNAPSHOT)
    ship = doc.find('ship')
    marks, surfaces = replace_marks(ship, prior['marks'])
    colors = paint(ship)
    target = prior['target_m']
    maintain_draft(ship, marks, target, prior['after'])
    ship.set('description', 'Los Angeles I V6.5 | Correct draft numeral orientation and dark red underwater hull')
    out = HERE / NAME
    ET.indent(doc.getroot(), space='  ')
    doc.write(out, encoding='utf-8', xml_declaration=True)
    final_ship = ET.parse(out).find('ship')
    parts = map_parts(final_ship)
    assert len(parts) == len(final_ship.findall('part'))
    new_mark_ids = {i for mark in marks for i in mark['pieces']}
    assert set(old) - old_mark_ids == set(parts) - new_mark_ids and len(marks) == 68
    assert canonical(old_ship.find('partGroups')) == canonical(final_ship.find('partGroups'))
    for ident in set(old) - old_mark_ids:
        p = deepcopy(parts[ident])
        if ident in colors:
            assert p.find('color').get('hex') == colors[ident][1]
            p.find('color').set('hex', colors[ident][0])
        assert canonical(old[ident]) == canonical(p), ident
    check_marks(marks, parts, surfaces, unity_view=True)
    fidelity = verify_reading(parts, marks)
    hull_cells = np.array([mesh(p)[0] for p in parts.values() if p.get('id') == '701'])
    forwards = hull_cells[:, :4, 2].mean(1) - hull_cells[:, 4:, 2].mean(1)
    face = hull_cells[:, F[:2]]
    assert forwards.min() > 0 and np.cross(face[:, :, 1]-face[:, :, 0], face[:, :, 2]-face[:, :, 0])[:, :, 2].sum(1).min() > 0
    after = stats(parts, target)
    assert abs(after['waterline_m'] - target) < .001
    assert abs(after['total_volume_m3'] - prior['after']['total_volume_m3']) < .005
    OUTPUT.mkdir(parents=True, exist_ok=True)
    image = OUTPUT / 'Draft_Marks_And_Paint.png'
    preview(old_ship, final_ship, image)
    data = dict(input_hash=baseline_hash, save_hash=digest(out), count=len(parts), mark_count=len(marks),
                mark_max_gap_m=max(m['max_gap_m'] for m in marks), upright_min_mesh_overlap=fidelity,
                color_count=len(colors), original_to_dark_palette=PALETTE, color_changes=colors,
                checked_701=len(hull_cells), target_waterline_m=target, after=after, marks=marks, game_trial=False)
    report = OUTPUT / 'verification.json'
    report.write_text(json.dumps(data, indent=2), encoding='utf-8')
    guide = OUTPUT / '潜航操作说明.md'
    guide.write_text((WORK / guide.name).read_text(encoding='utf-8').replace('V6.4', 'V6.5').replace(BASE.name, NAME), encoding='utf-8')
    print('parts:', len(parts), 'changes:', Counter(colors.values()), 'max_gap:', data['mark_max_gap_m'],
          'upright_overlap:', fidelity, 'waterline:', after['waterline_m'])
    if '--install' not in sys.argv:
        return
    installed = publish(out, baseline_hash)
    payload = {installed.name: installed, 'Original/input_v6_4.na': SNAPSHOT, image.name: image,
               'verification.json': report, '潜航操作说明.md': guide, 'Build/fix_marks.py': Path(__file__),
               'Build/tune.py': WORK / 'tune.py', 'Build/inspect_reference.py': WORK / 'inspect_reference.py',
               'Build/skin_marks.py': WORK / 'skin_marks.py'}
    checksums = {k: digest(v) for k, v in payload.items()}
    archive = OUTPUT / 'Los_Angeles_I_V6_5_Delivery.zip'
    with ZipFile(archive, 'w', compression=ZIP_DEFLATED, compresslevel=7) as package:
        for location, path in payload.items():
            package.write(path, location)
        manifest = dict(sha256=checksums, input_save=str(BASE), installed_save=str(installed),
                        obj=str(SOURCE), obj_sha256=digest(SOURCE), scale=68.81, game_trial=False)
        package.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    with ZipFile(archive) as package:
        assert package.testzip() is None
        assert all(sha256(package.read(k)).hexdigest() == v for k, v in checksums.items())
    print(installed, digest(installed), sep='\n')


if __name__ == '__main__':
    main()
