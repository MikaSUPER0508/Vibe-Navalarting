import json
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw

from assemble_stage import points_on
from check_inputs import STAGE, load_reference, ng
from fit_sections import LOWER_LIP, TOP_LIP, ray_x_batch, source_surfaces
from render_work_preview import GRID, INK, LINE, MUTED, ORANGE, TEAL, WHITE, text


def plot(output, title, subtitle, x, obj, native, axes, z_caption, dot=None):
    image = Image.new("RGB", (1180, 690), "#f1f5f8")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 1180, 135), fill="#112236")
    text(draw, (40, 22), title, 40, WHITE, True)
    text(draw, (42, 84), subtitle, 20, "#c7d7e6")
    draw.rounded_rectangle((39, 161, 1140, 644), radius=16, fill=WHITE, outline=LINE, width=2)
    start_x, end_x = x.min(), x.max()
    lower, upper = min(native.min(), obj.min()), max(native.max(), obj.max())
    pad = max(0.002, (upper-lower)*0.10)
    lower, upper = lower-pad, upper+pad
    gx0, gx1, gy0, gy1 = 145, 1085, 256, 555

    def pos(a, b):
        return gx0 + (a-start_x)/(end_x-start_x)*(gx1-gx0), gy1 - (b-lower)/(upper-lower)*(gy1-gy0)

    for a in np.linspace(start_x, end_x, 7):
        xx, _ = pos(a, lower)
        draw.line((xx, gy0, xx, gy1), fill=GRID, width=1)
        text(draw, (xx, gy1 + 9), f"{a:.3f}", 17, MUTED, anchor="ma")
    for b in np.linspace(lower, upper, 6):
        _, yy = pos(start_x, b)
        draw.line((gx0, yy, gx1, yy), fill=GRID, width=1)
        text(draw, (gx0 - 10, yy), f"{b:.3f}", 17, MUTED, anchor="rm")
    draw.line([pos(a,b) for a,b in zip(x,obj)], fill=ORANGE, width=7)
    draw.line([pos(a,b) for a,b in zip(x,native)], fill=TEAL, width=3)
    if dot is not None:
        xx, yy = pos(dot, np.interp(dot, x, native))
        draw.ellipse((xx-5, yy-5, xx+5, yy+5), fill=TEAL, outline=WHITE, width=2)
        text(draw, (xx+20, yy-19), "OBJ 原始转折", 18, INK, True)
    text(draw, (gx0, 224), axes[1], 18, MUTED)
    text(draw, (1085, 598), axes[0], 18, MUTED, anchor="ra")
    for i, (color, label) in enumerate([(ORANGE, "指定 OBJ"), (TEAL, "V33 存档回读")]):
        xx = 756+i*158
        draw.line((xx, 204, xx+19, 204), fill=color, width=4)
        text(draw, (xx+28, 192), label, 18, MUTED)
    text(draw, (41, 657), z_caption, 17, MUTED)
    image.save(STAGE / output)


def main():
    region = json.loads((STAGE / "assembly_layout.json").read_text(encoding="utf-8"))
    ids = set(region["soft"])
    parts = [p for p in ET.parse(STAGE / "assembled_stage_working.na").findall("./ship/part")
             if int(p.get("instanceId")) in ids]
    source = source_surfaces(load_reference())[1]
    raw = points_on(parts, 1, TOP_LIP, 2)
    z = np.sort(np.r_[np.linspace(82.110, 86.364, 401), 82.464])
    obj = ray_x_batch(source, np.c_[np.full(len(z), TOP_LIP), z])
    rim = np.interp(z, raw[:, 2], raw[:, 0])
    plot("棱线保留.png", "上缘棱线 · 原始转折", "右舷 X–Z 投影  /  Y=5.4795 m",
         z, obj, rim, ["纵向 Z（m）", "右舷半宽 X（m）"],
         "Z=82.464 m 位于两条 OBJ 直线的交点，V33 沿原转折接合。", 82.464)

    z0 = 77.87
    y = np.linspace(LOWER_LIP + 1e-6, TOP_LIP, 500)
    yz = np.c_[y, np.full(len(y), z0)]
    surface = []
    for p in parts:
        v, f = ng.mesh(p)
        if v[:, 2].min() <= z0 + 1e-8 and v[:, 2].max() >= z0 - 1e-8:
            surface.extend(v[f[[4, 5]]])
    native = ray_x_batch(np.array(surface), yz)
    obj = ray_x_batch(source, yz)
    assert np.isfinite(native).all() and np.isfinite(obj).all()
    plot("曲面顺滑.png", "棱线下方 · 舷侧截面", "右舷 X–Y 投影  /  Z=77.870 m",
         y, obj, native, ["标高 Y（m）", "右舷半宽 X（m）"],
         f"该截面的最大横向偏差 {(abs(obj-native).max()*1000):.3f} mm，整段软面最大夹角 4.088°。")


if __name__ == "__main__":
    main()
