from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import review_v3 as R
from review_v2 import angle

D = Path(__file__).resolve().parent
OUT = D.parents[1] / 'OUTPUT'
V1 = OUT / 'Grozovoi_V1_Baseline.na'
V3_MODEL = OUT / 'Grozovoi_V3.na'
V4_MODEL = OUT / 'Grozovoi_V4.na'
V4_IMAGE = D / 'v4_review.png'


def main():
    stock = np.load(R.PREFABS)
    freeform = R.evaluated(R.MESH)
    scenes = [
        R.B.preview.source_mesh()[1:],
        R.scene(V1, {}, stock),
        R.scene(V3_MODEL, freeform, stock),
        R.scene(V4_MODEL, {}, stock),
    ]
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 18)

    def row(title, eye, center, span, scale):
        u, w, depth = angle(eye)
        center = np.array(center)
        bounds = (center @ u - span[0], center @ u + span[0],
                  center @ w - span[1], center @ w + span[1])
        images = [R.B.preview.raster(triangles, colors, u, w, bounds, scale, depth)[0]
                  for triangles, colors in scenes]
        labels = ('OBJ x15', 'V1', 'V3', 'V4')
        output = Image.new('RGB', (images[0].width * len(images) + 8 * (len(images) - 1),
                                   images[0].height + 31), (23, 30, 41))
        draw = ImageDraw.Draw(output)
        for index, (label, image) in enumerate(zip(labels, images)):
            x = index * (image.width + 8)
            draw.text((x + 6, 4), f'{title} / {label}', font=font, fill='white')
            output.paste(image, (x, 31))
        return output

    rows = [
        row('Hull overview', [1, .22, .04], [0, .2, 0], [70, 10], 15),
        row('Aft hull and stern', [1, -.42, -.85], [0, 1, -62.5], [10, 4], 42),
        row('Shafts and supports', [1, -.35, -.36], [3.7, -2.1, -48], [7, 3], 96),
        row('Bow hull and anchor', [1, .4, .55], [0, 3, 61], [11, 4.9], 39),
        row('Anchor from above', [1, .52, .36], [1.55, 4.25, 61.25], [2.4, 1.8], 145),
        row('Anchor from below', [1, -.40, -.35], [1.55, 4.25, 61.25], [2.4, 1.8], 145),
        row('Screen and blue hull sections', [1, .5, .15], [5, 4, 20], [7, 2.1], 57),
    ]
    result = Image.new('RGB', (max(image.width for image in rows),
                               sum(image.height + 9 for image in rows)), (23, 30, 41))
    y = 0
    for image in rows:
        result.paste(image, ((result.width - image.width) // 2, y))
        y += image.height + 9
    result.save(V4_IMAGE)
    print(V4_IMAGE)


if __name__ == '__main__':
    main()
