from pathlib import Path
import math
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D / 'deps'))
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def raster(tris, colors, eye, center, half, pixels):
    eye = np.asarray(eye, float)
    eye /= np.linalg.norm(eye)
    right = np.cross([0., 1., 0.], eye) if abs(eye[1]) < .999 else np.array([0.,0.,-1.])
    right /= np.linalg.norm(right)
    up = np.cross(eye, right)
    points = tris - center
    u = (points @ right + half[0]) * pixels
    v = (half[1] - points @ up) * pixels
    depths = points @ eye
    w, h = (int(2*a*pixels) for a in half)
    depth = np.full((h, w), -np.inf)
    canvas = np.full((h, w, 3), [24, 32, 43], dtype=np.uint8)
    normals = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    normals /= np.maximum(1e-12, np.linalg.norm(normals, axis=1)[:, None])
    lights = np.abs(normals @ ((eye + up*.72 - right*.25) / math.sqrt(1+.72**2+.25**2)))
    shades = np.clip(colors * (.56 + .48*lights[:, None]), 0, 255).astype(np.uint8)
    for xs, ys, ds, col in zip(u, v, depths, shades):
        x0, x1 = max(0, math.floor(min(xs))), min(w, math.ceil(max(xs)))
        y0, y1 = max(0, math.floor(min(ys))), min(h, math.ceil(max(ys)))
        if x1 <= x0 or y1 <= y0:
            continue
        den = (xs[1]-xs[0])*(ys[2]-ys[0]) - (xs[2]-xs[0])*(ys[1]-ys[0])
        if abs(den) < 1e-9:
            continue
        xx, yy = np.meshgrid(np.arange(x0, x1) + .5 - xs[0], np.arange(y0, y1) + .5 - ys[0])
        b = (xx*(ys[2]-ys[0])-yy*(xs[2]-xs[0]))/den
        c = (yy*(xs[1]-xs[0])-xx*(ys[1]-ys[0]))/den
        z = ds[0] + b*(ds[1]-ds[0]) + c*(ds[2]-ds[0])
        region = depth[y0:y1, x0:x1]
        mask = (b >= -1e-8) & (c >= -1e-8) & (b+c <= 1+1e-8) & (z > region)
        canvas[y0:y1, x0:x1][mask] = col
        region[mask] = z[mask]
    return Image.fromarray(canvas), depth


VIEWS = [
    ('Side profile', [1,0,0], [0,2,2], [109,11], 5),
    ('Deck and sheer', [0,1,0], [0,0,2], [109,15], 5),
    ('Bow quarter', [1,.46,.76], [0,2,72], [38,15], 7),
    ('Stern quarter', [1,.54,-.87], [0,0,-73], [34,16], 8),
]


def montage(scenes, path):
    rows = []
    stats = {}
    font_path = Path('C:/Windows/Fonts/arial.ttf')
    font = ImageFont.truetype(str(font_path), 17) if font_path.exists() else ImageFont.load_default()
    for name, eye, center, half, px in VIEWS:
        items = [(label, *raster(tris, colors, eye, center, half, px)) for label, tris, colors in scenes]
        if len(items) == 2:
            a, b = [np.isfinite(item[2]) for item in items]
            stats[name] = float((a & b).sum()/(a | b).sum())
        w, h = items[0][1].size
        side_by_side = w <= 650
        width = (w+8)*len(items)-8 if side_by_side else w
        height = h+26 if side_by_side else (h+26)*len(items)
        row = Image.new('RGB', (width, height), (24,32,43))
        draw = ImageDraw.Draw(row)
        for i, (label, img, _) in enumerate(items):
            x, y = ((w+8)*i, 0) if side_by_side else (0, (h+26)*i)
            draw.text((x+8,y+3), f'{name} / {label}', fill='white', font=font)
            row.paste(img, (x,y+26))
        rows.append(row)
    image = Image.new('RGB', (max(im.width for im in rows), sum(im.height+8 for im in rows)), (24,32,43))
    y = 0
    for im in rows:
        image.paste(im, ((image.width-im.width)//2, y))
        y += im.height+8
    image.save(path)
    return stats


if __name__ == '__main__':
    from survey import load_obj
    v, f = load_obj(D / 'source/gw96hull.obj')
    tris = np.asarray(v)[[(s[0], s[i], s[i+1]) for s in f for i in range(1,len(s)-1)]]
    colors = np.tile([123,153,167], (len(tris),1))
    montage([('OBJ',tris,colors)], D/'source.png')
