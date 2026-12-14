from PIL import Image, ImageDraw
import numpy as np

from build import HERE, PREVIOUS, ROWS, ENDS
from render_comparison import LOOK, RIGHT, UP, clip, geometry, normalize, text


def detail(draw, path, y0, panels, transition, upper=()):
    center = np.array([8.7, 5.05, 93.85])
    light = normalize(np.array([.95, .6, .35]))
    solids, outlines = [], []

    def project(point):
        delta = point - center
        return 750 + (delta @ RIGHT) * 47, y0 - (delta @ UP) * 47

    for iid, vertices, faces, rgb in geometry(path):
        marked = list(rgb) == [255, 0, 0]
        shade = rgb * .4 + np.array([144, 168, 180]) * .6
        if iid in panels:
            shade = np.array([89, 151, 174])
        if iid in upper:
            shade = np.array([116, 155, 171])
        if iid in transition:
            shade = np.array([93, 166, 148])
        if marked:
            shade = np.array([193, 65, 62])
        for points in vertices[faces]:
            n = np.cross(points[1] - points[0], points[2] - points[0])
            if n @ LOOK <= 0:
                continue
            depth = float(points.mean(axis=0) @ LOOK)
            for axis, intercept, sign in ((2, 79.85, 1), (2, 108, -1), (1, 2.6, 1), (1, 7.99, -1)):
                points = clip(points, axis, intercept, sign)
                if not len(points):
                    break
            if len(points):
                tint = (.72 + .36 * max(0, normalize(n) @ light)) * shade
                solids.append((depth, [project(p) for p in points], tuple(tint.astype(int))))
        if iid in panels or iid in transition or iid in upper:
            outlines.append([project(p) for p in vertices[[1, 3, 7, 5, 1]]])
    for _, outline, tint in sorted(solids):
        draw.polygon(outline, fill=tint)
    for line in outlines:
        draw.line(line, fill="#30535e", width=2, joint="curve")


def main():
    img = Image.new("RGB", (1500, 700), "#eff3f6")
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, 1500, 100), fill="#1b2b3b")
    text(draw, (38, 17), "艏部下层长板与过渡", 40, "#ffffff", True)
    text(draw, (40, 68), "右舷同镜位 · NavalArt 存档回读", 20, "#c3d2db")
    transition = {273769, 273770}
    for path, title, panels, top in (
        (PREVIOUS, "上一版 · 下层 10 段", set(ROWS), 115),
        (HERE / "candidate.na", "本轮预览 · 下层 5 段", {ROWS[i] for i in ENDS[:-1]}, 390),
    ):
        draw.rounded_rectangle((22, top, 1478, top + 264), radius=12, fill="#f8fafb", outline="#d6e0e6")
        text(draw, (42, top + 9), title, 24, "#182b39", True)
        layer = Image.new("RGBA", img.size)
        detail(ImageDraw.Draw(layer), path, top + 146, panels, transition)
        region = (24, top + 44, 1476, top + 263)
        crop = layer.crop(region)
        img.paste(crop, region[:2], crop)
    text(draw, (42, 668), "蓝色为下层长板，绿色为图 2 的过渡板。", 19, "#435c6e")
    img.save(HERE / "艏部下层及过渡对照.png")


if __name__ == "__main__":
    main()
