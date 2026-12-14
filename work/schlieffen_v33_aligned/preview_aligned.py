import json
import sys

from PIL import Image, ImageDraw

from build_aligned import BASE, HERE, LONG, OLD_GREEN, OLD_LOW, OLD_UP

sys.path.insert(0, str(LONG))
from preview import detail, text


def main():
    report = json.loads((HERE / "checks.json").read_text(encoding="utf-8"))
    img = Image.new("RGB", (1500, 700), "#eff3f6")
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, 1500, 100), fill="#1b2b3b")
    text(draw, (38, 17), "艏部上下分缝对齐与四分过渡", 40, "#ffffff", True)
    text(draw, (40, 68), "右舷同镜位 · NavalArt 存档回读", 20, "#c3d2db")
    for path, title, lower, upper, green, top in (
        (BASE, "上一版", OLD_LOW, OLD_UP, OLD_GREEN, 115),
        (HERE / "candidate.na", "本轮预览", report["lower"], report["upper"], report["green"], 390),
    ):
        draw.rounded_rectangle((22, top, 1478, top + 264), radius=12, fill="#f8fafb", outline="#d6e0e6")
        text(draw, (42, top + 9), title, 24, "#182b39", True)
        layer = Image.new("RGBA", img.size)
        detail(ImageDraw.Draw(layer), path, top + 146, set(lower), set(green), set(upper))
        region = (24, top + 44, 1476, top + 263)
        crop = layer.crop(region)
        img.paste(crop, region[:2], crop)
    text(draw, (42, 668), "蓝色两层共用纵向站位。绿色区域为两列两层。", 19, "#435c6e")
    img.save(HERE / "艏部上下对缝与四分过渡.png")


if __name__ == "__main__":
    main()
