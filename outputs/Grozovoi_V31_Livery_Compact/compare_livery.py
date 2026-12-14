"""Compare the saved native surfaces with the same orthographic cameras."""

import argparse
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from compact_livery import bytes_sha, mesh

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "work/livery_study_20261129"))
import compare as raster


CAMERAS = (
    ("Side +X", (1, 0, 0)),
    ("Side -X", (-1, 0, 0)),
    ("Top", (0, 1, 0)),
    ("Bow quarter", (.85, .27, .40)),
    ("Stern quarter", (-.80, .37, -.49)),
)
BACKGROUND = (225, 232, 238)


def unit(vector):
    v = np.asarray(vector, dtype=float)
    return v / np.linalg.norm(v)


def camera_matrix(direction):
    depth = unit(direction)
    reference = (1, 0, 0) if direction == (0, 1, 0) else (0, 1, 0)
    horizontal = unit(np.cross(depth, reference))
    if horizontal[2] < 0:
        horizontal = -horizontal
    vertical = unit(np.cross(horizontal, depth))
    if vertical @ reference < 0:
        vertical = -vertical
    return np.column_stack((depth, vertical, horizontal))


def read(path):
    ship = ET.parse(path).getroot().find("ship")
    parts = [(p, *mesh(p)) for p in ship.findall("part") if p.get("id") in ("0", "701")]
    palette = []
    for p, _, _ in parts:
        h = p.find("color").attrib["hex"][:6]
        palette.append(tuple(int(h[k:k + 2], 16) for k in (0, 2, 4)))
    return parts, np.asarray(palette + [BACKGROUND], dtype=np.uint8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raster.SCALE = 12
    before, before_palette = read(args.source)
    after, after_palette = read(args.candidate)
    font_path = "C:/Windows/Fonts/segoeui.ttf"
    title = ImageFont.truetype(font_path, 27)
    font = ImageFont.truetype(font_path, 18)
    row_width = 1050
    rows = []
    checks = {}
    for name, direction in CAMERAS:
        transform = camera_matrix(direction)
        first = [(p, v @ transform, f) for p, v, f in before]
        second = [(p, v @ transform, f) for p, v, f in after]
        points = np.concatenate([v for _, v, _ in first])
        z_bounds, h_bounds = (
            (int(np.floor(points[:, axis].min())) - 1, int(np.ceil(points[:, axis].max())) + 1)
            for axis in (2, 1)
        )
        a = raster.first_faces(first, 1, 0, 1, z_bounds, h_bounds)
        b = raster.first_faces(second, 1, 0, 1, z_bounds, h_bounds)
        ai, bi = before_palette[a], after_palette[b]
        silhouette = int(np.count_nonzero((a >= 0) != (b >= 0)))
        visible = (a >= 0) | (b >= 0)
        changed = int(np.count_nonzero(np.any(ai != bi, axis=2) & visible))
        checks[name] = dict(visible_pixels=int(np.count_nonzero(visible)), silhouette_changed_pixels=silhouette,
                            color_changed_pixels=changed)
        assert silhouette <= 2 and changed <= max(10, int(visible.sum()) // 2000), (name, checks[name])
        img = [Image.fromarray(k) for k in (ai, bi)]
        rows.append((name, [k.resize((row_width, round(k.height * row_width / k.width)),
                                    Image.Resampling.LANCZOS) for k in img]))
    canvas = Image.new("RGB", (2 * row_width + 54, 105 + sum(46 + imgs[0].height for _, imgs in rows)), "white")
    draw = ImageDraw.Draw(canvas)
    draw.text((22, 13), "Grozovoi livery compaction", fill="#1d2a38", font=title)
    draw.text((22, 49), "Stored RGB on native 0 / 701 geometry", fill="#45576c", font=font)
    for x, caption in ((22, "Original"), (row_width + 32, "Reduced")):
        draw.text((x, 76), caption, fill="#1d2a38", font=font)
    y = 105
    for name, imgs in rows:
        draw.text((22, y + 1), name, fill="#45576c", font=font)
        for x, img in zip((22, row_width + 32), imgs):
            canvas.paste(img, (x, y + 27))
        y += imgs[0].height + 46
    canvas.save(args.output)
    result = dict(source_sha256=bytes_sha(args.source), candidate_sha256=bytes_sha(args.candidate),
                  resolution_pixels_per_m=raster.SCALE, cameras=checks)
    args.output.with_suffix(".json").write_text(json.dumps(result, indent=2) + "\n", "utf-8")
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
