import argparse
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from assemble import load_obj, triangles


def obj_geometry(path):
    vertices, uv, normals, objects = load_obj(path)
    corners = np.concatenate([triangles(faces) for _, _, faces in objects.values()])
    image = np.asarray(Image.open(next(path.parent.glob('*_MainTex.png'))).convert('RGB'))
    coords = uv[corners[:, :, 1] - 1].mean(1)
    xx = (coords[:, 0] % 1 * image.shape[1]).astype(int)
    yy = ((1 - coords[:, 1]) % 1 * image.shape[0]).astype(int)
    return vertices[corners[:, :, 0] - 1], image[yy, xx], normals[corners[:, :, 2] - 1].mean(1)


def native_geometry(path):
    sys.path.insert(0, str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts'))
    from native_geometry import mesh, native701_sides
    all_tris, all_colors, all_normals = [], [], []
    for part in ET.parse(path).findall('./ship/part'):
        v, f = mesh(part)
        t = v[f]
        if part.get('id') == '701':
            _, sides, side_normals = native701_sides(v)
            n = side_normals[sides].mean(1)
        else:
            n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        color = bytes.fromhex(part.find('color').get('hex')[:6])
        all_tris.append(t)
        all_colors.append(np.tile(list(color), (len(t), 1)))
        all_normals.append(n)
    return np.concatenate(all_tris), np.concatenate(all_colors), np.concatenate(all_normals)


VIEWS = [
    ('STARBOARD', (1, 0, 0)),
    ('PORT', (-1, 0, 0)),
    ('OVERHEAD', (0, 1, 0)),
    ('BOW QUARTER', (1, .62, .84)),
    ('STERN QUARTER', (-1, .54, -.92)),
]


def view(geometry, direction, size, frame):
    tris, colors, normals = geometry
    camera = np.array(direction, float)
    camera /= np.linalg.norm(camera)
    up = np.array([0, 1, 0]) if camera[1] != 1 else np.array([1, 0, 0])
    right = np.cross(up, camera)
    right /= np.linalg.norm(right)
    up = np.cross(camera, right)
    basis = np.stack([right, up, camera])
    projected = tris @ basis.T
    extents = frame @ basis.T
    mid = (extents.max(0) + extents.min(0)) / 2
    factor = min((size[0] - 80) / max(1, np.ptp(extents[..., 0])),
                 (size[1] - 45) / max(1, np.ptp(extents[..., 1])))
    pixels = (projected[:, :, :2] - mid[:2]) * [factor, -factor] + np.array(size) / 2
    normals = normals / np.maximum(1e-10, np.linalg.norm(normals, axis=1))[:, None]
    geometric = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    # Correct source normal signs per visible face without smoothing native seams.
    normals *= np.where(normals @ camera < 0, -1., 1.)[:, None]
    light = .64 * up + .65 * camera + .40 * right
    strength = .62 + .44 * np.maximum(0, normals @ light)
    rgb = np.clip((np.maximum(0, colors) / 255) ** .72 * 255 * strength[:, None] + 7, 0, 255)
    canvas = np.full((size[1], size[0], 3), [224, 231, 237], dtype=np.uint8)
    depth = np.full(canvas.shape[:2], -np.inf)
    rgb = rgb.astype(np.uint8)
    area = np.abs(geometric @ camera)
    mins = np.maximum(0, np.ceil(pixels.min(1)-.5).astype(int))
    maxs = np.minimum(np.array(size)-1, np.floor(pixels.max(1)-.5).astype(int))
    valid = np.flatnonzero((area > 1e-8) & (mins <= maxs).all(1))
    for i in valid:
        x0, y0 = mins[i]
        x1, y1 = maxs[i]+1
        a, b, c = pixels[i]
        ux, uy = b-a
        vx, vy = c-a
        det = ux*vy-uy*vx
        xs = np.arange(x0, x1)[None, :]+.5-a[0]
        ys = np.arange(y0, y1)[:, None]+.5-a[1]
        u, v = (vy*xs-vx*ys)/det, (ux*ys-uy*xs)/det
        j, k, m = projected[i, :, 2]
        face_depth = j + u*(k-j) + v*(m-j)
        tile = depth[y0:y1, x0:x1]
        paint = (u >= -1e-8) & (v >= -1e-8) & (u+v <= 1+1e-8) & (face_depth > tile)
        tile[paint] = face_depth[paint]
        canvas[y0:y1, x0:x1][paint] = rgb[i]
    return Image.fromarray(canvas)


def make_preview(inputs, output):
    title_font = ImageFont.truetype('arial.ttf', 29)
    label_font = ImageFont.truetype('arial.ttf', 16)
    geometries = [(label, obj_geometry(path) if path.suffix == '.obj' else native_geometry(path))
                  for label, path in inputs]
    frame = np.concatenate([g[0].reshape(-1, 3) for _, g in geometries])
    width = 960 if len(inputs) > 1 else 1360
    height = 245
    sheet = Image.new('RGB', (width * len(inputs), 62 + len(VIEWS) * (height + 27)), (19, 32, 43))
    draw = ImageDraw.Draw(sheet)
    for j, (label, geometry) in enumerate(geometries):
        draw.text((j * width + 24, 14), f'955A  /  {label}', fill='white', font=title_font)
        for i, (name, direction) in enumerate(VIEWS):
            y = 62 + i * (height + 27)
            draw.text((j * width + 24, y), name, fill=(226, 235, 245), font=label_font)
            sheet.paste(view(geometry, direction, (width, height), frame), (j * width, y + 24))
    sheet.save(output)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('output', type=Path)
    ap.add_argument('models', nargs='+', type=Path)
    args = ap.parse_args()
    make_preview([(p.stem.replace('955A_', '').replace('_68.81x', ' | 68.81x'), p)
                  for p in args.models], args.output)
