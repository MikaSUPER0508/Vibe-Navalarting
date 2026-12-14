from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from edit import CANDIDATE, HERE
from inspect_inputs import INPUT, load, source
from delivery import faces, raster

FONT = "C:/Windows/Fonts/msyh.ttc"


def read(path):
    _, parts, _, geometry = load(path)
    return faces(list(parts), parts, geometry)


def contact_sheet(path, sources, views, size):
    w, h = size
    canvas = Image.new("RGB", (len(sources) * (w + 12) + 12, len(views) * (h + 31) + 48), "#111e2a")
    draw = ImageDraw.Draw(canvas)
    header = ImageFont.truetype(FONT, 19)
    label = ImageFont.truetype(FONT, 14)
    for c, (title, triangles, colors) in enumerate(sources):
        x = 12 + c*(w+12)
        draw.text((x+4, 10), title, fill="#e9f3fa", font=header)
        for r, (legend, center, forward, right, scale) in enumerate(views):
            y = 44 + r*(h+31)
            draw.text((x+4, y), legend, fill="#bdcddd", font=label)
            im = raster(triangles, colors, np.asarray(center), forward, right, (w*2, h*2), scale*2)
            canvas.paste(im.resize(size, Image.Resampling.LANCZOS), (x, y+22))
    canvas.save(path)


def render(out=HERE):
    out.mkdir(parents=True, exist_ok=True)
    data = source()
    triangles = np.concatenate([data[name] for name in ("bow_1_0.0", "bow_1_1.0", "stern_25_0.0",
                                                       "stern_25_0.1", "stern_25_1.0")])
    reference = (triangles, np.tile([111, 120, 126], (len(triangles), 1)))
    rows = [
        ("艏部 · 右舷斜俯视", [0, 4.7, 133], [.74, .41, .54], [0, 0, -1], 16.2),
        ("艏柱与水下曲线", [0, .2, 134], [1, .035, .06], [0, 0, -1], 15.4),
        ("艉部 · 左舷斜俯视", [0, -1.1, -129.0], [-.72, .40, -.57], [0, 0, 1], 13.3),
        ("艉柱与勾边", [0, 2.1, -135.0], [.41, .31, -.84], [1, 0, 0], 26.),
    ]
    contact_sheet(out / "艏艉线型对照.png", [("源 OBJ ×15", *reference), ("V8 整合", *read(INPUT)),
                                            ("V10 成品回读", *read(CANDIDATE))], rows, (475, 315))
    c = read(CANDIDATE)
    contact_sheet(out / "艉部竖板对照.png", [("源 OBJ ×15", *reference), ("V10 成品回读", *c)], [
        ("艉柱、竖向板缝与中央锚口", [0., 3.5, -136.2], [.29, .37, -.89], [1, 0, 0], 79.)
    ], (510, 432))
    contact_sheet(out / "锚洞对照.png", [("源 OBJ ×15", *reference), ("V10 成品回读", *c)], [
        ("右舷艏锚穴", [3.0, 6.0, 134.05], [.94, .105, .22], [0, 0, -1], 78.),
        ("左舷艏锚穴", [-3.0, 6.0, 134.05], [-.94, .105, .22], [0, 0, 1], 78.),
        ("艏甲板双链口", [0., 8.5, 131.9], [.09, .955, -.26], [1, 0, 0], 49.),
        ("艉口与甲板链口", [0., 3.6, -136.5], [.11, .48, -.86], [1, 0, 0], 64.),
    ], (486, 305))
    contact_sheet(out / "整船侧视与俯视.png", [("V8 整合", *read(INPUT)), ("V10 成品回读", *c)], [
        ("右舷", [0, 0, 2.6], [1, 0, 0], [0, 0, -1], 2.3),
        ("俯视", [0, 0, 2.6], [0, 1, 0], [0, 0, -1], 2.3),
    ], (690, 143))


if __name__ == "__main__":
    render(Path(sys.argv[1]) if len(sys.argv)>1 else HERE)
