import csv
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from check_inputs import STAGE, ng

WIDTH, HEIGHT = 1680, 1180
UPPER_IDS = {270043, 270045, 270047}
LOWER_IDS = {11911, 11912, 11913, 11914, 11921}
INK = "#172638"
MUTED = "#536779"
LINE = "#d9e2e9"
GRID = "#e5ecf2"
TEAL = "#087f83"
ORANGE = "#a55c11"
RED = "#b33f42"
WHITE = "#ffffff"
FONTS = "C:/Windows/Fonts"


def font(size, bold=False):
    return ImageFont.truetype(f"{FONTS}/msyh{'bd' if bold else ''}.ttc", size)


def text(draw, at, label, size=20, color=INK, bold=False, anchor="la"):
    draw.text(at, label, font=font(size, bold), fill=color, anchor=anchor)


def normalize(vector):
    return vector / np.linalg.norm(vector)


def clip(poly, axis, boundary, direction):
    result = []
    for a, b in zip(poly, np.roll(poly, -1, axis=0)):
        inside_a = direction * (a[axis] - boundary) >= 0
        inside_b = direction * (b[axis] - boundary) >= 0
        if inside_a:
            result.append(a)
        if inside_a != inside_b:
            along = (boundary - a[axis]) / (b[axis] - a[axis])
            result.append(a + along * (b - a))
    return np.asarray(result)


def solids():
    for p in ET.parse(STAGE / "upper_contact_working.na").findall("./ship/part"):
        if p.get("id") not in ("0", "701"):
            continue
        z = float(p.find("position").get("z"))
        if not 20 < z < 145:
            continue
        v, f = ng.mesh(p)
        if v[:, 2].max() < 36.5 or v[:, 1].min() > 10.5:
            continue
        color = bytes.fromhex(p.find("color").get("hex")[:6])
        yield int(p.get("instanceId")), v[f], np.asarray(list(color), dtype=float)


def zone_marker(draw, point, label, color, offset):
    x, y = point
    u, v = x + offset[0], y + offset[1]
    draw.line([(x, y), (u, v)], fill=WHITE, width=5)
    draw.line([(x, y), (u, v)], fill=color, width=2)
    draw.ellipse((u - 16, v - 16, u + 16, v + 16), fill=color, outline=WHITE, width=2)
    text(draw, (u, v), label, 17, WHITE, True, "mm")


def draw_ship(draw, lower):
    look = normalize(np.array([1.0, 0.215, 0.10]))
    right = normalize(np.array([-look[2], 0.0, look[0]]))
    up = np.cross(right, look)
    origin = np.array([8.5, 1.0, 89.9])
    scale = 13.45

    def project(p):
        p = np.asarray(p) - origin
        return tuple(np.array([835, 423]) + scale * np.array([p @ right, -p @ up]))

    for z in (40, 60, 80, 100, 120, 140):
        x, _ = project([0, 0, z])
        draw.line([(x, 249), (x, 593)], fill=GRID, width=1)
        text(draw, (x, 601), f"{z} m", 16, MUTED, anchor="ma")
    draw.line([(84, 592), (1596, 592)], fill=LINE, width=1)

    light = normalize(np.array([0.9, 0.7, 0.5]))
    visible = []
    for iid, triangles, base in solids():
        chosen = iid in UPPER_IDS
        base = np.array([37, 151, 153]) if chosen else 0.62 * base + np.array([155, 175, 192]) * 0.38
        for face in triangles:
            vn = np.cross(face[1] - face[0], face[2] - face[0])
            if vn @ look <= 1e-10:
                continue
            poly = face
            for axis, boundary, direction in ((2, 36.5, 1), (1, 10.5, -1)):
                poly = clip(poly, axis, boundary, direction)
                if not len(poly):
                    break
            if not len(poly):
                continue
            shade = 0.75 + 0.30 * max(0, normalize(vn) @ light)
            rgb = tuple(np.minimum(base * shade, 255).astype(int))
            visible.append((float(poly.mean(axis=0) @ look), [project(p) for p in poly], rgb))
    for _, poly, rgb in sorted(visible):
        draw.polygon(poly, fill=rgb)

    ridge = [(10.677595549, 5.4795, 82.110),
             (10.6395, 5.4795, 82.464),
             (10.128198011, 5.4795, 86.364)]
    lower_points = [project((float(r["x_m"]), float(r["y_m"]), float(r["z_m"]))) for r in lower]
    draw.line([project(p) for p in ridge], fill="#fff5d9", width=6, joint="curve")
    draw.line([project(p) for p in ridge], fill="#de922d", width=3, joint="curve")
    draw.line(lower_points, fill=WHITE, width=6, joint="curve")
    draw.line(lower_points, fill="#db5755", width=3, joint="curve")
    zone_marker(draw, project(ridge[1]), "A", ORANGE, (-35, -64))
    zone_marker(draw, project([8.295465, 3.0775, 94.730]), "B", RED, (+32, +70))


def draw_chart(draw, left, right, specs):
    marker, title, subtitle, color, x_range, y_range, x_ticks, y_ticks, data, guide, point, footnote = specs
    top, bottom = 673, 1114
    draw.rounded_rectangle((left, top, right, bottom), radius=18, fill=WHITE, outline=LINE, width=2)
    draw.rounded_rectangle((left + 22, top + 21, left + 51, top + 50), radius=8, fill=color)
    text(draw, (left + 36, top + 35), marker, 16, WHITE, True, "mm")
    text(draw, (left + 65, top + 20), title, 25, bold=True)
    text(draw, (left + 24, top + 66), subtitle, 19, MUTED)
    gx0, gx1, gy0, gy1 = left + 64, right - 34, top + 135, bottom - 89

    def pos(z, y):
        xratio = (z - x_range[0]) / (x_range[1] - x_range[0])
        yratio = (y - y_range[0]) / (y_range[1] - y_range[0])
        return gx0 + xratio * (gx1 - gx0), gy1 - yratio * (gy1 - gy0)

    text(draw, (gx0, gy0 - 26), "偏差（mm）", 16, MUTED)
    for y in y_ticks:
        _, yy = pos(x_range[0], y)
        draw.line([(gx0, yy), (gx1, yy)], fill=GRID, width=1)
        text(draw, (gx0 - 12, yy), f"{y:g}", 16, MUTED, anchor="rm")
    for z, label in x_ticks:
        xx, _ = pos(z, y_range[0])
        draw.line([(xx, gy0), (xx, gy1)], fill=GRID, width=1)
        text(draw, (xx, gy1 + 10), label, 16, MUTED, anchor="ma")
    _, yy = pos(x_range[0], guide)
    for xx in range(gx0, gx1, 12):
        draw.line([(xx, yy), (min(xx + 6, gx1), yy)], fill="#7b8d9c", width=2)
    draw.line([pos(z, y) for z, y in data], fill=color, width=4, joint="curve")
    px, py = pos(point[0], point[1])
    draw.ellipse((px - 6, py - 6, px + 6, py + 6), fill=color, outline=WHITE, width=2)
    if marker == "A":
        text(draw, (px + 13, py - 12), point[2], 17, color, True, "lb")
    else:
        text(draw, (px - 13, py - 12), point[2], 17, color, True, "rb")
    text(draw, (left + 24, bottom - 40), footnote, 17, MUTED)


def main():
    with (STAGE / "frozen_lower_contacts.csv").open(encoding="utf-8-sig", newline="") as stream:
        lower = sorted((row for row in csv.DictReader(stream)
                        if int(row["part"]) in LOWER_IDS and row["side"] == "1"),
                       key=lambda row: float(row["z_m"]))
    image = Image.new("RGB", (WIDTH, HEIGHT), "#f1f5f8")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, WIDTH, 145), fill="#112236")
    text(draw, (46, 24), "施里芬 V33  艏部工作预览", 42, WHITE, True)
    text(draw, (49, 90), "V31 工作副本回读 · 右舷 · Z=36.5 m 至舰艏", 22, "#c7d7e6")

    draw.rounded_rectangle((46, 168, 1634, 646), radius=18, fill="#f9fbfc", outline=LINE, width=2)
    text(draw, (70, 188), "艏部接边", 26, bold=True)
    for x, label, color in [(227, "已修上方三件", TEAL), (416, "OBJ 上缘转折", ORANGE), (616, "冻结下缘", RED)]:
        draw.rounded_rectangle((x, 198, x + 24, 210), radius=3, fill=color)
        text(draw, (x + 33, 190), label, 19, MUTED)
    text(draw, (1607, 193), "舰艏 →", 20, INK, True, "ra")
    draw_ship(draw, lower)

    draw_chart(draw, 46, 822, (
        "A", "上缘转折", "OBJ 棱线到两指定站连线的最短距离", ORANGE,
        (82.110, 86.364), (0, 10), [(82.110, "82.110"), (83.5, "83.500"), (85, "85.000"), (86.364, "86.364")],
        (0, 2, 4, 6, 8, 10), [(82.110, 0), (82.464, 7.560216), (86.364, 0)],
        0.5, (82.464, 7.560216, "Z=82.464 m · 7.560 mm"), "虚线为第 4.5 节棱线公差 0.5 mm",
    ))
    draw_chart(draw, 846, 1634, (
        "B", "冻结件下缘接缝", "冻结接边到 OBJ 表面的最短三维距离", RED,
        (87.060, 97.800), (0, 10), [(87.060, "87.060"), (90.130, "90.130"), (94.730, "94.730"), (97.800, "97.800")],
        (0, 2, 4, 6, 8, 10), [(float(r["z_m"]), float(r["obj_distance_mm"])) for r in lower],
        3, (94.730, 8.452331, "#11914 · 8.452 mm"), "虚线为接缝 1 mm 与贴模 2 mm 的合计上限",
    ))
    text(draw, (48, 1137), "预览含 V31 艏板与上方三件接边修正。几何来自工作副本和指定 OBJ。", 19, MUTED)
    image.save(STAGE / "V33_艏部工作预览.png")


if __name__ == "__main__":
    main()
