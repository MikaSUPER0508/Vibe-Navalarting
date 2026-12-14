"""Preview the four procedural glyphs exactly as Consumables.cs draws them."""
import math
from PIL import Image

SIZE = 144
SAMPLES = 4


def wrench(x, y):
    px, py = x - 0.26, y - 0.26
    t = (px + py) * 0.5
    if -0.02 < t < 0.30:
        c = min(max(t, 0.0), 0.30)
        cx, cy = 0.26 + c, 0.26 + c
        if math.hypot(x - cx, y - cy) < 0.07:
            return True
    hx, hy = x - 0.66, y - 0.66
    r = math.hypot(hx, hy)
    if r < 0.21:
        ang = math.degrees(math.atan2(hy, hx))
        delta = (ang - 45 + 180) % 360 - 180
        if abs(delta) < 24 and r > 0.055:
            return False
        return True
    return False


def cross(x, y):
    ax, ay = abs(x - 0.5), abs(y - 0.5)
    return (ax < 0.115 and ay < 0.36) or (ay < 0.115 and ax < 0.36)


def boost(x, y):
    ax = abs(x - 0.5)
    for k in range(2):
        base = 0.24 + k * 0.26
        h = (y - base) / 0.26
        if 0 <= h <= 1 and abs(ax - 0.31 * (1 - h)) < 0.068:
            return True
    return False


def plane(x, y):
    ax = abs(x - 0.5)
    if ax < 0.055 and 0.16 < y < 0.86:
        return True
    if 0.46 < y < 0.57 and ax < 0.40 - abs(y - 0.515) * 2.2:
        return True
    if 0.20 < y < 0.31 and ax < 0.17 - abs(y - 0.255) * 1.2:
        return True
    return False


def burst(x, y):
    dx, dy = x - 0.5, y - 0.5
    r = math.hypot(dx, dy)
    a = math.atan2(dy, dx)
    return r < 0.08 + 0.23 * abs(math.cos(a * 3)) ** 4


def draw(shape, ink):
    img = Image.new("RGBA", (SIZE, SIZE), (10, 24, 32, 255))
    px = img.load()
    for y in range(SIZE):
        for x in range(SIZE):
            hits = 0
            for sy in range(SAMPLES):
                for sx in range(SAMPLES):
                    fx = (x + (sx + 0.5) / SAMPLES) / SIZE
                    fy = 1.0 - (y + (sy + 0.5) / SAMPLES) / SIZE
                    if shape(fx, fy):
                        hits += 1
            if hits:
                a = 255 * hits // (SAMPLES * SAMPLES)
                px[x, y] = (ink[0], ink[1], ink[2], a)
    return img


icons = [
    (wrench, (140, 220, 255)),
    (cross, (150, 245, 170)),
    (boost, (255, 200, 80)),
    (burst, (255, 205, 120)),
]
sheet = Image.new("RGBA", (SIZE * 4 + 30, SIZE + 20), (0, 0, 0, 255))
for i, (shape, ink) in enumerate(icons):
    sheet.paste(draw(shape, ink), (i * (SIZE + 10), 10), draw(shape, ink))
sheet.save(r"C:\Users\11596\Documents\ChatGPT\Navalart船体制作\work\navalart_consumables\icon-preview.png")
print("saved", sheet.size)
