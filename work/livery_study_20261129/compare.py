"""Read the three reference saves and plot first-visible 0/701 colors."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont


SHIPS = ("HMS Sheffield", "USS Iowa BB-61", "HMAS Perth")
VIEWS = (
    ("Side +X", 1, 0, 1, (-12, 44)),
    ("Side -X", 1, 0, -1, (-12, 44)),
    ("Top +Y", 0, 1, 1, (-18, 18)),
)
BACKGROUND = (239, 241, 244)
SCALE = 4


def first_faces(parts, vertical, depth, sign, z_bounds, v_bounds):
    """Return the index of the nearest rendered part for each pixel center."""
    z_low, z_high = z_bounds
    v_low, v_high = v_bounds
    width, height = (z_high - z_low) * SCALE, (v_high - v_low) * SCALE
    nearest = np.full((height, width), -np.inf)
    owner = np.full((height, width), -1, dtype=np.int32)
    for index, (_, vertices, faces) in enumerate(parts):
        projected = np.column_stack(
            ((vertices[:, 2] - z_low) * SCALE,
             (v_high - vertices[:, vertical]) * SCALE,
             vertices[:, depth] * sign)
        )
        for tri in projected[faces]:
            x, y, d = tri.T
            x0, x1 = max(0, int(np.floor(x.min()))), min(width, int(np.ceil(x.max())))
            y0, y1 = max(0, int(np.floor(y.min()))), min(height, int(np.ceil(y.max())))
            if x0 >= x1 or y0 >= y1:
                continue
            denom = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
            if abs(denom) < 1e-10:
                continue
            px = np.arange(x0, x1)[None, :] + 0.5 - x[2]
            py = np.arange(y0, y1)[:, None] + 0.5 - y[2]
            a = ((y[1] - y[2]) * px + (x[2] - x[1]) * py) / denom
            b = ((y[2] - y[0]) * px + (x[0] - x[2]) * py) / denom
            c = 1 - a - b
            face_depth = a * d[0] + b * d[1] + c * d[2]
            depth_patch = nearest[y0:y1, x0:x1]
            visible = (a >= -1e-8) & (b >= -1e-8) & (c >= -1e-8) & (face_depth > depth_patch)
            depth_patch[visible] = face_depth[visible]
            owner[y0:y1, x0:x1][visible] = index
    return owner


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("saves", type=Path)
    parser.add_argument("geometry_scripts", type=Path)
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.geometry_scripts))
    from native_geometry import mesh

    canvas = Image.new("RGB", (1280, 2200), "white")
    draw = ImageDraw.Draw(canvas)
    font_path = Path("C:/Windows/Fonts/segoeui.ttf")
    title, subtitle, label = (ImageFont.truetype(str(font_path), size) for size in (30, 19, 15))
    draw.text((30, 18), "NavalArt reference liveries", fill="#19273a", font=title)
    draw.text((30, 62), "Nearest visible 0 / 701 faces · stored RGB only · common scale · +Z to the right",
              fill="#44556c", font=subtitle)
    y = 105
    for name in SHIPS:
        content = (args.saves / f"{name}.na").read_bytes()
        elements = ET.fromstring(content).findall("ship/part")
        parts = [(p, *mesh(p)) for p in elements if p.get("id") in {"0", "701"}]
        covers = np.concatenate([v for _, v, _ in parts])
        z_bounds = tuple(int(k) for k in (np.floor(covers[:, 2].min()) - 2, np.ceil(covers[:, 2].max()) + 2))
        palette = [p.find("color").get("hex")[:6] for p, _, _ in parts]
        fills = np.array([(int(h[:2], 16), int(h[2:4], 16), int(h[4:], 16)) for h in palette] + [BACKGROUND],
                         dtype=np.uint8)
        print(name, sha256(content).hexdigest(), len(elements), len(parts), z_bounds)
        draw.text((30, y), name, fill="#19273a", font=title)
        y += 42
        for view, vertical, depth, sign, v_bounds in VIEWS:
            owner = first_faces(parts, vertical, depth, sign, z_bounds, v_bounds)
            draw.text((30, y + 5), view, fill="#44556c", font=label)
            im = Image.fromarray(fills[owner])
            canvas.paste(im, (130 + (1100 - im.width) // 2, y))
            y += im.height + 6
            visible = owner[owner >= 0]
            counts = Counter()
            for i, n in enumerate(np.bincount(visible)):
                if n:
                    counts[palette[i]] += int(n)
            print(view, [(h, round(100 * n / len(visible), 1)) for h, n in counts.most_common(12)])
            if vertical == 1:
                for z in (-60, -30, 0, 30, 60):
                    column = owner[:, (z - z_bounds[0]) * SCALE]
                    runs = []
                    for j, i in enumerate(column):
                        if i < 0:
                            continue
                        h = palette[i]
                        if runs and runs[-1][0] == h and runs[-1][2] == j - 1:
                            runs[-1][2] = j
                        else:
                            runs.append([h, j, j])
                    print(z, [(h, v_bounds[1] - (a + 0.5) / SCALE,
                               v_bounds[1] - (b + 0.5) / SCALE) for h, a, b in runs])
        y += 17
    canvas.crop((0, 0, canvas.width, y)).save(args.image)


if __name__ == "__main__":
    main()
