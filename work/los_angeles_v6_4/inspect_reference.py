from collections import Counter
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HISTORY = Path.home() / 'Documents/Codex/2026-11-28/new-chat-2/work'
sys.path[:0] = [str(HISTORY), str(PROJECT / 'work/los_angeles_v5')]
from align_los_angeles_marks import mesh_for_rudder, place
from build_los_angeles_controls import HULL_GROUPS, STOCK, check_envelope, displacement_curve, world_rotation, write_xyz, xyz
from verify_v5 import F, as_ids, groups, map_parts, scene
from native_geometry import mesh

SOURCE = Path('E:/海军素材/模型/洛杉矶I/洛杉矶I.obj')
INPUT = HERE / 'input_with_red_marker.na'
GLYPHS = np.load(HISTORY / 'los_angeles_glyphs.npz')
CATALOG = PROJECT / 'work/native_catalog/raw.json'
REGIONS = {'bow': (2.43, 46.2, 2.2, 4.6, '5'), 'stern': (6.13, -50.4, 2.1, 3.2, 'rudders_7')}
RES = 300


def reference_faces():
    vertices, uv, faces = [], [], []
    name = ''
    for raw in SOURCE.read_text(encoding='utf-8-sig').splitlines():
        if not (fields := raw.split()):
            continue
        key = fields[0]
        if key == 'v':
            vertices.append([float(v) * 68.81 for v in fields[1:4]])
        elif key == 'vt':
            uv.append([float(v) for v in fields[1:3]])
        elif key == 'o':
            name = fields[1].split('los_angeles_')[-1]
        elif key == 'f' and name in ('5', 'rudders_7'):
            refs = [tuple(int(x) - 1 for x in field.split('/')[:2]) for field in fields[1:]]
            for i in range(1, len(refs) - 1):
                faces.append((name, (refs[0], refs[i], refs[i + 1])))
    vertices, uv = np.array(vertices), np.array(uv)
    for name, refs in faces:
        v, t = np.array(refs).T
        yield name, vertices[v], uv[t]


def raster(triangles, region, side, texture=None, *, unity_view=False, resolution=RES):
    cy, cz, width, height, _ = REGIONS[region]
    canvas = np.full((round(height * resolution), round(width * resolution), 3), [189, 193, 197], dtype=np.uint8)
    depths = np.full(canvas.shape[:2], -np.inf)
    for tri, value in triangles:
        screen_right = side if unity_view else -side
        points = np.column_stack(((.5 * width + screen_right * (tri[:, 2] - cz)) * resolution,
                                  (.5 * height - (tri[:, 1] - cy)) * resolution, side * tri[:, 0]))
        low = np.maximum(np.floor(points[:, :2].min(0)).astype(int), 0)
        high = np.minimum(np.ceil(points[:, :2].max(0)).astype(int), canvas.shape[:2][::-1])
        x0, y0 = low
        x1, y1 = high
        if x1 <= x0 or y1 <= y0:
            continue
        a, b, c = points
        b, c = b - a, c - a
        det = b[0] * c[1] - c[0] * b[1]
        if abs(det) < 1e-8:
            continue
        dy, dx = np.ogrid[y0:y1, x0:x1]
        dx, dy = dx + .5 - a[0], dy + .5 - a[1]
        u, v = (c[1] * dx - c[0] * dy) / det, (b[0] * dy - b[1] * dx) / det
        depth = a[2] + u * b[2] + v * c[2]
        old = depths[y0:y1, x0:x1]
        mask = (u >= 0) & (v >= 0) & (u + v <= 1) & (depth > old)
        old[mask] = depth[mask]
        if texture is not None:
            uv = value[0] + u[mask, None] * (value[1] - value[0]) + v[mask, None] * (value[2] - value[0])
            tu = np.floor((uv[:, 0] % 1) * texture.shape[1]).astype(int)
            tv = np.floor((1 - uv[:, 1] % 1) * texture.shape[0]).astype(int).clip(0, texture.shape[0] - 1)
            value = texture[tv, tu]
        canvas[y0:y1, x0:x1][mask] = value
    return canvas, depths


def native_triangles(ship):
    for part in ship.findall('part'):
        ident = part.get('id')
        color = list(bytes.fromhex(part.find('color').get('hex')[:6]))
        if ident == '701':
            points, faces = mesh(part)
            triangles = points[faces]
        elif ident in GLYPHS:
            triangles = (GLYPHS[ident] * xyz(part, 'scale')) @ world_rotation(xyz(part, 'rotation')).T + xyz(part, 'position')
        else:
            continue
        for triangle in triangles:
            yield triangle, color


def inspect():
    ship = ET.parse(INPUT).find('ship')
    parts = map_parts(ship)
    source = list(reference_faces())
    texture = np.asarray(Image.open(SOURCE.parent / 'textures/usn_ssn_los_angeles_tx.jpg').convert('RGB'))
    native = list(native_triangles(ship))
    for region, spec in REGIONS.items():
        for side in (-1, 1):
            target = HERE / f'{region}_{side:+}'
            ref, depth = raster(((v, uv) for name, v, uv in source if name == spec[-1]), region, side, texture)
            Image.fromarray(ref).save(target.with_suffix('.png'))
            np.savez_compressed(target.with_suffix('.npz'), rgb=ref, depth=depth)
            old, _ = raster(native, region, side)
            Image.fromarray(old).save(HERE / f'{region}_{side:+}_old.png')
    all_stock = json.loads(CATALOG.read_text(encoding='utf-8-sig'))
    for identifier in (5, 101, 104, 105, 106, 107, 1157, 1159):
        item = next(x for x in all_stock if x['id'] == identifier)
        print(identifier, {k:v for k,v in item.items() if k not in ('components', 'objects', 'colliders', 'meshes', 'hierarchy') and len(str(v)) < 500})
    vertices = np.array([mesh(p)[0] for p in parts.values() if p.get('id') == '701'])
    print('extents', vertices.min((0, 1)), vertices.max((0, 1)))
    print('part counts', Counter(p.get('id') for p in parts.values()))


if __name__ == '__main__':
    inspect()
