from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'work' / 'grozovoi_v1'))

import review_v3 as R
from review_v2 import angle

D = Path(__file__).resolve().parent
V4 = D / 'Grozovoi_V4.na'
V5 = D / 'Grozovoi_V5.na'
COMPARISON = D / 'Grozovoi_V5_Comparison.png'
ANCHOR_CHECK = D / 'Grozovoi_V5_Anchor_Check.png'


def scenes():
    stock = np.load(R.PREFABS)
    v4 = R.scene(V4, {}, stock)
    v5 = R.scene(V5, {}, stock)
    _, source_triangles, source_colors = R.B.preview.source_mesh()
    return [('OBJ x15', source_triangles, source_colors),
            ('V4', *v4),
            ('V5', *v5)]


def render_row(title, eye, center, span, scale, inputs, font):
    u, w, depth = angle(eye)
    center = np.asarray(center, dtype=float)
    bounds = (center @ u - span[0], center @ u + span[0],
              center @ w - span[1], center @ w + span[1])
    images = [R.B.preview.raster(triangles, colors, u, w, bounds, scale, depth)[0]
              for _, triangles, colors in inputs]
    gap = 8
    output = Image.new('RGB',
                       (sum(image.width for image in images) + gap * (len(images) - 1),
                        images[0].height + 31),
                       (23, 30, 41))
    draw = ImageDraw.Draw(output)
    for index, ((label, _, _), image) in enumerate(zip(inputs, images)):
        x = sum(item.width + gap for item in images[:index])
        draw.text((x + 6, 4), f'{title} / {label}', font=font, fill='white')
        output.paste(image, (x, 31))
    return output


def assemble(rows, path):
    image = Image.new('RGB',
                      (max(row.width for row in rows),
                       sum(row.height + 9 for row in rows)),
                      (23, 30, 41))
    y = 0
    for row in rows:
        image.paste(row, ((image.width - row.width) // 2, y))
        y += row.height + 9
    image.save(path)


def main():
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 18)
    inputs = scenes()
    hull_rows = [
        render_row('Hull overview', [1, .22, .04], [0, .2, 0], [70, 10], 15,
                   inputs, font),
        render_row('Aft hull and stern', [1, -.42, -.85], [0, 1, -61.5], [10, 4], 42,
                   inputs, font),
        render_row('Stern end profile', [1, .08, -.02], [0, .2, -65], [6, 4.6], 66,
                   inputs, font),
        render_row('Bow and anchor', [1, .4, .55], [0, 3, 61], [11, 4.9], 39,
                   inputs, font),
    ]
    assemble(hull_rows, COMPARISON)

    anchor_rows = [
        render_row('Anchor above', [1, .52, .36], [1.55, 4.25, 61.25], [2.4, 1.8], 145,
                   inputs, font),
        render_row('Anchor side', [1, .12, .02], [1.55, 4.25, 61.25], [2.4, 1.8], 145,
                   inputs, font),
        render_row('Anchor below', [1, -.40, -.35], [1.55, 4.25, 61.25], [2.4, 1.8], 145,
                   inputs, font),
    ]
    assemble(anchor_rows, ANCHOR_CHECK)
    print(COMPARISON)
    print(ANCHOR_CHECK)


if __name__ == '__main__':
    main()
