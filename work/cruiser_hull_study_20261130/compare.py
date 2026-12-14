"""Compare primary hull surfaces only, with a rigid translation after OBJ scaling."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from study import HERE, FILES, SAVES, components, read_obj, read_save

STATIONS = (-120, -112, -100, -85, -60, -35, 0, 30, 48, 60, 75, 90, 105, 115, 120)
SLICE_OFFSET = 0.00002
DECK_EXTRAS = (991, 992, 1023)
OBJ_SHELL_GROUPS = (
    "asc303_hawaii_1955_midfront_2_0",
    "asc303_hawaii_1955_midfront_2_3",
    "asc303_hawaii_1955_midback_294_0",
)


def section(triangles, axis, coordinate):
    """Return the 3D line segments cut from the actual triangle faces."""
    delta = triangles[:, :, axis] - coordinate
    crosses = (delta.min(axis=1) < 0) & (delta.max(axis=1) > 0)
    triangles = triangles[crosses]
    delta = delta[crosses]
    a, b = np.where((delta < 0) != (np.roll(delta, -1, axis=1) < 0))
    c = (b + 1) % 3
    p, q = triangles[a, b], triangles[a, c]
    t = delta[a, b] / (delta[a, b] - delta[a, c])
    return (p + (q - p) * t[:, None]).reshape(-1, 2, 3)


def intersections(segments, axis, coordinate):
    values = segments[:, :, axis] - coordinate
    yes = (values[:, 0] < 0) != (values[:, 1] < 0)
    values = values[yes]
    a, b = segments[yes].transpose(1, 0, 2)
    t = values[:, 0] / (values[:, 0] - values[:, 1])
    return a + (b - a) * t[:, None]


def shell_input():
    _, native, _ = read_save(SAVES / FILES[2])
    parts = [(p, v, f) for p, v, f in native
             if int(p.get("instanceId")) <= 455 or int(p.get("instanceId")) in DECK_EXTRAS]
    na = np.concatenate([v[f] for p, v, f in parts])
    points, groups, _ = read_obj()
    obj = np.concatenate([points[components(points, f)[0]]
                          for (_, g, _), f in groups.items() if g in OBJ_SHELL_GROUPS])
    return na, obj, len(parts)


def bounds(triangles):
    return np.array([triangles.min((0, 1)), triangles.max((0, 1))])


def translation(native, obj):
    a, b = bounds(native), bounds(obj)
    return np.array([0, a[0, 1] - b[0, 1], a[:, 2].mean() - b[:, 2].mean()])


def breadth_range(s, height):
    pts = intersections(s, 1, height)
    return np.ptp(pts[:, 0]) if len(pts) else float("nan")


def print_comparison(native, obj):
    print("Beam and section coordinates are sampled +0.00002 m off the stated planes.")
    print("Z   | beam at Y=0, -2.5, -5, -8, -9.5 (NA/OBJ) | section top (NA/OBJ) | bottom")
    for z in STATIONS:
        # Avoid vertices that lie exactly in the section plane.
        a, b = [section(t, 2, z + SLICE_OFFSET) for t in (native, obj)]
        heights = (0, -2.5, -5, -8, -9.5)
        beam = "  ".join(f"{breadth_range(a, y + SLICE_OFFSET):6.2f}/{breadth_range(b, y + SLICE_OFFSET):6.2f}"
                         for y in heights)
        print(f"{z:4d} | {beam} | {a[:, :, 1].max():6.2f}/{b[:, :, 1].max():6.2f}"
              f" | {a[:, :, 1].min():6.2f}/{b[:, :, 1].min():6.2f}")
    print("Y  | fore (NA/OBJ) | aft (NA/OBJ)")
    for y in (-9.8, -9, -8, -6, -4, -2, -0.001, 1, 2, 3, 4, 4.39, 5, 6, 7, 8, 8.5):
        a, b = [section(t, 1, y + SLICE_OFFSET) for t in (native, obj)]
        print(f"{y:6.2f}   {a[:, :, 2].max():7.2f}/{b[:, :, 2].max():7.2f}"
              f"   {a[:, :, 2].min():7.2f}/{b[:, :, 2].min():7.2f}")


def signed_shell_points(s, heights):
    outer = []
    for height in heights:
        x = intersections(s, 1, height)[:, 0]
        outer.append(x.max() if len(x) else np.nan)
    return np.column_stack((outer, heights))


def plot_sections(native, obj):
    canvas = Image.new("RGB", (1450, 900), "#f8fafc")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 19)
    title = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 31)
    colors = ("#b24d26", "#09768b")
    draw.text((30, 20), "3 号船体与夏威夷 OBJ｜同站位右舷横剖", font=title, fill="#172b42")
    draw.text((30, 70), "OBJ ×15；按龙骨标高与船壳首尾中点平移。X、Y、Z 单位为米。", font=font, fill="#334b63")
    for i, (name, color) in enumerate(zip(("3 号 USS", "夏威夷 OBJ"), colors)):
        x = 1030 + i * 190
        draw.line(((x, 82), (x + 34, 82)), fill=color, width=4)
        draw.text((x + 44, 69), name, fill=color, font=font)
    for i, z in enumerate((-112, -100, -60, 0, 48, 75, 105, 115)):
        left = 40 + i % 4 * 352
        top = 118 + i // 4 * 376
        origin = np.array([left + 42, top + 171])
        factor = np.array([16, -15])
        to_pixels = lambda points: [tuple(p) for p in np.asarray(points) * factor + origin]
        for y in (-10, -5, 0, 5, 10):
            draw.line(to_pixels([(0, y), (15, y)]), fill="#d9e2eb")
            draw.text((left, origin[1] - 15 * y - 12), str(y), fill="#526779", font=font)
        for x in (0, 5, 10, 15):
            draw.line(to_pixels([(x, -10), (x, 10)]), fill="#d9e2eb")
            draw.text((origin[0] + 16*x - 5, top + 328), str(x), fill="#526779", font=font)
        draw.text((left + 216, top + 9), f"Z = {z:+d}", fill="#172b42", font=font)
        for tris, color in zip((native, obj), colors):
            s = section(tris, 2, z + SLICE_OFFSET)
            if tris is obj:
                for a, b in s:
                    if max(a[0], b[0]) < 0:
                        continue
                    if min(a[0], b[0]) < 0:
                        inside, outside = (a, b) if a[0] < 0 else (b, a)
                        inside[:] = inside + (outside - inside) * (-inside[0] / (outside[0] - inside[0]))
                    draw.line(to_pixels([a[:2], b[:2]]), fill=color, width=2)
                continue
            line = signed_shell_points(s, np.arange(-10, 9.501, .025))
            for a, b in zip(line, line[1:]):
                if np.isfinite([a, b]).all():
                    draw.line(to_pixels([a, b]), fill=color, width=3)
            for y in (s[:, :, 1].max(), s[:, :, 1].min()):
                # Draw the horizontal cap only when the analytic section contains it.
                for a, b in s:
                    if abs(a[1] - y) <= 1e-7 and abs(b[1] - y) <= 1e-7 and max(a[0], b[0]) >= 0:
                        draw.line(to_pixels([np.maximum(a[:2], [0,-20]),
                                             np.maximum(b[:2], [0,-20])]), fill=color, width=3)
    draw.text((30, 862), "USS 为有实体截面的最外侧包络（Y 每 0.025 m 取样），OBJ 为主壳实切线。舭龙骨、轴舵、栏杆和上层建筑排除。", font=font, fill="#334b63")
    canvas.save(HERE / "sections.png")


def print_examples():
    for name, pairs in zip(FILES, (((18, 155), (615, 2201)), ((0, 1), (47, 34)), ((0, 1), (14, 299)))):
        _, geoms, _ = read_save(SAVES / name)
        print("\n", name)
        lookup = {int(p.get("instanceId")): (p, v) for p, v, _ in geoms}
        for i, j in pairs:
            _, a = lookup[i]
            _, b = lookup[j]
            z_min = max(a[:, 2].min(), b[:, 2].min())
            z_max = min(a[:, 2].max(), b[:, 2].max())
            if abs(z_min - z_max) > 5e-5:
                continue
            face_a, face_b = [v[abs(v[:, 2] - z_min) < 5e-5] for v in (a, b)]
            if len(face_a) and len(face_b):
                gap = np.linalg.norm(face_a[:, None, :] - face_b[None, :, :], axis=2)
                print(i, j, "Z", z_min, "ring point mismatch max", max(gap.min(0).max(), gap.min(1).max()))
        if name == FILES[1]:
            hull = np.concatenate([v[f] for _, v, f in geoms])
            x = [intersections(section(hull, 2, -37 + dz), 1, 1.8)[:, 0].max()
                 for dz in (-0.0001, 0.0001)]
            print("HMS Z=-37 sides at Y=1.8", x, "delta", x[1] - x[0])
        if name == FILES[2]:
            for i in (14, 34, 124, 177, 294):
                p, v = lookup[i]
                print(i, p.find("data").attrib, p.find("rotation").attrib,
                      p.find("color").attrib, p.find("armor").attrib, v.min(0), v.max(0))
            print("USS cap heights immediately aft and forward of Z=-114.40:")
            for z in (-114.4001, -114.3999):
                candidates = [(s[:, :, 1].max(), p.get("instanceId"))
                              for p, v, f in geoms
                              if int(p.get("instanceId")) <= 455 or int(p.get("instanceId")) in DECK_EXTRAS
                              if len(s := section(v[f], 2, z))]
                print(z, max(candidates))


if __name__ == "__main__":
    native, obj, count = shell_input()
    shift = translation(native, obj)
    print("Native primary parts", count, "OBJ primary faces", len(obj))
    print("NA bounds", bounds(native))
    print("OBJ 15x bounds", bounds(obj))
    print("OBJ offset (X,Y,Z)", shift, "shifted bounds", bounds(obj + shift))
    print_comparison(native, obj + shift)
    print("OBJ cap heights across Z=-114.40:", [
        section(obj + shift, 2, z)[:, :, 1].max() for z in (-114.4001, -114.3999)])
    print_examples()
    plot_sections(native, obj + shift)
